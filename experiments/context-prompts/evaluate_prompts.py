#!/usr/bin/env python3
"""Compare the current translation prompt with Minecraft-context prompts.

The current prompt is the control. Other variants explicitly mention Minecraft;
they differ only in how many previous chat messages they include. The model is
the local translategemma:4b through an OpenAI-compatible endpoint, matching the
mod's default.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

TARGET_NAME = "简体中文"
TARGET_CODE = "zh-Hans"
MODEL = "translategemma:4b"

BASELINE = (
    "You are a professional translator. Translate the following text into "
    "{target_name} ({target_code}). Produce only the translation, without any "
    "additional explanations or commentary.\n\n{message}"
)
MC_BASE = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Chat messages may contain Minecraft-specific terms, "
    "abbreviations, and server slang. Translate the following message into "
    "{target_name} ({target_code}), using natural Chinese and standard Minecraft "
    "terminology. Produce only the translation, without any additional "
    "explanations or commentary.\n\n{message}"
)
MC_CONTEXT = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Chat messages may contain Minecraft-specific terms, "
    "abbreviations, and server slang. Translate the current message into "
    "{target_name} ({target_code}), using natural Chinese and standard Minecraft "
    "terminology. Use the recent chat below to understand the current message, "
    "but translate only the current message. Produce only the translation, "
    "without any additional explanations or commentary.\n\n"
    "Recent chat (oldest to newest):\n{context}\n\nCurrent message:\n{message}"
)
MC_GLOSSARY_BASE = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Translate the following message into {target_name} "
    "({target_code}), using natural Chinese and standard Minecraft terminology. "
    "Produce only the translation, without any additional explanations or "
    "commentary.\n\n"
    "Common Minecraft and server terms (use these when they fit the context):\n"
    "creeper = 苦力怕; mace = 重锤; chunks = 区块; spawn point = 出生点; "
    "spawning = 生成; mob grinder/farm = 刷怪塔/农场; hopper (funnel) = 漏斗; "
    "BedWars = 起床战争 (or BedWars); bw = BedWars; mb = 我的错; gm = 早上好; "
    "dc = 掉线; js = just/只是; we cooked = 我们赢了/干得漂亮; goat = GOAT/大神; "
    "nautilus armor = 鹦鹉螺盔甲; Mending = 经验修补; Unbreaking = 耐久; "
    "Fortune = 时运; Efficiency = 效率; Sharpness = 锋利.\n\n{message}"
)
MC_GLOSSARY = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Translate the current message into {target_name} "
    "({target_code}), using natural Chinese and standard Minecraft terminology. "
    "Use the recent chat below to understand the current message, but translate "
    "only the current message. Produce only the translation, without any "
    "additional explanations or commentary.\n\n"
    "Common Minecraft and server terms (use these when they fit the context):\n"
    "creeper = 苦力怕; mace = 重锤; chunks = 区块; spawn point = 出生点; "
    "spawning = 生成; mob grinder/farm = 刷怪塔/农场; hopper (funnel) = 漏斗; "
    "BedWars = 起床战争 (or BedWars); bw = BedWars; mb = 我的错; gm = 早上好; "
    "dc = 掉线; js = just/只是; we cooked = 我们赢了/干得漂亮; goat = GOAT/大神; "
    "nautilus armor = 鹦鹉螺盔甲; Mending = 经验修补; Unbreaking = 耐久; "
    "Fortune = 时运; Efficiency = 效率; Sharpness = 锋利.\n\n"
    "Recent chat (oldest to newest):\n{context}\n\nCurrent message:\n{message}"
)
MC_SELECTIVE_BASE = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Translate the following message into {target_name} "
    "({target_code}), using natural Chinese and standard Minecraft terminology. "
    "Produce only the translation, without any additional explanations or "
    "commentary.\n\n{terms}{message}"
)
MC_SELECTIVE_CONTEXT = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Translate the current message into {target_name} "
    "({target_code}), using natural Chinese and standard Minecraft terminology. "
    "Use the recent chat below to understand the current message, but translate "
    "only the current message. Produce only the translation, without any "
    "additional explanations or commentary.\n\n{terms}"
    "Recent chat (oldest to newest):\n{context}\n\nCurrent message:\n{message}"
)
MC_HYBRID_BASE = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Translate the following message into {target_name} "
    "({target_code}), using natural Chinese and standard Minecraft terminology. "
    "Produce only the translation of the message below, without any additional "
    "explanations, commentary, or the term list itself.\n\n"
    "Common Minecraft and server terms (use these when they fit the context):\n"
    "{terms}.\n\nMessage to translate:\n{message}"
)
MC_HYBRID_CONTEXT = (
    "You are a professional translator for Minecraft multiplayer chat. Minecraft "
    "is a sandbox game about mining, crafting, building, exploring, fighting "
    "mobs, and redstone. Translate the current message into {target_name} "
    "({target_code}), using natural Chinese and standard Minecraft terminology. "
    "Use the recent chat below to understand the current message, but translate "
    "only the current message. Produce only the translation of the current "
    "message, without any additional explanations, commentary, or the term list "
    "itself.\n\n"
    "Common Minecraft and server terms (use these when they fit the context):\n"
    "{terms}.\n\n"
    "Recent chat (oldest to newest):\n{context}\n\n"
    "Current message to translate:\n{message}"
)

# One entry per glossary fact. The patterns are matched case-insensitively with
# word boundaries so the prompt only carries terms that occur in the chat.
GLOSSARY_ENTRIES = [
    (r"\bcreeper(?:s)?\b", "creeper = 苦力怕"),
    (r"\bmace(?:s)?\b", "mace = 重锤"),
    (r"\bchunks?\b", "chunks = 区块"),
    (
        r"\bspawn point\b|\bsmp spawn\b|\bthe spawn\b|\bgo to (?:the )?spawn\b",
        "spawn point = 出生点",
    ),
    (r"\bspawning\b", "spawning = 生成"),
    (
        r"\bmob grinder(?:s)?\b|\bgrinder(?:s)?\b|\bmob farm(?:s)?\b|\bfarm(?:s)?\b",
        "mob grinder/farm = 刷怪塔/农场",
    ),
    (r"\bhoppers?\b|\bfunnels?\b", "hopper (funnel) = 漏斗"),
    (
        r"\bbedwars\b|\bbed wars\b|\bbw\b",
        "BedWars = 起床战争 (or BedWars); bw = BedWars",
    ),
    (r"\bmb\b", "mb = 我的错"),
    (r"\bgm\b", "gm = 早上好"),
    (r"\bdc\b", "dc = 掉线"),
    (r"\bjs\b", "js = just/只是"),
    (r"\bwe cooked\b", "we cooked = 我们赢了/干得漂亮"),
    (r"\bgoat\b", "goat = GOAT/大神"),
    (r"\bnautilus(?: armor)?\b", "nautilus armor = 鹦鹉螺盔甲"),
    (r"\bmending\b", "Mending = 经验修补"),
    (r"\bunbreaking\b", "Unbreaking = 耐久"),
    (r"\bfortune\b", "Fortune = 时运"),
    (r"\befficiency\b", "Efficiency = 效率"),
    (r"\bsharpness\b", "Sharpness = 锋利"),
]

# The runtime hybrid: a small always-on core plus terms matched in the current
# message. These core entries are deliberately short and high-frequency; the
# longer list stays selective so it can grow without bloating every request.
HYBRID_CORE = [
    "mb = 我的错",
    "gm = 早上好",
    "dc = 掉线",
    "js = just/只是",
    "we cooked = 我们赢了/干得漂亮",
    "goat = GOAT/大神",
    "BedWars = 起床战争 (or BedWars); bw = BedWars",
]
HYBRID_CORE_PATTERNS = [
    r"\bmb\b",
    r"\bgm\b",
    r"\bdc\b",
    r"\bjs\b",
    r"\bwe cooked\b",
    r"\bgoat\b",
    r"\bbedwars\b|\bbed wars\b|\bbw\b",
]
HYBRID_DOMAIN_ENTRIES = [
    (r"\bcreeper(?:s)?\b", "creeper = 苦力怕"),
    (r"\bmace(?:s)?\b", "mace = 重锤"),
    (r"\bchunks?\b", "chunks = 区块"),
    (
        r"\bspawn point\b|\bsmp spawn\b|\bthe spawn\b|\bgo to (?:the )?spawn\b"
        r"|\bspawn(?:s)?\b|\bspawning\b",
        "spawn point = 出生点; spawning = 生成",
    ),
    (
        r"\bmob grinder(?:s)?\b|\bgrinder(?:s)?\b|\bmob farm(?:s)?\b|\bfarm(?:s)?\b",
        "mob grinder/farm = 刷怪塔/农场",
    ),
    (r"\bhoppers?\b|\bfunnels?\b", "hopper (funnel) = 漏斗"),
    (r"\bnautilus(?: armor)?\b", "nautilus armor = 鹦鹉螺盔甲"),
    (r"\bmending\b", "Mending = 经验修补"),
    (r"\bunbreaking\b", "Unbreaking = 耐久"),
    (r"\bfortune\b", "Fortune = 时运"),
    (r"\befficiency\b", "Efficiency = 效率"),
    (r"\bsharpness\b", "Sharpness = 锋利"),
    (r"\btoast(?:s)?\b", "toast (notification) = 提示/通知"),
    (r"\bsolos?\b", "solos = 单人模式"),
    (r"\bdoubles?\b", "doubles = 双人模式"),
]


def matched_entries(texts: list[str], entries=GLOSSARY_ENTRIES) -> list[str]:
    joined = "\n".join(texts)
    return [
        label
        for pattern, label in entries
        if re.search(pattern, joined, re.IGNORECASE)
    ]


def matched_glossary(texts: list[str]) -> list[str]:
    return matched_entries(texts, GLOSSARY_ENTRIES)


def has_hybrid_terms(text: str) -> bool:
    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in HYBRID_CORE_PATTERNS
    ) or bool(matched_entries([text], HYBRID_DOMAIN_ENTRIES))


def terms_section(entries: list[str]) -> str:
    if not entries:
        return ""
    return (
        "Common Minecraft and server terms matched in this chat "
        "(use these when they fit the context):\n"
        + "\n".join(f"- {entry}" for entry in entries)
        + "\n\n"
    )


def context_count(variant: str, available: int) -> int:
    if variant == "baseline" or variant == "mc0":
        return 0
    if variant.startswith("mc") and (variant.endswith("s") or variant.endswith("sc")):
        suffix = "sc" if variant.endswith("sc") else "s"
        try:
            return min(int(variant[2 : -len(suffix)]), available)
        except ValueError:
            raise SystemExit(f"unknown variant: {variant}")
    if variant.startswith("mc") and variant.endswith("h"):
        try:
            return min(int(variant[2:-1]), available)
        except ValueError:
            raise SystemExit(f"unknown variant: {variant}")
    if variant.startswith("mc") and variant.endswith("hg"):
        try:
            return min(int(variant[2:-2]), available)
        except ValueError:
            raise SystemExit(f"unknown variant: {variant}")
    if variant.endswith("g") and variant.startswith("mc"):
        try:
            return min(int(variant[2:-1]), available)
        except ValueError:
            raise SystemExit(f"unknown variant: {variant}")
    if variant.startswith("mc"):
        try:
            return min(int(variant[2:]), available)
        except ValueError:
            raise SystemExit(f"unknown variant: {variant}")
    raise SystemExit(f"unknown variant: {variant}")


def variant_contexts(message: dict, variants: list[str], max_context: int) -> dict[str, str]:
    prompts: dict[str, str] = {}
    for variant in variants:
        if variant == "baseline":
            prompts[variant] = BASELINE.format(
                target_name=TARGET_NAME,
                target_code=TARGET_CODE,
                message=message["message"],
            )
            continue
        if variant == "mc0":
            prompts[variant] = MC_BASE.format(
                target_name=TARGET_NAME,
                target_code=TARGET_CODE,
                message=message["message"],
            )
            continue
        if variant.startswith("mc") and (variant.endswith("s") or variant.endswith("sc")):
            count = context_count(variant, max_context)
            context = message["context"][-count:] if count else []
            select_from_context = variant.endswith("sc")
            texts = [message["message"]]
            if select_from_context:
                texts.extend(item["message"] for item in context)
            terms = terms_section(matched_glossary(texts))
            if context:
                context_text = "\n".join(
                    f"{item['prefix']}: {item['message']}" for item in context
                )
                prompts[variant] = MC_SELECTIVE_CONTEXT.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    terms=terms,
                    context=context_text,
                    message=message["message"],
                )
            else:
                prompts[variant] = MC_SELECTIVE_BASE.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    terms=terms,
                    message=message["message"],
                )
            continue
        if variant.startswith("mc") and variant.endswith("h"):
            count = context_count(variant, max_context)
            context = message["context"][-count:] if count else []
            terms = HYBRID_CORE + matched_entries(
                [message["message"]], HYBRID_DOMAIN_ENTRIES
            )
            terms_text = "; ".join(terms)
            if context:
                context_text = "\n".join(
                    f"{item['prefix']}: {item['message']}" for item in context
                )
                prompts[variant] = MC_HYBRID_CONTEXT.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    terms=terms_text,
                    context=context_text,
                    message=message["message"],
                )
            else:
                prompts[variant] = MC_HYBRID_BASE.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    terms=terms_text,
                    message=message["message"],
                )
            continue
        if variant.startswith("mc") and variant.endswith("hg"):
            count = context_count(variant, max_context)
            if has_hybrid_terms(message["message"]):
                terms = HYBRID_CORE + matched_entries(
                    [message["message"]], HYBRID_DOMAIN_ENTRIES
                )
                terms_text = "; ".join(terms)
                context = message["context"][-count:] if count else []
                if context:
                    context_text = "\n".join(
                        f"{item['prefix']}: {item['message']}" for item in context
                    )
                    prompts[variant] = MC_HYBRID_CONTEXT.format(
                        target_name=TARGET_NAME,
                        target_code=TARGET_CODE,
                        terms=terms_text,
                        context=context_text,
                        message=message["message"],
                    )
                else:
                    prompts[variant] = MC_HYBRID_BASE.format(
                        target_name=TARGET_NAME,
                        target_code=TARGET_CODE,
                        terms=terms_text,
                        message=message["message"],
                    )
            else:
                prompts[variant] = BASELINE.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    message=message["message"],
                )
            continue
        if variant.startswith("mc") and variant.endswith("g"):
            count = context_count(variant, max_context)
            context = message["context"][-count:] if count else []
            context_text = "\n".join(
                f"{item['prefix']}: {item['message']}" for item in context
            )
            if context_text:
                prompts[variant] = MC_GLOSSARY.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    context=context_text,
                    message=message["message"],
                )
            else:
                prompts[variant] = MC_GLOSSARY_BASE.format(
                    target_name=TARGET_NAME,
                    target_code=TARGET_CODE,
                    message=message["message"],
                )
            continue
        if not variant.startswith("mc"):
            raise SystemExit(f"unknown variant: {variant}")
        count = context_count(variant, max_context)
        if count < 1 or count > max_context:
            raise SystemExit(f"context length outside the prepared data: {variant}")
        context = message["context"][-count:]
        context_text = "\n".join(
            f"{item['prefix']}: {item['message']}" for item in context
        )
        if not context_text:
            prompts[variant] = MC_BASE.format(
                target_name=TARGET_NAME,
                target_code=TARGET_CODE,
                message=message["message"],
            )
        else:
            prompts[variant] = MC_CONTEXT.format(
                target_name=TARGET_NAME,
                target_code=TARGET_CODE,
                context=context_text,
                message=message["message"],
            )
    return prompts


def post_chat(messages: list[dict]) -> str:
    base = (
        os.environ.get("OPENAI_BASE_URL")
        or os.environ.get("OPENAI_API_BASE")
        or "http://127.0.0.1:11434/v1"
    ).rstrip("/")
    url = base + "/chat/completions"
    body = json.dumps(
        {
            "model": MODEL,
            "messages": messages,
            "temperature": 0,
            "stream": False,
        }
    ).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    key = os.environ.get("OPENAI_API_KEY", "")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {error.code}: {detail}") from error
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise RuntimeError(f"unexpected response: {str(payload)[:300]}") from error
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("empty response")
    return content.strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--eval-set",
        default="experiments/context-prompts/data/eval-set.jsonl",
    )
    parser.add_argument(
        "--out",
        default="experiments/context-prompts/data/prompt-eval.jsonl",
    )
    parser.add_argument(
        "--variants",
        default="baseline,mc0,mc1,mc2,mc4,mc8,mc16",
    )
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-context", type=int, default=16)
    args = parser.parse_args()

    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    rows = [
        json.loads(line)
        for line in Path(args.eval_set).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit:
        rows = rows[: args.limit]
    out = Path(args.out)
    completed: dict[tuple[str, int], dict] = {}
    if args.resume and out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            completed[(record["source"], record["line"])] = record

    started = time.time()
    written = 0
    with out.open("a" if args.resume else "w", encoding="utf-8") as handle:
        for index, row in enumerate(rows, 1):
            key = (row["source"], row["line"])
            if key in completed and all(v in completed[key]["outputs"] for v in variants):
                continue
            prompts = variant_contexts(row, variants, args.max_context)
            outputs: dict[str, str] = {}
            for variant in variants:
                prompt = prompts[variant]
                for attempt in range(2):
                    try:
                        outputs[variant] = post_chat(
                            [{"role": "user", "content": prompt}]
                        )
                        break
                    except Exception as error:
                        if attempt:
                            outputs[variant] = f"ERROR: {error}"
                        else:
                            time.sleep(1)
            record = {
                "source": row["source"],
                "line": row["line"],
                "time": row["time"],
                "prefix": row["prefix"],
                "message": row["message"],
                "current_translation": row.get("current_translation"),
                "outputs": outputs,
                "context_counts": {
                    v: context_count(v, len(row["context"]))
                    for v in variants
                },
                "glossary_terms": {
                    v: matched_glossary(
                        [row["message"]]
                        + (
                            [
                                item["message"]
                                for item in row["context"][
                                    -context_count(v, len(row["context"])) :
                                ]
                            ]
                            if v.endswith("sc")
                            else []
                        )
                    )
                    for v in variants
                    if v.startswith("mc") and (v.endswith("s") or v.endswith("sc"))
                },
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            written += 1
            print(
                f"[{index}/{len(rows)}] {row['source']}:{row['line']} "
                f"{', '.join(variants)} ({time.time() - started:.0f}s)",
                flush=True,
            )
    print(
        json.dumps(
            {
                "messages": len(rows),
                "new_records": written,
                "variants": variants,
                "out": str(out),
                "elapsed_seconds": round(time.time() - started),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
