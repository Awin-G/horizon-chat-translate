#!/usr/bin/env python3
"""Build the local challenge set with previous-message context."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SOURCE_ORDER = ["2026-12-25-5.log.gz", "latest.log"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--messages",
        default="experiments/context-prompts/data/messages.jsonl",
    )
    parser.add_argument(
        "--raw",
        default="experiments/context-prompts/data/chat-history.raw.log",
    )
    parser.add_argument(
        "--keys",
        default="experiments/context-prompts/data/challenge-keys.jsonl",
    )
    parser.add_argument(
        "--out",
        default="experiments/context-prompts/data/eval-set.jsonl",
    )
    parser.add_argument("--context", type=int, default=16)
    parser.add_argument("--start", default="20:45:00")
    parser.add_argument("--end", default="21:16:59")
    args = parser.parse_args()

    all_rows = [
        json.loads(line)
        for line in Path(args.messages).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    window = [
        row
        for row in all_rows
        if row["source"] in SOURCE_ORDER and args.start <= row["time"] <= args.end
    ]
    window.sort(key=lambda row: (SOURCE_ORDER.index(row["source"]), row["line"]))
    index = {(row["source"], row["line"]): i for i, row in enumerate(window)}

    raw_by_source: dict[str, list[tuple[int, str]]] = {}
    for line in Path(args.raw).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", 3)
        if len(parts) != 4:
            continue
        source, line_number, _time, text = parts
        raw_by_source.setdefault(source, []).append((int(line_number), text))
    for entries in raw_by_source.values():
        entries.sort()

    def current_translation(row: dict) -> str | None:
        entries = raw_by_source.get(row["source"], [])
        original = next((text for line, text in entries if line == row["line"]), None)
        if original is None:
            return None
        candidates = [(line, text) for line, text in entries if row["line"] < line <= row["line"] + 3]
        for _line, text in candidates:
            if "\\n" not in text:
                continue
            before, after = text.split("\\n", 1)
            if before.strip() == original.strip() or before.strip().endswith(row["message"].strip()):
                translation = after.strip()
                prefix = row["prefix"].strip() + " » "
                if translation.startswith(prefix):
                    translation = translation[len(prefix) :].strip()
                return translation
        return None

    chosen = []
    for key_line in Path(args.keys).read_text(encoding="utf-8").splitlines():
        if not key_line.strip():
            continue
        key = json.loads(key_line)
        position = index.get((key["source"], key["line"]))
        if position is None:
            raise SystemExit(f"selected message not found: {key}")
        row = window[position]
        before = window[max(0, position - args.context) : position]
        chosen.append(
            {
                "source": row["source"],
                "line": row["line"],
                "time": row["time"],
                "prefix": row["prefix"],
                "message": row["message"],
                "context": [
                    {"prefix": c["prefix"], "message": c["message"]} for c in before
                ],
                "current_translation": current_translation(row),
            }
        )

    out = Path(args.out)
    with out.open("w", encoding="utf-8") as handle:
        for row in chosen:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {
                "selected": len(chosen),
                "with_current_translation": sum(
                    row["current_translation"] is not None for row in chosen
                ),
                "output": str(out),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
