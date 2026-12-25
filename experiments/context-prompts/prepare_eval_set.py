#!/usr/bin/env python3
"""Choose a small, recent evaluation set from the extracted chat history.

The user's original request was to observe 30 minutes of official-server chat.
The historical logs cover that window, so this script selects the latest
30-minute slice instead of recording live traffic.

Selection favours messages with Minecraft-specific terms and adds some longer
ordinary chat messages for general quality. The output includes the preceding
few original messages as conversation context for the context-aware prompt.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MC_TERMS = [
    "creeper",
    "redstone",
    "tnt",
    "elytra",
    "nether",
    "end portal",
    "tp",
    "teleport",
    "base",
    "grief",
    "farm",
    "mob",
    "spawn",
    "chest",
    "diamond",
    "netherite",
    "villager",
    "trade",
    "enchant",
    "anvil",
    "shulker",
    "command",
    "lobby",
    "server",
    "minecraft",
    "pvp",
    "afk",
    "lag",
    "fps",
    "tps",
    "shard",
    "claim",
    "rank",
    "kit",
    "arena",
    "duel",
    "skyblock",
    "survival",
    "creative",
    "bedwars",
    "skywars",
    "parkour",
    "housing",
    "party",
    "guild",
    "clan",
    "seed",
    "biome",
    "portal",
    "beacon",
    "piston",
    "hopper",
    "comparator",
    "repeater",
    "obsidian",
    "bedrock",
    "armor",
    "sword",
    "bow",
    "arrow",
    "potion",
    "golden apple",
    "totem",
    "xp",
    "wither",
    "dragon",
    "bastion",
    "fortress",
    "ancient city",
    "trial chamber",
    "mace",
    "wind charge",
    "breeze",
]
TERM_PATTERN = re.compile(
    "|".join(rf"\b{re.escape(term)}\b" for term in MC_TERMS), re.IGNORECASE
)


def has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def ascii_letters(text: str) -> int:
    return sum(ch.isascii() and ch.isalpha() for ch in text)


def is_englishish(text: str) -> bool:
    return not has_cjk(text) and ascii_letters(text) >= 2


def term_hits(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in TERM_PATTERN.finditer(text)})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--messages",
        default="experiments/context-prompts/data/messages.jsonl",
    )
    parser.add_argument(
        "--out",
        default="experiments/context-prompts/data/eval-set.jsonl",
    )
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--context", type=int, default=4)
    parser.add_argument("--start", default="20:45:00")
    parser.add_argument("--end", default="21:16:59")
    args = parser.parse_args()

    rows = [
        json.loads(line)
        for line in Path(args.messages).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    # The two log files that cover the latest window. Within each file the
    # messages are in log order.
    source_order = ["2026-12-25-5.log.gz", "latest.log"]
    rows = [
        row
        for row in rows
        if row["source"] in source_order and args.start <= row["time"] <= args.end
    ]
    rows.sort(key=lambda row: (source_order.index(row["source"]), row["line"]))
    if not rows:
        raise SystemExit("no messages in the requested window")

    english = [i for i, row in enumerate(rows) if is_englishish(row["message"])]
    term_indices = [
        i
        for i in english
        if term_hits(rows[i]["message"])
    ]
    chosen = list(term_indices)
    remaining = [
        i
        for i in english
        if i not in chosen and len(rows[i]["message"].strip()) >= 20
    ]
    if len(chosen) < args.limit and remaining:
        need = args.limit - len(chosen)
        step = max(1, len(remaining) // need)
        for i in remaining[::step]:
            if len(chosen) >= args.limit:
                break
            chosen.append(i)
    chosen = sorted(set(chosen))[: args.limit]

    out = Path(args.out)
    with out.open("w", encoding="utf-8") as handle:
        for i in chosen:
            row = rows[i]
            before = rows[max(0, i - args.context) : i]
            handle.write(
                json.dumps(
                    {
                        "source": row["source"],
                        "line": row["line"],
                        "time": row["time"],
                        "prefix": row["prefix"],
                        "message": row["message"],
                        "terms": term_hits(row["message"]),
                        "context": [
                            {"prefix": c["prefix"], "message": c["message"]}
                            for c in before
                        ],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    print(
        json.dumps(
            {
                "window_messages": len(rows),
                "englishish": len(english),
                "term_messages": len(term_indices),
                "selected": len(chosen),
                "output": str(out),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
