//! A small HTTP/1.1 client for an OpenAI-compatible `/chat/completions` endpoint.
//!
//! The mod only needs plain HTTP for local servers (Ollama, LM Studio, vLLM and
//! friends). Keeping the client here avoids adding a TLS/native provider to the
//! native mod build. An `https://` base URL is refused with a clear message.

use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::time::Duration;

/// The endpoint and key read from the environment.
#[derive(Clone, Debug)]
pub struct ApiConfig {
    pub base_url: String,
    pub api_key: String,
}

impl ApiConfig {
    /// `OPENAI_BASE_URL` (or `OPENAI_API_BASE`) and `OPENAI_API_KEY`.
    ///
    /// The default is Ollama's OpenAI-compatible endpoint. The key is optional
    /// and is never logged.
    pub fn from_env() -> Self {
        let base_url = std::env::var("OPENAI_BASE_URL")
            .or_else(|_| std::env::var("OPENAI_API_BASE"))
            .unwrap_or_else(|_| "http://127.0.0.1:11434/v1".to_owned());
        let api_key = std::env::var("OPENAI_API_KEY").unwrap_or_default();
        Self { base_url, api_key }
    }
}

/// Translate `text` into `target_name` (`target_code`) with `model`.
pub fn translate(
    config: &ApiConfig,
    model: &str,
    target_name: &str,
    target_code: &str,
    text: &str,
) -> Result<String, String> {
    let base = config.base_url.trim().trim_end_matches('/');
    let (host, port, path) = parse_http_url(base)?;
    let path = format!("{}/chat/completions", path.trim_end_matches('/'));
    let prompt = format!(
        "You are a professional translator. Translate the following text into {target_name} ({target_code}). \
         Produce only the translation, without any additional explanations or commentary.\n\n{text}"
    );
    let body = serde_json::json!({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "stream": false,
    });
    let body = serde_json::to_vec(&body).map_err(|e| format!("request encoding failed: {e}"))?;

    let mut stream = connect(&host, port)?;
    let mut request = format!(
        "POST {path} HTTP/1.1\r\nHost: {host}:{port}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nConnection: close\r\n",
        body.len()
    );
    if !config.api_key.is_empty() {
        request.push_str(&format!("Authorization: Bearer {}\r\n", config.api_key));
    }
    request.push_str("\r\n");
    stream
        .write_all(request.as_bytes())
        .and_then(|()| stream.write_all(&body))
        .map_err(|e| format!("request failed: {e}"))?;

    let response = read_all(&mut stream)?;
    let (status, headers, body) = split_response(&response)?;
    let body = if headers.iter().any(|(name, value)| {
        name.eq_ignore_ascii_case("transfer-encoding")
            && value.to_ascii_lowercase().contains("chunked")
    }) {
        decode_chunked(body)?
    } else {
        body.to_vec()
    };
    if !(200..300).contains(&status) {
        let detail = serde_json::from_slice::<serde_json::Value>(&body)
            .ok()
            .and_then(|value| {
                value
                    .pointer("/error/message")
                    .and_then(|v| v.as_str())
                    .map(str::to_owned)
            })
            .unwrap_or_else(|| {
                String::from_utf8_lossy(&body)
                    .trim()
                    .chars()
                    .take(300)
                    .collect()
            });
        return Err(format!("server returned HTTP {status}: {detail}"));
    }
    let value: serde_json::Value =
        serde_json::from_slice(&body).map_err(|e| format!("invalid JSON response: {e}"))?;
    let content = value
        .pointer("/choices/0/message/content")
        .ok_or_else(|| "response has no choices[0].message.content".to_owned())?;
    let text = match content {
        serde_json::Value::String(text) => text.clone(),
        serde_json::Value::Array(parts) => parts
            .iter()
            .filter_map(|part| part.get("text").and_then(|v| v.as_str()))
            .collect::<Vec<_>>()
            .join(""),
        _ => return Err("response content is not text".to_owned()),
    };
    let text = text.trim().to_owned();
    if text.is_empty() {
        return Err("the translation server returned an empty response".to_owned());
    }
    Ok(text)
}

fn connect(host: &str, port: u16) -> Result<TcpStream, String> {
    let mut last = None;
    for address in (host, port)
        .to_socket_addrs()
        .map_err(|e| format!("cannot resolve {host}: {e}"))?
    {
        match TcpStream::connect_timeout(&address, Duration::from_secs(5)) {
            Ok(stream) => {
                let _ = stream.set_read_timeout(Some(Duration::from_secs(90)));
                let _ = stream.set_write_timeout(Some(Duration::from_secs(15)));
                return Ok(stream);
            }
            Err(error) => last = Some(error),
        }
    }
    Err(format!(
        "cannot connect to {host}:{port}: {}",
        last.map_or_else(|| "no address".to_owned(), |e| e.to_string())
    ))
}

fn read_all(stream: &mut TcpStream) -> Result<Vec<u8>, String> {
    let mut out = Vec::new();
    let mut buffer = [0u8; 8192];
    loop {
        match stream.read(&mut buffer) {
            Ok(0) => break,
            Ok(n) => {
                out.extend_from_slice(&buffer[..n]);
                if out.len() > 8 * 1024 * 1024 {
                    return Err("response is too large".to_owned());
                }
            }
            Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(format!("response read failed: {error}")),
        }
    }
    Ok(out)
}

type Headers = Vec<(String, String)>;

fn split_response(response: &[u8]) -> Result<(u16, Headers, &[u8]), String> {
    let end = response
        .windows(4)
        .position(|window| window == b"\r\n\r\n")
        .ok_or_else(|| "response has no HTTP headers".to_owned())?;
    let head = std::str::from_utf8(&response[..end])
        .map_err(|_| "response headers are not UTF-8".to_owned())?;
    let mut lines = head.split("\r\n");
    let status_line = lines
        .next()
        .ok_or_else(|| "response has no status line".to_owned())?;
    let status = status_line
        .split_whitespace()
        .nth(1)
        .and_then(|code| code.parse::<u16>().ok())
        .ok_or_else(|| format!("invalid HTTP status line: {status_line}"))?;
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_owned(), value.trim().to_owned()))
        .collect();
    Ok((status, headers, &response[end + 4..]))
}

fn decode_chunked(mut body: &[u8]) -> Result<Vec<u8>, String> {
    let mut out = Vec::new();
    loop {
        let line_end = body
            .windows(2)
            .position(|window| window == b"\r\n")
            .ok_or_else(|| "chunked response ended before its size line".to_owned())?;
        let size_text = std::str::from_utf8(&body[..line_end])
            .map_err(|_| "chunk size is not UTF-8".to_owned())?
            .split(';')
            .next()
            .unwrap_or("")
            .trim();
        let size = usize::from_str_radix(size_text, 16)
            .map_err(|_| format!("invalid chunk size {size_text:?}"))?;
        body = &body[line_end + 2..];
        if size == 0 {
            return Ok(out);
        }
        if body.len() < size + 2 {
            return Err("chunked response is truncated".to_owned());
        }
        out.extend_from_slice(&body[..size]);
        body = &body[size + 2..];
    }
}

fn parse_http_url(url: &str) -> Result<(String, u16, String), String> {
    let rest = url
        .strip_prefix("http://")
        .ok_or_else(|| "only http:// OpenAI-compatible endpoints are supported; use a local http server or a reverse proxy".to_owned())?;
    let (authority, path) = match rest.find('/') {
        Some(at) => (&rest[..at], &rest[at..]),
        None => (rest, ""),
    };
    if authority.is_empty() {
        return Err("the API URL has no host".to_owned());
    }
    let (host, port) = if let Some(after) = authority.strip_prefix('[') {
        let end = after
            .find(']')
            .ok_or_else(|| "invalid IPv6 host".to_owned())?;
        let host = &after[..end];
        let port = after[end + 1..].strip_prefix(':').map_or(Ok(80), |port| {
            port.parse::<u16>().map_err(|_| "invalid port".to_owned())
        })?;
        (host.to_owned(), port)
    } else if let Some((host, port)) = authority.rsplit_once(':') {
        match port.parse::<u16>() {
            Ok(port) => (host.to_owned(), port),
            Err(_) => (authority.to_owned(), 80),
        }
    } else {
        (authority.to_owned(), 80)
    };
    if host.is_empty() {
        return Err("the API URL has no host".to_owned());
    }
    Ok((host, port, path.to_owned()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_the_default_and_a_path() {
        assert_eq!(
            parse_http_url("http://127.0.0.1:11434/v1").unwrap(),
            ("127.0.0.1".to_owned(), 11434, "/v1".to_owned())
        );
        assert_eq!(
            parse_http_url("http://localhost").unwrap(),
            ("localhost".to_owned(), 80, String::new())
        );
        assert!(parse_http_url("https://example.com/v1").is_err());
    }

    #[test]
    fn decodes_chunked_bodies() {
        assert_eq!(
            decode_chunked(b"5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n").unwrap(),
            b"hello world"
        );
    }

    #[test]
    #[ignore = "needs a local OpenAI-compatible server"]
    fn live_translation_round_trip() {
        let config = ApiConfig::from_env();
        let out = translate(
            &config,
            "translategemma:4b",
            "Chinese (Simplified)",
            "zh-Hans",
            "Hello, welcome to the server!",
        )
        .expect("translation");
        assert!(out.chars().any(char::is_alphabetic), "{out:?}");
    }
}
