//! Chat Translate for Horizon — local chat translation through an
//! OpenAI-compatible API.
//!
//! * `/translate <message>` is a client command. It translates the message
//!   into the configured send language (English by default) and sends it as
//!   ordinary chat, so it works on any server.
//! * Incoming chat is translated into the configured read language (the
//!   interface language by default). The original is shown by default.
//! * The API URL and key come from `OPENAI_BASE_URL` (or `OPENAI_API_BASE`)
//!   and `OPENAI_API_KEY`; the default URL is Ollama's OpenAI-compatible
//!   endpoint. No config file is used.
//! * Requests run on a worker thread; the client tick only collects results.

use std::collections::{HashMap, VecDeque};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{self, Receiver, Sender};
use std::sync::{Mutex, OnceLock};
use std::time::{Duration, Instant};

use mod_api::text::TextContent;
use mod_api::*;

mod glossary;
mod http;
mod lang;

const MAX_CHAT_CHARS: usize = 1000;
const FOLDED_ORIGINAL_UNITS: usize = 56;
const CONTEXT_MESSAGES: usize = 4;
const ACTIVE_WINDOW_MESSAGES: usize = 8;
const CONTEXT_TTL_SECS: u64 = 600;
const CONTEXT_MESSAGE_CHARS: usize = 200;
// Model IDs discovered from OpenAI-compatible /models endpoints at startup.
// Static `lang::MODELS` entries come first, so existing saved selections keep
// their meaning; discovered IDs are appended starting at lang::MODELS.len().
static DISCOVERED_MODELS: OnceLock<Vec<String>> = OnceLock::new();
const SCAN_PORTS: &[u16] = &[
    11434, // Ollama
    11435, // alternate Ollama / local gateway
    3425,  // Magpie local gateway
    15721, // CC Switch local routing service
    1234,  // LM Studio
    8000,  // vLLM / common OpenAI-compatible server
    8080,  // common reverse proxy
];
const MAX_DISCOVERED_MODELS: usize = 40;

#[derive(Clone)]
struct ContextEntry {
    sender: String,
    message: String,
    at: Instant,
}

#[derive(Clone, Default)]
struct ContextSnapshot {
    recent: Vec<(String, String)>,
    active_ids: Vec<String>,
}

impl ContextSnapshot {
    fn is_empty(&self) -> bool {
        self.recent.is_empty() && self.active_ids.is_empty()
    }
}

fn history() -> &'static Mutex<VecDeque<ContextEntry>> {
    static HISTORY: OnceLock<Mutex<VecDeque<ContextEntry>>> = OnceLock::new();
    HISTORY.get_or_init(|| Mutex::new(VecDeque::new()))
}

fn prune_history(history: &mut VecDeque<ContextEntry>) {
    let ttl = Duration::from_secs(CONTEXT_TTL_SECS);
    history.retain(|entry| entry.at.elapsed() <= ttl);
}

/// Extract the sender name from a decorated chat line (for example
/// `2Lost4Minecraft » 2 keys`, `<Alex> hello` or `[VIP] Notch: hi`) by taking
/// the token right before the translated message body.
fn extract_sender(plain: &str, source: &str) -> Option<String> {
    let before_source = plain.rsplit_once(source)?.0.trim_end();
    let prefix = before_source.trim_end_matches(|c: char| {
        c.is_whitespace() || matches!(c, '»' | '>' | ':' | '-' | '|' | '→')
    });
    let token = prefix.split_whitespace().last()?;
    let name = token.trim_matches(|c: char| {
        matches!(
            c,
            '<' | '>' | '[' | ']' | '(' | ')' | '«' | '»' | '"' | '\'' | ':' | ','
        )
    });
    if name.is_empty()
        || name.chars().count() > 32
        || !name
            .chars()
            .all(|c| c.is_alphanumeric() || matches!(c, '_' | '-' | '.'))
    {
        return None;
    }
    Some(name.to_owned())
}

fn record_history(sender: &str, message: &str) {
    let mut history = history().lock().unwrap();
    prune_history(&mut history);
    if let Some(last) = history.back()
        && last.sender == sender
        && last.message == message
    {
        return;
    }
    history.push_back(ContextEntry {
        sender: sender.to_owned(),
        message: message.to_owned(),
        at: Instant::now(),
    });
    while history.len() > ACTIVE_WINDOW_MESSAGES {
        history.pop_front();
    }
}

fn snapshot_from(
    history: &VecDeque<ContextEntry>,
    current_sender: Option<&str>,
) -> ContextSnapshot {
    let recent: Vec<(String, String)> = history
        .iter()
        .rev()
        .take(CONTEXT_MESSAGES)
        .rev()
        .map(|entry| (entry.sender.clone(), entry.message.clone()))
        .collect();
    let mut active_ids: Vec<String> = Vec::new();
    for entry in history.iter().rev() {
        if !active_ids.contains(&entry.sender) {
            active_ids.push(entry.sender.clone());
        }
    }
    if let Some(sender) = current_sender
        && !active_ids.iter().any(|id| id == sender)
    {
        active_ids.insert(0, sender.to_owned());
    }
    ContextSnapshot { recent, active_ids }
}

fn snapshot_context(current_sender: Option<&str>) -> ContextSnapshot {
    let mut history = history().lock().unwrap();
    prune_history(&mut history);
    snapshot_from(&history, current_sender)
}

fn char_units(c: char) -> usize {
    let cp = c as u32;
    if c.is_control() {
        0
    } else if (0x1100..=0x115F).contains(&cp)
        || (0x2E80..=0xA4CF).contains(&cp)
        || (0xAC00..=0xD7A3).contains(&cp)
        || (0xF900..=0xFAFF).contains(&cp)
        || (0xFE30..=0xFE4F).contains(&cp)
        || (0xFF00..=0xFF60).contains(&cp)
        || (0xFFE0..=0xFFE6).contains(&cp)
        || (0x1F300..=0x1FAFF).contains(&cp)
        || (0x20000..=0x3FFFD).contains(&cp)
    {
        2
    } else {
        1
    }
}

/// Collapse an original chat line to one logical line for the folded view.
fn fold_line(text: &str) -> String {
    let one_line: String = text
        .chars()
        .map(|c| if c == '\n' || c == '\r' { ' ' } else { c })
        .collect();
    if one_line.chars().map(char_units).sum::<usize>() <= FOLDED_ORIGINAL_UNITS {
        return one_line;
    }
    let mut shortened = String::new();
    let mut units = 0;
    for c in one_line.chars() {
        let u = char_units(c);
        if units + u > FOLDED_ORIGINAL_UNITS - 1 {
            break;
        }
        shortened.push(c);
        units += u;
    }
    shortened.push('…');
    shortened
}

/// The message body of a chat component. A chat type's `plain()` is its key
/// when the server sent no fallback; its last argument is the actual text
/// (`chat.type.text` is `<player> <message>`, `chat.type.announcement` is
/// `[source] <message>`).
fn message_body(text: &Text) -> String {
    match &text.content {
        TextContent::Translatable {
            fallback: Some(_), ..
        } => text.plain(),
        TextContent::Translatable { arguments, .. } => arguments
            .last()
            .map(message_body)
            .unwrap_or_else(|| text.plain()),
        _ => text.plain(),
    }
}

fn translated_line(original: &Text, source: &str, translated: &str) -> Text {
    let mut replaced = original.clone();
    if replace_literal(&mut replaced, source, translated) {
        replaced
    } else {
        Text::literal(translated)
    }
}

fn is_server_announcement(chat_type: Option<&str>) -> bool {
    chat_type.is_none() || chat_type == Some("minecraft:say_command")
}

/// Server announcements and messages without player chat info are the system
/// side of chat. Ordinary player chat keeps its own chat type and player info.
fn is_system_message(chat_type: Option<&str>, has_player_message: bool) -> bool {
    !has_player_message || is_server_announcement(chat_type)
}

/// One translation target: the name and code sent to the model.
#[derive(Clone, Debug)]
struct Target {
    name: String,
    code: String,
}

/// A finished worker request.
struct TranslationResult {
    tag: String,
    result: Result<String, String>,
}

/// A chat line waiting for its translation.
enum Pending {
    Incoming {
        tag: String,
        original: Box<Text>,
        source: String,
        show_original: bool,
        fold_original: bool,
        player: bool,
    },
    Outgoing {
        tag: String,
        original: String,
        show_echo: bool,
    },
}

struct Channel {
    tx: Mutex<Sender<TranslationResult>>,
    rx: Mutex<Receiver<TranslationResult>>,
}

static CHANNEL: OnceLock<Channel> = OnceLock::new();
static PENDING: OnceLock<Mutex<HashMap<String, Pending>>> = OnceLock::new();
static NEXT_TAG: AtomicU64 = AtomicU64::new(1);

fn channel() -> &'static Channel {
    CHANNEL.get_or_init(|| {
        let (tx, rx) = mpsc::channel();
        Channel {
            tx: Mutex::new(tx),
            rx: Mutex::new(rx),
        }
    })
}

fn pending() -> &'static Mutex<HashMap<String, Pending>> {
    PENDING.get_or_init(|| Mutex::new(HashMap::new()))
}

fn next_tag() -> String {
    format!(
        "chat_translate_{}",
        NEXT_TAG.fetch_add(1, Ordering::Relaxed)
    )
}

fn target_for_language(language: lang::Language) -> Target {
    Target {
        name: language.tg_name.to_owned(),
        code: language.tg.to_owned(),
    }
}

fn send_target(host: &dyn ClientHost) -> Target {
    let index = host.setting_choice("send_language").unwrap_or(0) as usize;
    let language = lang::LANGUAGES
        .get(index)
        .copied()
        .unwrap_or(lang::LANGUAGES[0]);
    target_for_language(language)
}

fn read_target(host: &dyn ClientHost) -> Target {
    let index = host.setting_choice("read_language").unwrap_or(0) as usize;
    let language = if index == 0 {
        let ui = host
            .client_session()
            .client_language()
            .unwrap_or_else(|| "en_us".to_owned());
        lang::by_mc(&ui).copied().unwrap_or(lang::LANGUAGES[0])
    } else {
        lang::LANGUAGES
            .get(index - 1)
            .copied()
            .unwrap_or(lang::LANGUAGES[0])
    };
    target_for_language(language)
}

fn model_id(host: &dyn ClientHost) -> String {
    let index = host.setting_choice("model_id").unwrap_or(0) as usize;
    let discovered = DISCOVERED_MODELS
        .get()
        .map_or(&[][..], |models| models.as_slice());
    resolve_model_index(index, discovered)
}

fn resolve_model_index(index: usize, discovered: &[String]) -> String {
    let static_len = lang::MODELS.len();
    if index < static_len {
        lang::model_id(index).to_owned()
    } else {
        discovered
            .get(index - static_len)
            .cloned()
            .unwrap_or_else(|| lang::DEFAULT_MODEL.to_owned())
    }
}

fn model_size_b(id: &str) -> Option<f32> {
    let lower = id.to_ascii_lowercase();
    for token in lower.split(|c: char| !c.is_ascii_alphanumeric() && c != '.') {
        if let Some(size) = token
            .strip_suffix('b')
            .and_then(|digits| digits.parse::<f32>().ok())
        {
            return Some(size);
        }
    }
    None
}

/// Rank installed models: our Minecraft fine-tune first, then common
/// translation-model families by ascending parameter size, then the rest.
fn model_rank(id: &str) -> (u8, u32, String) {
    if id == lang::RECOMMENDED_MODEL || id.to_ascii_lowercase().starts_with("hy-mt3-1.8b-mc") {
        return (0, 0, id.to_owned());
    }
    let lower = id.to_ascii_lowercase();
    let known = lower.starts_with("hy-mt3")
        || lower.starts_with("translategemma")
        || lower.starts_with("aya-expanse")
        || lower.starts_with("qwen");
    if known {
        let size = model_size_b(id).unwrap_or(f32::MAX);
        (1, (size * 10.0).round() as u32, id.to_owned())
    } else {
        (2, u32::MAX, id.to_owned())
    }
}

fn preferred_model_id(available: &[String]) -> String {
    if available.is_empty() {
        return lang::DEFAULT_MODEL.to_owned();
    }
    available
        .iter()
        .min_by_key(|id| model_rank(id))
        .cloned()
        .unwrap_or_else(|| lang::DEFAULT_MODEL.to_owned())
}

fn model_choice_index(id: &str, discovered: &[String]) -> Option<usize> {
    if let Some((index, _)) = lang::MODELS.iter().enumerate().find(|(_, (mid, _))| *mid == id) {
        return Some(index);
    }
    discovered
        .iter()
        .position(|candidate| candidate == id)
        .map(|offset| lang::MODELS.len() + offset)
}

fn discover_models() -> Vec<String> {
    let config = http::ApiConfig::from_env();
    let mut urls: Vec<String> = Vec::new();
    let mut push = |url: String| {
        let url = url.trim().trim_end_matches('/').to_owned();
        if !url.is_empty() && !urls.contains(&url) {
            urls.push(url);
        }
    };
    push(config.base_url.clone());
    for port in SCAN_PORTS {
        push(format!("http://127.0.0.1:{port}/v1"));
    }
    if let Ok(extra) = std::env::var("CHAT_TRANSLATE_SCAN_URLS") {
        for url in extra.split(',') {
            push(url.to_owned());
        }
    }
    let mut found = Vec::new();
    for url in urls {
        if found.len() >= MAX_DISCOVERED_MODELS {
            break;
        }
        if let Ok(ids) = http::list_models(&url, &config.api_key) {
            for id in ids {
                if !found.contains(&id) {
                    found.push(id);
                    if found.len() >= MAX_DISCOVERED_MODELS {
                        break;
                    }
                }
            }
        }
    }
    found.sort();
    found
}

fn spawn_translate(
    tag: String,
    text: String,
    target: Target,
    model: String,
    context: ContextSnapshot,
) {
    let config = http::ApiConfig::from_env();
    std::thread::spawn(move || {
        let chat_context = if context.is_empty() {
            None
        } else {
            Some(http::ChatContext {
                recent: &context.recent,
                active_ids: &context.active_ids,
            })
        };
        let result = http::translate(
            &config,
            &model,
            &target.name,
            &target.code,
            &text,
            chat_context.as_ref(),
        )
        .map_err(|err| {
            let lower = err.to_ascii_lowercase();
            if lower.contains("not found") || lower.contains("404") {
                format!(
                    "{err} (model '{model}' is not available locally; import it with ollama create)"
                )
            } else {
                err
            }
        });
        let _ = channel()
            .tx
            .lock()
            .unwrap()
            .send(TranslationResult { tag, result });
    });
}

/// Replace `from` with `to` in the literal parts of a component tree. This
/// keeps a player's name and the server's decorations while replacing only
/// the message body.
fn replace_literal(text: &mut Text, from: &str, to: &str) -> bool {
    let mut changed = false;
    match &mut text.content {
        TextContent::Literal(value) => {
            if value.contains(from) {
                *value = value.replace(from, to);
                changed = true;
            }
        }
        TextContent::Translatable {
            fallback,
            arguments,
            ..
        } => {
            if let Some(fallback) = fallback
                && fallback.contains(from)
            {
                *fallback = fallback.replace(from, to);
                changed = true;
            }
            for argument in arguments {
                changed |= replace_literal(argument, from, to);
            }
        }
        _ => {}
    }
    for child in &mut text.children {
        changed |= replace_literal(child, from, to);
    }
    changed
}

fn apply_result(host: &mut dyn ClientHost, result: TranslationResult) {
    let Some(pending) = pending().lock().unwrap().remove(&result.tag) else {
        return;
    };
    match pending {
        Pending::Incoming {
            tag,
            original,
            source,
            show_original,
            fold_original,
            player,
        } => {
            let original = *original;
            match result.result {
                Ok(translated) => {
                    let same = translated.trim().eq_ignore_ascii_case(source.trim());
                    let line = if same {
                        if show_original {
                            original
                        } else {
                            Text::literal(source)
                        }
                    } else if show_original {
                        if fold_original {
                            let mut gray = Text::literal(fold_line(&source));
                            gray.style.color = Some("gray".to_owned());
                            Text::literal("")
                                .append(gray)
                                .append(Text::literal("\n"))
                                .append(translated_line(&original, &source, &translated))
                        } else {
                            original
                                .append(Text::literal("\n"))
                                .append(Text::literal(translated))
                        }
                    } else if player {
                        translated_line(&original, &source, &translated)
                    } else {
                        Text::literal(translated)
                    };
                    let _ = host.chat_line_tagged(&tag, line);
                }
                Err(_) => {
                    if !show_original {
                        let _ = host.chat_line_tagged(&tag, Text::literal(source));
                    }
                }
            }
        }
        Pending::Outgoing {
            tag,
            original,
            show_echo,
        } => match result.result {
            Ok(translated) => match host.send_chat(&translated) {
                Ok(()) => {
                    if show_echo {
                        let line = format!("[translate] {original} → {translated}");
                        let _ = host.chat_line_tagged(&tag, Text::literal(line));
                    }
                }
                Err(error) => {
                    let _ = host.chat_line(Text::literal(format!("[chat_translate] {error}")));
                }
            },
            Err(error) => {
                let _ = host.chat_line(Text::literal(format!("[chat_translate] {error}")));
            }
        },
    }
}

#[derive(Default)]
struct ChatTranslate;

#[mod_api::horizon_mod]
impl Hooks for ChatTranslate {
    fn register(&self, registrar: &mut dyn Registrar, _: &RegistrationContext) {
        let send_options: Vec<String> = lang::LANGUAGES
            .iter()
            .map(|language| format!("chat_translate.lang.{}", language.mc))
            .collect();
        let mut read_options = vec!["chat_translate.lang.follow_ui".to_owned()];
        read_options.extend(send_options.iter().cloned());
        let mut model_options: Vec<String> = lang::MODELS
            .iter()
            .map(|(_, label)| (*label).to_owned())
            .collect();
        let available = discover_models();
        let discovered: Vec<String> = available
            .iter()
            .filter(|id| !lang::MODELS.iter().any(|(static_id, _)| *static_id == id.as_str()))
            .cloned()
            .collect();
        model_options.extend(discovered.iter().cloned());
        let default_model = preferred_model_id(&available);
        let default_index = model_choice_index(&default_model, &discovered).unwrap_or(0);
        let _ = DISCOVERED_MODELS.set(discovered);

        let _ = registrar.register_setting(
            SettingSpec::toggle("enabled", "chat_translate.setting.enabled", true)
                .tooltip("chat_translate.setting.enabled.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::toggle(
                "show_original",
                "chat_translate.setting.show_original",
                true,
            )
            .tooltip("chat_translate.setting.show_original.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::toggle(
                "fold_original",
                "chat_translate.setting.fold_original",
                true,
            )
            .tooltip("chat_translate.setting.fold_original.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::toggle(
                "translate_system",
                "chat_translate.setting.translate_system",
                true,
            )
            .tooltip("chat_translate.setting.translate_system.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::toggle("show_echo", "chat_translate.setting.show_echo", false)
                .tooltip("chat_translate.setting.show_echo.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::choice(
                "send_language",
                "chat_translate.setting.send_language",
                send_options,
                0,
            )
            .tooltip("chat_translate.setting.send_language.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::choice(
                "read_language",
                "chat_translate.setting.read_language",
                read_options,
                0,
            )
            .tooltip("chat_translate.setting.read_language.tooltip"),
        );
        let _ = registrar.register_setting(
            SettingSpec::choice(
                "model_id",
                "chat_translate.setting.model_id",
                model_options,
                default_index,
            )
            .tooltip("chat_translate.setting.model_id.tooltip"),
        );
    }

    fn register_client_commands(
        &self,
        _host: &mut dyn ClientHost,
        event: &mut RegisterClientCommandsEvent<'_>,
    ) {
        event
            .commands
            .push(Command::new("translate <message:text>"));
        event.commands.push(Command::new("ts <message:text>"));
    }

    fn command(&self, host: &mut dyn ClientHost, event: &mut CommandEvent<'_>) -> Flow {
        let Some(invocation) = host
            .client_session()
            .client_command_invocation(event.command)
        else {
            return Flow::Continue;
        };
        if !matches!(
            invocation.literals.first().map(String::as_str),
            Some("translate") | Some("ts")
        ) {
            return Flow::Continue;
        }
        if !host.setting_bool("enabled").unwrap_or(true) {
            let _ = host.chat_line(Text::literal("[chat_translate] Chat Translate is off."));
            return Flow::Cancel;
        }
        let Some(CommandArgumentValue::String(message)) = invocation.argument("message") else {
            return Flow::Continue;
        };
        let message = message.trim();
        if message.is_empty() {
            let _ = host.chat_line(Text::literal(
                "Usage: /translate <message> (or /ts <message>)",
            ));
            return Flow::Cancel;
        }
        let target = send_target(&*host);
        let model = model_id(&*host);
        let tag = next_tag();
        let context = snapshot_context(None);
        let show_echo = host.setting_bool("show_echo").unwrap_or(false);
        pending().lock().unwrap().insert(
            tag.clone(),
            Pending::Outgoing {
                tag: tag.clone(),
                original: message.to_owned(),
                show_echo,
            },
        );
        spawn_translate(tag, message.to_owned(), target, model, context);
        Flow::Cancel
    }

    fn client_chat_received(
        &self,
        host: &mut dyn ClientHost,
        event: &mut ClientChatReceivedEvent<'_>,
    ) -> Flow {
        if !host.setting_bool("enabled").unwrap_or(true) {
            return Flow::Continue;
        }
        if event.overlay || event.cancelled {
            return Flow::Continue;
        }
        // Join/leave lines are localized by the client itself from
        // `multiplayer.player.*`; translating them just adds a paraphrase.
        if event.player_message.is_none()
            && let TextContent::Translatable { key, .. } = &event.message.content
            && key.starts_with("multiplayer.player.")
        {
            return Flow::Continue;
        }
        // Keep a short recent-history ring for later translation requests,
        // including the local player's own chat (skipped for translation below).
        let player_chat = event.player_message.map(|player| {
            let source = player
                .unsigned_content
                .as_ref()
                .map(Text::plain)
                .unwrap_or_else(|| player.body.clone());
            let source = source.trim().to_owned();
            let sender = extract_sender(&event.message.plain(), &source);
            (source, sender)
        });
        let current_sender = player_chat
            .as_ref()
            .and_then(|(_, sender)| sender.as_deref());
        let context = snapshot_context(current_sender);
        if let Some((source, Some(sender))) = &player_chat
            && !source.is_empty()
            && source.chars().any(char::is_alphabetic)
        {
            let clipped: String = source.chars().take(CONTEXT_MESSAGE_CHARS).collect();
            record_history(sender, &clipped);
        }
        let own_server_message = is_server_announcement(event.chat_type);
        let system_message = is_system_message(event.chat_type, event.player_message.is_some());
        if system_message && !host.setting_bool("translate_system").unwrap_or(true) {
            return Flow::Continue;
        }
        // Skip the local player's own ordinary chat, but not a server
        // announcement they triggered with /say (`minecraft:say_command`) or
        // a disguised server line with no chat type: those should be
        // translated for their sender too. A normal player chat keeps its
        // own chat type (for example `minecraft:chat`).
        if let Some(local) = host.local_player()
            && event.sender != 0
            && event.sender == local.uuid()
            && !own_server_message
        {
            return Flow::Continue;
        }
        let source = if let Some(player) = event.player_message {
            player
                .unsigned_content
                .as_ref()
                .map(Text::plain)
                .unwrap_or_else(|| player.body.clone())
        } else {
            message_body(event.message)
        };
        let source = source.trim();
        if source.is_empty()
            || source.chars().count() > MAX_CHAT_CHARS
            || !source.chars().any(char::is_alphabetic)
        {
            return Flow::Continue;
        }
        let target = read_target(&*host);
        let model = model_id(&*host);
        let show_original = host.setting_bool("show_original").unwrap_or(true);
        let fold_original = host.setting_bool("fold_original").unwrap_or(true);
        let tag = next_tag();
        let original = event.message.clone();
        if host.chat_line_tagged(&tag, original.clone()).is_err() {
            return Flow::Continue;
        }
        pending().lock().unwrap().insert(
            tag.clone(),
            Pending::Incoming {
                tag: tag.clone(),
                original: Box::new(original),
                source: source.to_owned(),
                show_original,
                fold_original,
                player: event.player_message.is_some(),
            },
        );
        spawn_translate(tag, source.to_owned(), target, model, context);
        Flow::Cancel
    }

    fn client_tick_pre(&self, host: &mut dyn ClientHost, _event: &mut ClientTickPreEvent) {
        let results: Vec<TranslationResult> = {
            let receiver = channel().rx.lock().unwrap();
            receiver.try_iter().collect()
        };
        if !host.setting_bool("enabled").unwrap_or(true) {
            pending().lock().unwrap().clear();
            return;
        }
        for result in results {
            apply_result(host, result);
        }
    }

    fn client_player_logging_out(
        &self,
        _host: &mut dyn ClientHost,
        _event: &mut ClientPlayerLoggingOutEvent,
    ) {
        pending().lock().unwrap().clear();
        history().lock().unwrap().clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn entry(sender: &str, message: &str) -> ContextEntry {
        ContextEntry {
            sender: sender.to_owned(),
            message: message.to_owned(),
            at: Instant::now(),
        }
    }

    #[test]
    fn extracts_senders_from_common_chat_formats() {
        assert_eq!(
            extract_sender("2Lost4Minecraft » 2 keys", "2 keys").as_deref(),
            Some("2Lost4Minecraft")
        );
        assert_eq!(
            extract_sender("<Alex> hello world", "hello world").as_deref(),
            Some("Alex")
        );
        assert_eq!(
            extract_sender("[VIP] Notch: hi there", "hi there").as_deref(),
            Some("Notch")
        );
        assert_eq!(
            extract_sender("[MVP+] Awin_x » näher", "näher").as_deref(),
            Some("Awin_x")
        );
        assert_eq!(extract_sender("hello world", "hello world"), None);
        assert_eq!(
            extract_sender("[CHAT] 2Lost4Minecraft » 2 keys", "2 keys").as_deref(),
            Some("2Lost4Minecraft")
        );
    }

    #[test]
    fn snapshot_keeps_last_four_messages_and_active_ids() {
        let mut h = VecDeque::new();
        for (sender, message) in [
            ("Old1", "one"),
            ("Old2", "two"),
            ("Alex", "three"),
            ("Alex", "four"),
            ("Notch", "five"),
            ("Alex", "six"),
        ] {
            h.push_back(entry(sender, message));
        }
        let snap = snapshot_from(&h, Some("NewPlayer"));
        assert_eq!(snap.recent.len(), 4);
        assert_eq!(snap.recent[0], ("Alex".to_owned(), "three".to_owned()));
        assert_eq!(snap.recent[3], ("Alex".to_owned(), "six".to_owned()));
        assert_eq!(
            snap.active_ids,
            vec!["NewPlayer", "Alex", "Notch", "Old2", "Old1"]
        );
        let no_current = snapshot_from(&h, None);
        assert_eq!(no_current.active_ids, vec!["Alex", "Notch", "Old2", "Old1"]);
    }

    #[test]
    fn replacing_a_body_keeps_the_decoration() {
        let mut line = Text::literal("<Alex> ").append(Text::literal("hello world"));
        assert!(replace_literal(&mut line, "hello world", "你好世界"));
        assert_eq!(line.plain(), "<Alex> 你好世界");
    }

    #[test]
    fn replacing_inside_translation_arguments_works() {
        let mut line = Text::translate(
            "chat.type.text",
            vec![Text::literal("Alex"), Text::literal("hello world")],
        );
        assert!(replace_literal(&mut line, "hello world", "你好世界"));
        assert_eq!(line.plain(), "chat.type.text");
    }

    #[test]
    fn folding_an_original_keeps_one_line() {
        assert_eq!(fold_line("one\ntwo\rthree"), "one two three");
        let long = "x".repeat(FOLDED_ORIGINAL_UNITS + 20);
        let folded = fold_line(&long);
        assert_eq!(folded.chars().count(), FOLDED_ORIGINAL_UNITS);
        assert!(folded.ends_with('…'));
        let wide = "日".repeat(FOLDED_ORIGINAL_UNITS);
        let folded_wide = fold_line(&wide);
        assert_eq!(folded_wide.chars().count(), FOLDED_ORIGINAL_UNITS / 2);
        assert!(folded_wide.ends_with('…'));
    }

    #[test]
    fn a_chat_types_body_is_its_last_argument() {
        let chat = Text::translate(
            "chat.type.text",
            vec![Text::literal("Alex"), Text::literal("hello")],
        );
        assert_eq!(message_body(&chat), "hello");
        let announcement = Text::translate(
            "chat.type.announcement",
            vec![Text::literal("Server"), Text::literal("restart")],
        );
        assert_eq!(message_body(&announcement), "restart");
    }

    #[test]
    fn classifies_ordinary_player_chat_and_system_messages() {
        assert!(!is_system_message(Some("minecraft:chat"), true));
        assert!(is_system_message(Some("minecraft:say_command"), true));
        assert!(is_system_message(None, true));
        assert!(is_system_message(Some("minecraft:chat"), false));
    }

    #[test]
    fn resolves_static_and_discovered_model_indices() {
        let discovered = vec!["custom:latest".to_owned()];
        assert_eq!(resolve_model_index(0, &discovered), lang::model_id(0));
        assert_eq!(
            resolve_model_index(lang::MODELS.len(), &discovered),
            "custom:latest"
        );
        assert_eq!(
            resolve_model_index(lang::MODELS.len() + 99, &discovered),
            lang::DEFAULT_MODEL
        );
    }

    #[test]
    fn prefers_smallest_common_translation_model_or_first_available() {
        let mc = lang::RECOMMENDED_MODEL.to_owned();
        let all = vec![
            "qwen3.5:9b".to_owned(),
            mc.clone(),
            "translategemma:12b".to_owned(),
            "translategemma:4b".to_owned(),
        ];
        assert_eq!(preferred_model_id(&all), mc);
        assert_eq!(
            preferred_model_id(&[
                "translategemma:12b".to_owned(),
                "translategemma:4b".to_owned(),
                "qwen3.5:9b".to_owned()
            ]),
            "translategemma:4b"
        );
        assert_eq!(preferred_model_id(&["zzz:7b".to_owned(), "aaa:9b".to_owned()]), "aaa:9b");
        assert_eq!(preferred_model_id(&[]), lang::DEFAULT_MODEL);
        assert_eq!(model_choice_index(&mc, &[]), Some(lang::MODELS.len() - 1));
        assert_eq!(model_choice_index("aaa:9b", &["aaa:9b".to_owned()]), Some(lang::MODELS.len()));
    }

    #[test]
    fn scans_common_openai_gateway_ports() {
        assert!(SCAN_PORTS.contains(&11434)); // Ollama
        assert!(SCAN_PORTS.contains(&3425));  // Magpie
        assert!(SCAN_PORTS.contains(&15721)); // CC Switch
    }
}
