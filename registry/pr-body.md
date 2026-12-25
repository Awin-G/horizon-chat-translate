**Project:** `chat_translate` — **update existing entry**

**Files** (two new `[[versions]]` records):

- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.4/chat_translate-0.1.4.hmod
- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.3/chat_translate-0.1.3.hmod

- [x] I made it, or I am allowed to publish it, under the licence the entry names.
- [ ] If it ports or translates another mod, the original's licence allows it (or its authors agreed), and my page credits and links the original.
- [x] It has no code, assets or data from Minecraft, Mojang or Microsoft, and nothing that harms players.
- [x] I read and accept the [mod policy](https://github.com/horizon-rust/horizon-mods/blob/main/MOD-POLICY.md): I am this project's author or publisher and responsible for it; the Horizon project is not.
- [x] The `source` link has the code this file was built from.
- [x] I ran `cargo horizon-mod check <file>` and it passed.

The port/translation box is unticked because this is original work, not a port or translation of another mod; no upstream code, assets or language text is used.

This updates the existing `chat_translate` entry. The entry keeps `0.1.2`, `0.1.1` and `0.1.0` for history; `0.1.4` is the current release. `0.1.3` was released while the initial entry PR was under review and is included here for history.

> **Current release:** `chat_translate-0.1.4.hmod` (**482,310 bytes**, SHA-256
> `59fde15fd4d2a0c6083392128d0a79585f0b0a1f74e01def87ea953790610458`).
> **Previous added version:** `chat_translate-0.1.3.hmod` (**478,219 bytes**, SHA-256
> `e0d7df96d916a5141a135749c0dd0ee2abc17972f603f37dcc29bc9966e5eb2e`). Both are built by the
> repository's release workflow and pass `cargo horizon-mod check`.

### What's new

- **0.1.4 — gated Minecraft/server glossary prompt for Simplified Chinese.** When a message contains a known term, the translation request adds Minecraft framing, a small always-on core of server abbreviations (`mb`, `gm`, `dc`, `js`, `we cooked`, `goat`, BedWars/bw) and only the domain terms matched in that message. Messages without a known term keep the generic prompt, so ordinary chat is not forced into a Minecraft context. The glossary table (`src/glossary.rs`) covers creeper, mace, chunks, spawn, grinder/farm, hopper/funnel, nautilus armor, enchantments, toast, solos/doubles and is original text, not game data. Other target languages are unchanged. A prompt-echo guard rejects responses that repeat the glossary/instruction text. Recent-message context is not part of this release.
- **0.1.3 — Translate system messages setting (default On).** Turn it off to leave server and other non-player messages, including `/say` announcements and advancement/status lines, in their original language; ordinary player chat still translates and join/leave stays untranslated. The settings page now has eight settings (Translation model is below the scroll).
- The settings/mod-list screenshots were refreshed for 0.1.4; the other five screenshots still show the unchanged chat, echo and fold behavior.

### Verification

- `cargo test`: 20 passed, 2 ignored (the live API tests need a local endpoint). Both ignored live tests passed against local `translategemma:4b`: the generic round trip and the glossary prompt for `The creeper is in the chunks.`
- `python3 tools/verify_langs.py`: 145 language files x 30 setting keys pass.
- `cargo horizon-mod build`, `check` and `fits` pass (0.1.4: 482,310 bytes, SHA above; 0.1.3: 478,219 bytes, SHA above). `cargo horizon-mod fits` reports `ee172b7` and `0342a42` both fit. The registry-pinned checker passes both release assets.
- **0.1.3 in-game on 26.4.1 (`0342a42`), two offscreen clients and a local offline dedicated server:** eight-setting page (Translation model below the scroll); `/say` translated with the setting on; with it off `/say` stayed original while ordinary player chat still translated; turning it back on restored `/say`; the earlier UI checks (master switch, Show original, Fold original, echo, `/ts`, Send/Read language, own-chat and join/leave handling) still pass.
- **0.1.4** changes only the translation prompt and is covered by the unit and live API tests; it was not separately in-game tested. The seven 1280x720 JPEG screenshots are in `screenshots/chat_translate/`; in-game imagery belongs to its respective authors.

### Build proof

- Built with `cargo-horizon-mod` at the manifest's pinned Horizon `c666da0ce8ba97d5542e9d321d40f9df10455e29` (Mixins `e59da9094f0c2fdda6c627fe9eff22dec6a906f0`), using only the public mod API. The release workflow built the same digests from tags `v0.1.4` and `v0.1.3`; `uses.json` is in both packages and the source contains no `unsafe` code.
- The registry-pinned checker at Horizon `ee172b7b26ebc080a62d0914363e5e3c4de68c84` passes `chat_translate-0.1.4.hmod` (482,310 B, `59fde15f...`) and `chat_translate-0.1.3.hmod` (478,219 B, `e0d7df96...`).

No other registry entry is changed.
