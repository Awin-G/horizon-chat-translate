#!/usr/bin/env python3
"""Check the bundled language files and the language table."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = json.load(open(os.path.join(ROOT, "tools", "languages.json"), encoding="utf-8"))
LANG_DIR = os.path.join(ROOT, "assets", "chat_translate", "lang")
KEYS = {
    "chat_translate.setting.enabled",
    "chat_translate.setting.enabled.tooltip",
    "chat_translate.setting.show_original",
    "chat_translate.setting.show_original.tooltip",
    "chat_translate.setting.fold_original",
    "chat_translate.setting.fold_original.tooltip",
    "chat_translate.setting.translate_system",
    "chat_translate.setting.translate_system.tooltip",
    "chat_translate.setting.show_echo",
    "chat_translate.setting.show_echo.tooltip",
    "chat_translate.setting.send_language",
    "chat_translate.setting.send_language.tooltip",
    "chat_translate.setting.read_language",
    "chat_translate.setting.read_language.tooltip",
    "chat_translate.setting.model_id",
    "chat_translate.setting.model_id.tooltip",
    "chat_translate.lang.follow_ui",
}
MODELS = {
    "chat_translate.model.translategemma_4b",
    "chat_translate.model.translategemma_12b",
    "chat_translate.model.aya_expanse_8b",
    "chat_translate.model.qwen3_5_9b",
    "chat_translate.model.mc_1_8b",
}
MESSAGES = {
    "chat_translate.command.usage",
    "chat_translate.command.translating",
    "chat_translate.command.failed",
    "chat_translate.command.empty",
    "chat_translate.error.no_model",
    "chat_translate.error.http",
    "chat_translate.error.empty_response",
    "chat_translate.chat.original",
    "chat_translate.chat.translation",
}
TARGETS = {
    "chat_translate.target." + lang["tg"].lower().replace("-", "_")
    for lang in LANGS
}

mc = {lang["mc"] for lang in LANGS}
assert len(mc) == len(LANGS), "duplicate Minecraft language codes"
assert len(LANGS) == 145, f"expected 145 languages, found {len(LANGS)}"
files = {name[:-5] for name in os.listdir(LANG_DIR) if name.endswith(".json")}
assert files == mc, f"language file set differs: missing {sorted(mc - files)}, extra {sorted(files - mc)}"

for lang in LANGS:
    code = lang["mc"]
    data = json.load(open(os.path.join(LANG_DIR, f"{code}.json"), encoding="utf-8"))
    names = {f"chat_translate.lang.{lang['mc']}" for lang in LANGS}
    required = KEYS | MODELS | MESSAGES | names | TARGETS
    missing = required - set(data)
    assert not missing, f"{code}: missing {sorted(missing)}"
    empty = [key for key in required if not str(data[key]).strip()]
    assert not empty, f"{code}: empty {empty}"

en = json.load(open(os.path.join(LANG_DIR, "en_us.json"), encoding="utf-8"))
for lang in LANGS:
    key = f"chat_translate.lang.{lang['mc']}"
    assert key in en and en[key].strip(), f"en_us.json has no language name for {key}"
print(
    f"ok: {len(LANGS)} languages x ({len(KEYS | MODELS | MESSAGES)} setting keys"
    f" + {len(LANGS)} language names + {len(TARGETS)} target names)"
)
