#!/usr/bin/env python3
"""Generate UI-language-localized language names (CLDR via Babel).

Fills two key families in every assets/chat_translate/lang/<ui>.json:

    chat_translate.lang.<mc>       settings labels: localized language name + region
    chat_translate.target.<tg_key> /ts target-language names (one per translation target)

Joke/constructed Minecraft language variants keep their native names when CLDR
has no accurate mapping. Requires the `babel` package (system Python has it).
"""
import json
import os
from collections import defaultdict

from babel import Locale

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = json.load(open(os.path.join(ROOT, "tools", "languages.json"), encoding="utf-8"))
OUT = os.path.join(ROOT, "assets", "chat_translate", "lang")

# Minecraft language variants whose native name is not just a region of the
# base language; CLDR would give a misleading base-language label.
NATIVE_ONLY = {
    "en_pt", "en_ud", "enws", "enp", "lol_us", "qid", "qya_aa", "tok",
    "jbo_en", "tlh_aa", "vp_vl", "brb", "sxu", "bar", "ksh", "nds_de",
    "got_de", "lmo", "rpr", "szl", "vro", "ovd", "sah_sah", "ry_ua",
    "cbk_zam", "nah", "pls", "qcb_es", "tzo_mx", "esan", "lzh",
}

# UI locale overrides for MC codes Babel cannot parse directly or that are
# joke variants of English.
UI_LOCALE = {
    "en_ud": "en_US", "en_pt": "en_US", "enws": "en_US", "enp": "en_US",
    "lol_us": "en_US", "qid": "en_US", "qya_aa": "en_US", "tok": "en_US",
    "jbo_en": "en_US", "tlh_aa": "en_US", "vp_vl": "en_US",
    "zh_hk": "zh_Hant_HK", "zh_tw": "zh_Hant_TW", "zh_cn": "zh_CN",
    "no_no": "nb_NO", "nn_no": "nn_NO", "nb_no": "nb_NO",
    "be_latn": "be", "sr_cs": "sr_Latn_RS", "sr_sp": "sr_RS",
    "zlm_arab": "ms_Arab", "god_de": "de", "brb": "nl",
    "qya_aa": "en_US", "ry_ua": "uk_UA", "fil_ph": "fil_PH",
}

TG_OVERRIDE = {
    "zh-Hans": "zh_Hans",
    "zh-Hant": "zh_Hant",
}


def ui_locale(mc: str) -> Locale:
    if mc in UI_LOCALE:
        candidates = [UI_LOCALE[mc]]
    else:
        candidates = []
        if "_" in mc:
            lang, region = mc.split("_", 1)
            candidates.append(f"{lang}_{region.upper() if len(region) == 2 else region.capitalize()}")
        candidates.append(mc)
    for code in candidates:
        try:
            return Locale.parse(code)
        except Exception:
            pass
    return Locale.parse("en_US")


def localized_target_names(ui: Locale) -> dict[str, str]:
    """One localized name per distinct translation target tg."""
    result = {}
    fallback = Locale.parse("en_US")
    for lang in LANGS:
        tg = lang["tg"]
        if tg in result:
            continue
        key = TG_OVERRIDE.get(tg, tg)
        name = ui.languages.get(key) or ui.languages.get(tg.split("-")[0])
        if not name:
            name = fallback.languages.get(key) or fallback.languages.get(tg.split("-")[0])
        if not name:
            name = lang["name"]
        result[tg] = name
    return result


def settings_language_labels(ui: Locale) -> dict[str, str]:
    """Localized label for each MC language code, with region when known."""
    labels = {}
    fallback = Locale.parse("en_US")
    for lang in LANGS:
        mc = lang["mc"]
        if mc in NATIVE_ONLY:
            labels[mc] = lang["name"]
            continue
        if mc.startswith("zh_"):
            base_name = ui.languages.get("zh_Hant" if mc in ("zh_tw", "zh_hk") else "zh_Hans")
        else:
            code = mc.split("_", 1)[0]
            base_name = ui.languages.get(code)
            if not base_name:
                base_name = fallback.languages.get(code)
        if not base_name:
            labels[mc] = lang["name"]
            continue
        label = base_name
        if "_" in mc:
            region = mc.split("_", 1)[1].upper()
            if len(region) == 2:
                territory = ui.territories.get(region)
                if territory:
                    label = f"{base_name} ({territory})"
        labels[mc] = label
    # Keep settings labels unique so cycling through them is unambiguous.
    seen = defaultdict(list)
    for mc, label in labels.items():
        seen[label].append(mc)
    for label, codes in seen.items():
        if len(codes) > 1:
            for mc in codes:
                labels[mc] = f"{label} [{mc}]"
    return labels


def main():
    targets = {}
    for lang in LANGS:
        targets.setdefault(lang["tg"], None)
    target_keys = {
        tg: "chat_translate.target." + tg.lower().replace("-", "_") for tg in targets
    }
    for lang in LANGS:
        mc = lang["mc"]
        ui = ui_locale(mc)
        path = os.path.join(OUT, f"{mc}.json")
        data = json.load(open(path, encoding="utf-8"))
        for tmc, label in settings_language_labels(ui).items():
            data[f"chat_translate.lang.{tmc}"] = label
        for tg, name in localized_target_names(ui).items():
            data[target_keys[tg]] = name
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        if mc in ("zh_cn", "en_us", "ja_jp", "zh_tw"):
            labels = settings_language_labels(ui)
            names = localized_target_names(ui)
            print(
                mc,
                "lang:",
                {k: labels[k] for k in ("en_us", "fr_fr", "es_es", "ru_ru", "zh_cn", "zh_tw")},
                "targets:",
                {k: names[k] for k in ("en", "fr", "es", "ru", "zh-Hans", "zh-Hant")},
            )
    print("wrote", len(LANGS), "language files;", len(targets), "target keys")


if __name__ == "__main__":
    main()
