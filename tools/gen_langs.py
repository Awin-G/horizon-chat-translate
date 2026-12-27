#!/usr/bin/env python3
"""Generate the mod's 145 language files.

Setting labels and tooltips are translated with the local TranslateGemma model.
Joke and unsupported Minecraft languages use the translation of their parent
language (see languages.json). Language names are native names and live in
en_us.json; other files fall back to them.
"""
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = json.load(open(os.path.join(ROOT, "tools", "languages.json"), encoding="utf-8"))
OUT = os.path.join(ROOT, "assets", "chat_translate", "lang")
MODEL = os.environ.get("TRANSLATE_MODEL", "translategemma:4b")
URL = os.environ.get("TRANSLATE_URL", "http://127.0.0.1:11434/api/chat")

STRINGS = {
    "chat_translate.setting.enabled": "Enable translation",
    "chat_translate.setting.enabled.tooltip": "Master switch for the mod. When off, incoming messages stay in their original language and /translate is disabled.",
    "chat_translate.setting.show_original": "Show original",
    "chat_translate.setting.show_original.tooltip": "Show the original message alongside the translation.",
    "chat_translate.setting.fold_original": "Fold original",
    "chat_translate.setting.fold_original.tooltip": "Show the original as one gray line above the translation.",
    "chat_translate.setting.translate_system": "Translate system messages",
    "chat_translate.setting.translate_system.tooltip": "Translate server and system messages that are not ordinary player chat (including /say announcements). Turn off to leave them in their original language.",
    "chat_translate.setting.show_echo": "Show translation echo",
    "chat_translate.setting.show_echo.tooltip": "Show the mod's local 'original → translated' line when you use /translate.",
    "chat_translate.setting.send_language": "Send language",
    "chat_translate.setting.send_language.tooltip": "Language that /translate sends messages in.",
    "chat_translate.setting.read_language": "Read language",
    "chat_translate.setting.read_language.tooltip": "Language incoming messages are translated into.",
    "chat_translate.setting.model_id": "Model",
    "chat_translate.setting.model_id.tooltip": "OpenAI-compatible API",
    "chat_translate.lang.follow_ui": "Follow interface",
}

MODELS = {
    "chat_translate.model.translategemma_4b": "TranslateGemma 4B",
    "chat_translate.model.translategemma_12b": "TranslateGemma 12B",
    "chat_translate.model.aya_expanse_8b": "Aya Expanse 8B",
    "chat_translate.model.qwen3_5_9b": "Qwen 3.5 9B",
    "chat_translate.model.mc_1_8b": "Hy-MT3 Minecraft 1.8B (Recommended)",
}

MESSAGES = {
    "chat_translate.command.usage": "Usage: /translate <message>",
    "chat_translate.command.translating": "Translating...",
    "chat_translate.command.failed": "Translation failed: {error}",
    "chat_translate.command.empty": "Nothing to translate.",
    "chat_translate.error.no_model": "No model is configured.",
    "chat_translate.error.http": "The translation server could not be reached.",
    "chat_translate.error.empty_response": "The translation server returned an empty response.",
    "chat_translate.chat.original": "Original",
    "chat_translate.chat.translation": "Translation",
}


def translate(text, tg_code, tg_name):
    prompt = (
        f"You are a professional English (en) to {tg_name} ({tg_code}) translator. "
        f"Your goal is to accurately convey the meaning and nuances of the original English text "
        f"while adhering to {tg_name} grammar, vocabulary, and cultural sensitivities. "
        f"Produce only the {tg_name} translation, without any additional explanations or commentary. "
        f"Please translate the following English text into {tg_name}:\n\n{text}"
    )
    body = {
        "model": MODEL,
        "stream": False,
        "messages": [{"role": "user", "content": prompt}],
        "options": {"temperature": 0},
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
            out = data.get("message", {}).get("content", "").strip()
            if out:
                return out
        except Exception as e:
            if attempt == 2:
                raise
            time.sleep(2)
    raise RuntimeError("empty translation")


def main():
    os.makedirs(OUT, exist_ok=True)
    # One translation per distinct target language; copy to every MC code that maps to it.
    groups = {}
    for lang in LANGS:
        groups.setdefault(lang["tg"], []).append(lang)

    # English is the source; write it directly.
    en = dict(STRINGS)
    en.update(MODELS)
    en.update(MESSAGES)
    for lang in LANGS:
        en[f"chat_translate.lang.{lang['mc']}"] = lang["name"]
    json.dump(en, open(os.path.join(OUT, "en_us.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for tg_code, langs in sorted(groups.items()):
        if tg_code == "en":
            continue
        tg_name = langs[0]["tg_name"]
        translated = {}
        for key, text in STRINGS.items():
            translated[key] = translate(text, tg_code, tg_name)
            print(f"{tg_code:10} {key.split('.')[-1]:20} {translated[key]}", flush=True)
        translated.update(MODELS)
        translated.update(MESSAGES)
        for lang in langs:
            path = os.path.join(OUT, f"{lang['mc']}.json")
            json.dump(translated, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"wrote {len(langs)} files for {tg_code}", flush=True)


if __name__ == "__main__":
    main()
    try:
        import gen_lang_names

        gen_lang_names.main()
    except ImportError as error:
        print(f"warning: run tools/gen_lang_names.py after gen_langs.py: {error}")
