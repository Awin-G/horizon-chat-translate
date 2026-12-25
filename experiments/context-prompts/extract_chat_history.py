#!/usr/bin/env python3
"""Extract [CHAT] lines from local Horizon client logs for translation research.

The client writes received chat lines to its log. The official server's player
chat looks like ``[CHAT] <player> » <message>``. When Chat Translate is active,
the following ``[CHAT]`` line contains the processed line with a literal ``\\n``
between the original body and the translation; that line is kept in the raw
output but not in the cleaned message list.

Raw logs can contain other players' names and messages. The output directory is
ignored by git; keep the recorded data local and do not publish it without
permission.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
from pathlib import Path

TIME_LINE = re.compile(
    r"^\[(?P<time>\d{2}:\d{2}:\d{2})\] \[[^\]]+\]: \[CHAT\] (?P<text>.*)$"
)
PLAYER_CHAT = re.compile(r"^(?P<prefix>.+?) » (?P<message>.+)$")


def open_log(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("r", encoding="utf-8", errors="replace")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--logs",
        default="~/.local/share/horizon/logs",
        help="Horizon client log directory",
    )
    parser.add_argument(
        "--out",
        default="experiments/context-prompts/data",
        help="output directory (ignored by git)",
    )
    args = parser.parse_args()

    logs = Path(args.logs).expanduser()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    files = [logs / "latest.log"] + sorted(logs.glob("*.log.gz"))
    files = [p for p in files if p.exists()]
    if not files:
        raise SystemExit(f"no Horizon logs found under {logs}")

    raw_path = out / "chat-history.raw.log"
    messages_path = out / "messages.jsonl"
    metadata_path = out / "metadata.json"
    raw_count = 0
    message_count = 0
    sources = []
    with raw_path.open("w", encoding="utf-8") as raw_out, messages_path.open(
        "w", encoding="utf-8"
    ) as msg_out:
        for path in files:
            source = path.name
            sources.append(source)
            with open_log(path) as handle:
                for line_number, line in enumerate(handle, 1):
                    match = TIME_LINE.match(line.rstrip("\n"))
                    if not match:
                        continue
                    raw_count += 1
                    text = match.group("text")
                    raw_out.write(
                        f"{source}\t{line_number}\t{match.group('time')}\t{text}\n"
                    )
                    if "\\n" in text:
                        continue
                    chat = PLAYER_CHAT.match(text)
                    if not chat:
                        continue
                    message = chat.group("message").strip()
                    if not message:
                        continue
                    msg_out.write(
                        json.dumps(
                            {
                                "source": source,
                                "line": line_number,
                                "time": match.group("time"),
                                "prefix": chat.group("prefix"),
                                "message": message,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    message_count += 1

    metadata = {
        "log_directory": str(logs),
        "sources": sources,
        "raw_chat_lines": raw_count,
        "player_messages": message_count,
        "raw_file": raw_path.name,
        "messages_file": messages_path.name,
        "warning": "Raw logs may contain other players' names and messages; keep them local.",
    }
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
