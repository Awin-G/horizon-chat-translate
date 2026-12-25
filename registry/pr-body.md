**Project:** `chat_translate` — **new entry**

**Files** (three new `[[versions]]` records):

- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.2/chat_translate-0.1.2.hmod
- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.1/chat_translate-0.1.1.hmod
- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.0/chat_translate-0.1.0.hmod

- [x] I made it, or I am allowed to publish it, under the licence the entry names.
- [ ] If it ports or translates another mod, the original's licence allows it (or its authors agreed), and my page credits and links the original.
- [x] It has no code, assets or data from Minecraft, Mojang or Microsoft, and nothing that harms players.
- [x] I read and accept the [mod policy](https://github.com/horizon-rust/horizon-mods/blob/main/MOD-POLICY.md): I am this project's author or publisher and responsible for it; the Horizon project is not.
- [x] The `source` link has the code this file was built from.
- [x] I ran `cargo horizon-mod check <file>` and it passed.

The port/translation box is unticked because this is original work, not a port or translation of another mod; no upstream code, assets or language text is used.

> **New native mod for Horizon 26.3.** `chat_translate` 0.1.2 is a client-only
> chat translation mod. The current release asset is `chat_translate-0.1.2.hmod`
> (**460,560 bytes**, SHA-256
> `7504da49314f2f5936b057f1bdb47d37c64a5819806ece39f377b8dc76c66e37`). The entry
> also includes the earlier `0.1.1` and `0.1.0` versions for history
> (`chat_translate-0.1.1.hmod`, 451,897 bytes, SHA-256
> `a6ac2d1ec83978b450bf59f6ba530a66a8d23a814b426b56dd74ebc0e46865d0`; and
> `chat_translate-0.1.0.hmod`, SHA-256
> `2f4b520290620912117dcf96ae2cb2dcaadba9d3d5394465d9c34226e6b35564`). All are
> built by the repository's release workflow; the packages are source-only and
> pass `cargo horizon-mod check`.

### What it does

- **Enable translation** is the master switch, on by default. When off, incoming
  chat stays in its original language, no translation requests are made, and
  `/translate` reports that Chat Translate is off instead of sending.
- `/translate <message>` and its short alias `/ts <message>` are client commands:
  they translate into the player's
  **Send language** (English by default) and send the result as ordinary chat, so
  the server sees a normal chat line. It works in single-player, on LAN, on a
  Horizon dedicated server and on a server without the mod.
- Incoming chat is translated into the player's **Read language** (the interface
  language by default). Player names, click/hover components and the original
  formatting are preserved.
- **Server `/say` announcements** (chat type `minecraft:say_command`) are
  translated for the receiving player and for the player who sent them. Ordinary
  chat from the local player is not translated back, so output does not loop.
- **Join/leave lines** (`multiplayer.player.*`) are left to Horizon's own
  localization and are not translated again.
- **Show original** applies to incoming messages and is on by default; off replaces
  the message body in place, so only the translation is drawn. A failed or empty
  translation falls back to the original.
- **Fold original** is on by default while Show original is on. The original message
  text is drawn as one gray line above the translation; line breaks become spaces
  and long originals are truncated to about 56 Latin characters (wide CJK
  characters count double) with `…`. The translation keeps the sender/decoration
  when available. Turn it off for the original's normal styling and full wrapping.
- **Show translation echo** is off by default. `/translate` still sends and the
  server's normal chat echo appears; turn this on to also add the local
  `[translate] original → translated` line.
- Requests run on a worker thread; the client tick only collects finished results.
- **145 Minecraft languages** in the chooser; the mod's own labels, tooltips and
  language-choice text are translated for all of them. Those UI translations are
  original AI-assisted text and have not been reviewed by native speakers.

### Settings and API

Options > Mods > Chat Translate > Config has seven settings: **Enable translation**
(master switch, default On), **Show original** (default On), **Fold original**
(default On), **Show translation echo** (default Off), **Send language** (default
English), **Read language** (default Same as interface language) and **Translation
model** (default TranslateGemma 4B; built-in choices `translategemma:4b`,
`translategemma:12b`, `aya-expanse:8b`, `qwen3.5:9b`).

There is no config file and no API URL/key setting. The endpoint and optional key
come from `OPENAI_BASE_URL` / `OPENAI_API_BASE` (default
`http://127.0.0.1:11434/v1`, Ollama's OpenAI-compatible endpoint) and
`OPENAI_API_KEY` (empty by default; sent only when non-empty and never logged). The
mod POSTs to `<base>/chat/completions`. Only `http://` endpoints are supported in
this build; use a local server or a local HTTP reverse proxy for TLS. The mod does
not bundle, download, start or manage Ollama or any model.

### Compatibility

The package is a source-only native mod pinned to Horizon
`c666da0ce8ba97d5542e9d321d40f9df10455e29` (26.3) and Mixins
`e59da9094f0c2fdda6c627fe9eff22dec6a906f0`, using only the public mod API (no mixins,
modules or game internals). `cargo horizon-mod fits` reports `ee172b7` (2026-12-24)
and `0342a42` (2026-12-25) fit the single package. A separate test copy pinned to
`ee172b7` also compiled, with none of the 160 API items it uses changed. The
launcher recompiles the source against the build the player is playing.

### Verification

- `cargo test`: 9 passed, 1 ignored (the live API test needs a local endpoint).
- `python3 tools/verify_langs.py`: 145 language files pass.
- `cargo horizon-mod build`, `check` and `fits`: pass; the package is 460,560 bytes
  with the SHA-256 above.
- **In-game on 26.4.1 (`0342a42`), two offscreen clients and a local offline
  dedicated server:** seven-setting page; Enable translation off leaves incoming
  chat original and makes `/translate` report `[chat_translate] Chat Translate is
  off.`; Enable translation on restores translation; Show original off draws only
  the translation; Fold original on draws the gray truncated original and normal
  translation, and off draws the original with normal styling; Show translation
  echo off shows only the server's normal echo, and on adds
  `[translate] 你好，世界！ → Hello, world!`; `/ts 你好，世界！` behaves like
  `/translate`; French→English incoming chat; `/translate 你好，世界！` →
  `Hello, world!`; Send language set to 简体中文
  → `大家好`; Read language set to 简体中文 → `晚上好，朋友们`; `/say Serveur:
  Bonjour à tous les joueurs` → `Host: Hello everyone!` for sender and receiver; own
  ordinary chat not translated; join/leave not duplicated.
- Seven 1280×720 JPEG screenshots are in the repository and this PR's
  `screenshots/chat_translate/`: settings, mod list, folded and unfolded incoming
  chat, `/translate` echo on and echo off, and a server `/say` translation. They were
  captured in a local
  test world with a local offline dedicated server; in-game imagery belongs to its
  respective authors.

### Build proof

- Built with `cargo-horizon-mod` at the manifest's pinned Horizon
  `c666da0ce8ba97d5542e9d321d40f9df10455e29` (Mixins
  `e59da9094f0c2fdda6c627fe9eff22dec6a906f0`): `cargo horizon-mod build` produced
  `chat_translate-0.1.2.hmod`, **460,560 bytes**, SHA-256
  `7504da49314f2f5936b057f1bdb47d37c64a5819806ece39f377b8dc76c66e37`; the release
  workflow built the same digest from tag `v0.1.2`. `uses.json` is in the package;
  the source contains no `unsafe` code.
- The registry-pinned checker at Horizon
  `ee172b7b26ebc080a62d0914363e5e3c4de68c84` runs `cargo horizon-mod check` cleanly
  on all three release assets at their entry SHAs: 0.1.2 (460,560 B,
  `7504da49…`), 0.1.1 (451,897 B, `a6ac2d1e…`) and 0.1.0 (426,131 B,
  `2f4b5202…`). `cargo horizon-mod fits` reports `ee172b7` and `0342a42` fit the
  0.1.2 package. Local checks: `cargo fmt -- --check`, `cargo clippy --all-targets
  -- -D warnings`, `cargo test` (9 passed, 1 ignored), `python3
  tools/verify_langs.py` (145 languages × 28 setting keys).

### Policy notes

- **Original mod, not a port or translation.** New Rust code and original UI text
  by Awin-G; no upstream mod code, assets or language text. The name and icon are
  original.
- **No Mojang data.** No Minecraft/Mojang jars, assets, language files, data-pack
  files, world data or game-code tables are in the repository or package. The 145
  language files are the mod's own UI strings.
- **External API is opt-in.** The player supplies the endpoint/key. The default
  Ollama endpoint is local; a remote endpoint receives the message text. No API key,
  remote endpoint, account, model weights or server implementation is bundled; the
  default localhost URL is built into the code.
- **Source-only native package.** `side = "client"`; no server-side code. `uses.json`
  is in the package and kept at the project root for the launcher's `native-build`.
- **Limitations:** OpenAI-compatible chat-completions APIs only; traditional MT APIs
  such as MyMemory are not supported in v1. `http://` only. No per-server toggle or
  custom prompt. Translation quality, including the UI label translations, is the
  model's; the other three model choices and remote/TLS endpoints were not separately
  tested.

No existing registry entry is changed.
