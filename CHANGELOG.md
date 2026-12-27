# Changelog

## 0.1.7 — 2026-12-28

### Features

- **Recommended Minecraft model as the first-run default.** Added `hy-mt3-1.8b-mc:q8_0` to
  the built-in model list with a human-friendly localized label (`推荐 · Minecraft 聊天翻译
  1.8B（混元）` / `Hy-MT3 Minecraft 1.8B (Recommended)`), translating the Tencent Hy-MT3-1.8B
  context fine-tune into a name a player can recognize. Existing saved indices for the four
  previous built-in choices remain valid.
- **Smallest-available default selection.** After startup `/v1/models` discovery, the first-run
  default prefers the Minecraft fine-tune, then the smallest installed common translation model
  (`translategemma:4b` < `aya-expanse:8b` < `qwen3.5:9b` < `translategemma:12b`), then the first
  available model; with no reachable server it keeps `translategemma:4b`. A saved choice always
  wins.
- **Display names decoupled from API model IDs.** Built-in choices and the known recommended
  ID use localized friendly labels; unknown discovered IDs still show their raw API ID.
- **`CHAT_TRANSLATE_MODEL` no longer overrides the settings choice.** The visible selection is
  always the model sent in `/v1/chat/completions`, preventing stale launcher variables from
  silently switching models.
- **Stable discovery and missing-model hint.** Discovered IDs are sorted and static IDs are
  excluded from the appended list; a 404 / model-not-found error now includes an `ollama create`
  import hint in its message.
- **One-line Translation model tooltip in all 145 languages** (`OpenAI API` /
  `OpenAI-compatible API` / `OpenAI 兼容 API`), so it no longer covers the model selector.
- **Per-command target language and private messages.** `/translate` / `/ts` now accept
  `/ts [@player] [#language] <message>`: `#language` overrides the Send language and
  `@player` sends the translation as `/msg <player> <translation>`. Messages are the remaining
  text with internal spaces preserved; `--` escapes a message beginning with `@` or `#`.
- **UI-language language names.** All 145 language files now carry CLDR-localized names for
  the settings lists (with region, e.g. `英语 (美国)` / `English (United States)`) and shorter
  names for translation targets (e.g. `#西班牙语`, `#俄语`, `#繁体中文` / `#Chinese`,
  `#Spanish`, `#Traditional Chinese`). Joke/constructed variants keep their native names when
  CLDR has no accurate name. Short codes (`#es`, `#ru`, `#zh_tw`, `#zh-Hans`) remain accepted.
- **`#` language and `@` player completion.** A custom Greedy command argument provides
  suggestions for the current token: `#` lists the current interface language's target names
  (tooltip shows the code) or matching codes/aliases; `@` lists players from the client Tab
  list, falling back to recent chat peers. Only the token being typed is replaced.
- **Private-message translation and isolated context.** Incoming `/msg` lines are translated
  regardless of the Translate system messages toggle, keep the sender/prefix styling and
  honor Show original / Fold original. Outgoing `/msg` lines are recorded but not translated.
  Private chat context is stored per peer, separate from public chat, with the same TTL and
  line cap; `/ts @player` uses that peer's context.
- **Startup model discovery no longer leaks `OPENAI_API_KEY` to probe URLs.** The key is sent
  only to the configured `OPENAI_BASE_URL` / `OPENAI_API_BASE` endpoint; the extra local
  gateway ports and `CHAT_TRANSLATE_SCAN_URLS` candidates are queried without a bearer token.

ModelScope now publishes the merged Q8_0 GGUF (`hy-mt3-1.8b-mc-q8_0.gguf`) and `Modelfile`
for `ollama create hy-mt3-1.8b-mc:q8_0 -f Modelfile`, while keeping the 75 MB PEFT adapter.

## 0.1.6 — 2026-12-28

### Features

- **Dynamic model discovery in settings.** On startup the mod queries the OpenAI-compatible
  `/v1/models` endpoint on the configured `OPENAI_BASE_URL`, common local gateway ports
  (`11434`/`11435` Ollama, `3425` Magpie, `15721` CC Switch, `1234` LM Studio, `8000` vLLM,
  `8080`) and any extra URLs in `CHAT_TRANSLATE_SCAN_URLS`. Discovered model IDs are de-duplicated
  and appended to the Translation model setting (up to 40 entries) after the four built-in
  choices, so existing saved selections keep their meaning.
- Short timeouts keep the startup scan bounded; `CHAT_TRANSLATE_MODEL` still overrides the
  selected model.

### Verification

- `cargo test`: 30 passed, 3 ignored (new unit tests for `/v1/models` parsing, discovered-index
  resolution and gateway port coverage).
- `python3 tools/verify_langs.py`, `cargo horizon-mod build`, `check` and `fits` pass.

## 0.1.5 — 2026-12-27

### Features

- **Recent chat context for translations.** Incoming chat and `/translate` / `/ts`
  now carry up to **4 previous player-chat lines** (`Sender: original text`, oldest
  first) plus a list of **recently active player IDs** in the prompt. Requests carry
  a short `Recent chat` block, the active player IDs and an ID-preservation rule:
  player names, shorthand forms, `/commands` and Minecraft identifiers stay verbatim.
- Context is kept **in memory only**: last 8 player-chat lines for active IDs, a
  10-minute TTL, 200-character cap per line, consecutive duplicates dropped, and
  history cleared on logout. Join/leave lines, system announcements, overlays and
  cancelled messages never enter the history. The local player's own chat is kept
  as context but is still not translated back.
- The always-on context block uses only a short Minecraft/game **activation keyword**
  line, not the full Minecraft framing prompt. The keywords live in one tunable
  Rust constant (`CONTEXT_KEYWORDS` in `src/http.rs`); the current value is a short
  placeholder meant to be tuned later.
- When Simplified Chinese is the target and the current message hits the glossary,
  the full Minecraft framing and matched terms are still used, now together with
  the context block. Messages with no context keep the 0.1.4 prompts unchanged.
- `CHAT_TRANSLATE_MODEL` environment override selects the model without changing
  the settings model list (still `translategemma:4b`, `12b`, `aya-expanse:8b`,
  `qwen3.5:9b`). Useful for testing a locally fine-tuned model such as
  `hy-mt3-1.8b:q8_0` while the built-in list is frozen.
- Prompt-echo detection now also rejects echoed context blocks.

### Privacy

- The recent chat lines and player IDs in the context block are sent to the same
  configured API as the message being translated. The default endpoint is local
  Ollama on `127.0.0.1`; a remote endpoint receives that recent chat too. History is
  not written to disk and is cleared on logout.

### Documentation and verification

- `cargo test`: 27 passed, 3 ignored (sender parsing, context snapshot/ring,
  prompt construction, echo detection and existing behavior), plus the three live
  ignored tests passed against local Ollama (`translategemma:4b` generic and
  glossary paths, and `hy-mt3-1.8b:q8_0` with context preserving `2Lost`).
- `cargo horizon-mod build` produces the `.hmod` package; `cargo fmt` and the
  project language check are clean.
- The translator-model fine-tuning data is not yet regenerated against this prompt;
  the context keyword placeholder is intentionally tunable before that step.

## 0.1.4 — 2026-12-25

### Features

- **Minecraft/server glossary for Simplified Chinese**, gated by known terms: when a message
  contains a known term, the request gets Minecraft framing, a small always-on core
  (`mb`, `gm`, `dc`, `js`, `we cooked`, `goat`, BedWars/bw) and only the domain terms matched
  in that message. Messages with no known term keep the original generic prompt, so ordinary
  chat is not forced into a Minecraft context.
- The glossary table lives in `src/glossary.rs` (creeper, mace, chunks, spawn, grinder/farm,
  hopper/funnel, nautilus armor, enchantments, toast, solos/doubles). Matching is
  case-insensitive with ASCII word boundaries; the hints are original text, not game data.
  Other target languages are unchanged.
- A prompt-echo guard rejects a response that repeats the glossary/instruction text.

### Documentation and packaging

- README and NOTICE document the glossary table, its Simplified-Chinese scope and the fact that
  recent-message context is not part of this release.
- Settings and mod-list screenshots updated for 0.1.4; the earlier chat/echo/fold screenshots
  remain valid because their UI behavior is unchanged.
- Registry PR #4085 (0.1.2) was merged. The next registry update will add 0.1.3 and 0.1.4.

### Verification

- `cargo test`: 20 passed, 2 ignored; the new tests cover glossary matching, prompt gating,
  target-language scoping and prompt-echo detection.
- Both ignored live tests passed against local `translategemma:4b` (generic round trip and the
  glossary prompt for `The creeper is in the chunks.`).
- `python3 tools/verify_langs.py`: 145 language files x 30 setting keys pass.
- `cargo horizon-mod build` and `check`: package passes; `fits` reports `ee172b7` and `0342a42`
  both fit.
- Package: **482,310 bytes**, SHA-256
  `59fde15fd4d2a0c6083392128d0a79585f0b0a1f74e01def87ea953790610458`.

## 0.1.3 — 2026-12-25

### Features

- **New setting: Translate system messages**, default **ON**, in **Options > Mods > Chat
  Translate > Config**. It controls server and other non-player messages, including `/say`
  announcements and advancement/status lines. Turn it off to leave those messages in their
  original language; ordinary player chat still translates, and join/leave lines stay
  untranslated regardless.
- **145 language files** carry the new label and tooltip (30 setting keys total). Chinese
  labels/tooltips were corrected by hand; eight languages with unusable machine output use the
  English fallback for these two keys.

### Documentation and packaging

- README documents the system-message toggle and the updated eight-setting page.
- Settings and mod-list screenshots updated for 0.1.3; the earlier chat/echo/fold screenshots
  remain valid because the system toggle defaults to ON.
- The registry kit will gain a 0.1.3 version record after the open registry PR for 0.1.2 is
  merged; the 0.1.2 submission stays as submitted.

### Verification

- `cargo test`: 10 passed, 1 ignored (the live API test needs a local endpoint); the new test
  covers ordinary player chat versus `/say`/no-player system messages.
- `python3 tools/verify_langs.py`: 145 language files x 30 setting keys pass.
- `cargo horizon-mod build` and `check`: package passes.
- `cargo horizon-mod fits` against `ee172b7` and `0342a42`: both fit.
- Two offscreen clients + local offline dedicated server, 26.4.1 (`0342a42`): with the toggle
  on, `/say` translated for both players; with it off, `/say` stayed original while ordinary
  player chat still translated; turning it back on restored the `/say` translation.
- Package: **478,219 bytes**, SHA-256
  `e0d7df96d916a5141a135749c0dd0ee2abc17972f603f37dcc29bc9966e5eb2e`.

## 0.1.2 — 2026-12-25

### Features

- **Short command `/ts`**: `/ts <message>` is an alias of `/translate <message>`, with the same
  Send/Read language behavior, echo setting and master switch.
- **New setting: Fold original**, default **ON**, in **Options > Mods > Chat Translate >
  Config**. While Show original is on, the original is drawn as one gray line above the
  translation; line breaks become spaces and long originals are truncated to about 56 Latin
  characters (wide CJK characters count double) with `…`. Turn it off for the original's normal
  styling and full wrapping. It applies to incoming player chat and server announcements. Show
  original off still shows only the translation.
- **145 language files** carry the new label and tooltip. French, Spanish, Japanese, Korean and
  Simplified/Traditional Chinese labels/tooltips were corrected by hand after the local
  machine-translation pass.

### Documentation and packaging

- README documents `/ts`, Fold original, the 56-unit fold limit and the GitHub release
  install path.
- Settings and mod-list screenshots updated; the incoming-chat screenshot now shows the folded
  original and a separate fold-off screenshot was added. The registry kit has seven screenshots.
- The registry entry gains a 0.1.2 version block and keeps 0.1.1 and 0.1.0 for history.

### Verification

- `cargo test`: 9 passed, 1 ignored (the live API test needs a local endpoint); the new tests
  cover line collapsing/the 56-unit fold limit and the chat-type body extraction.
- `python3 tools/verify_langs.py`: 145 language files pass with the new keys.
- `cargo horizon-mod build` and `check`: package passes.
- `cargo horizon-mod fits` against `ee172b7` and `0342a42`: both fit.
- Two offscreen clients + local offline dedicated server, 26.4.1 (`0342a42`): `/ts` behaves like
  `/translate`; Fold original on draws the gray truncated original and normal translation; off
  draws the normal original; the master switch, Show original and echo settings still work.
- Package: **460,560 bytes**, SHA-256
  `7504da49314f2f5936b057f1bdb47d37c64a5819806ece39f377b8dc76c66e37`.

## 0.1.1 — 2026-12-25

### Features

- **New master switch: Enable translation**, default **ON**, at the top of **Options > Mods >
  Chat Translate > Config**. When off, incoming chat is left in its original language, no
  translation requests are made, and `/translate` reports that Chat Translate is off instead
  of sending.
- **New setting: Show translation echo**, default **OFF**, in **Options > Mods > Chat
  Translate > Config**. `/translate` still sends the translated message and the server's
  normal chat echo appears; turn this on to also show the mod's local
  `[translate] original → translated` line.
- **Show original is now separate from the `/translate` echo.** It still controls whether
  incoming messages show the original alongside the translation; it no longer controls
  whether `/translate` adds a local echo line.
- **145 language files** include the new setting label and tooltip. The German, Simplified
  Chinese, Traditional Chinese, Korean, Serbian, Somali and Kyrgyz labels/tooltips were
  corrected by hand after the local machine-translation pass.

### Documentation and packaging

- README documents the new setting, the default, the GitHub release install path and the
  source-archive caveat: use the repository or release URL, not a commit/tree URL, because
  the launcher's source packer does not carry `uses.json`.
- Settings and mod-list screenshots updated; an echo-off screenshot was added.
- `NOTICE` and the registry submission kit are unchanged in scope; the registry entry gains
  a 0.1.1 version block and keeps 0.1.0 for history.

### Verification

- `cargo test`: 7 passed, 1 ignored (the live API test needs a local endpoint).
- `python3 tools/verify_langs.py`: 145 language files pass with the new keys.
- `cargo horizon-mod build` and `check`: package passes.
- `cargo horizon-mod fits` against `ee172b7` and `0342a42`: both fit.
- Two offscreen clients + local offline dedicated server, 26.4.1 (`0342a42`): default echo
  off shows only the server's normal chat echo; Show translation echo on adds the local
  `[translate]` line; Show original still controls incoming messages.
- Package: **451,897 bytes**, SHA-256
  `a6ac2d1ec83978b450bf59f6ba530a66a8d23a814b426b56dd74ebc0e46865d0`.

## 0.1.0 — 2026-12-25

First packaged release.

### Features

- **Client-only native mod** for Horizon 26.3, pinned to `c666da0ce8ba97d5542e9d321d40f9df10455e29`
  with Mixins `e59da9094f0c2fdda6c627fe9eff22dec6a906f0`. Uses only the public mod API;
  no mixins, modules or game internals.
- **`/translate <message>`** client command: translates into the Send language (English by
  default) and sends the result as ordinary chat. Works in single-player, LAN, a Horizon
  dedicated server and a server without the mod.
- **Incoming chat translation**: player chat, server `/say` announcements and other server
  chat lines are translated into the Read language (interface language by default). Player
  names, click/hover components and the original formatting are preserved.
- **Server `/say` announcements** are translated for the receiving player and for the player
  who sent them. Ordinary chat from the local player is not translated back.
- **Join/leave lines** (`multiplayer.player.*`) are left to Horizon's own localization and
  are not translated again.
- **Show original** setting: on by default (original + translation); off replaces the body in
  place. A failed or empty translation falls back to the original.
- **Worker-thread requests**: the client tick only collects finished results and never waits
  on the API.
- **Four settings** in the native settings page, **Options > Mods > Chat Translate > Config**:
  Show original, Send language, Read language and Translation model.
- **145 Minecraft languages** in the chooser, with original UI label/tooltip language files
  for all of them. Language names are native names.
- **OpenAI-compatible API** with default `http://127.0.0.1:11434/v1`; endpoint and optional
  key come from `OPENAI_BASE_URL` / `OPENAI_API_BASE` and `OPENAI_API_KEY`. No config file and
  no bundled key.
- **Built-in model choices**: `translategemma:4b` (default), `translategemma:12b`,
  `aya-expanse:8b`, `qwen3.5:9b`.
- **Cross-version fit**: `cargo horizon-mod fits` reports `ee172b7` (2026-12-24) and
  `0342a42` (2026-12-25) fit the single `c666da0` package; the launcher recompiles the source
  against the build being played.

### Packaging and documentation

- README with screenshots, settings, environment variables, model choices, language
  fallbacks, compatibility, install steps, privacy notes and known limitations.
- `NOTICE` with third-party model/server credits, language-text provenance and contact
  information. `LICENSE` is MIT.
- Registry submission kit in `registry/`: `mods/chat_translate.toml.txt`,
  `icons/chat_translate.png`, five 1280x720 screenshots and `pr-body.md`.
- CI checks language files, `cargo fmt`, `cargo clippy`, `cargo test`, the pinned SDK,
  package build/check and the `uses.json` project-root copy. The release workflow builds
  `chat_translate-0.1.0.hmod` from the tag and publishes it with a SHA-256 file.

### Verification

- `cargo test`: 7 passed, 1 ignored (the live API test needs a local endpoint).
- `python3 tools/verify_langs.py`: 145 language files pass.
- `cargo horizon-mod build` and `cargo horizon-mod check`: package passes.
- `cargo horizon-mod fits` against `ee172b7` and `0342a42`: both fit.
- **In-game, 26.4.1 (`0342a42`), two offscreen clients + local offline dedicated server:**
  settings page, French→English incoming translation, `/translate 你好，世界！`→`Hello, world!`,
  Send language set to 简体中文 (`大家好`), Read language set to 简体中文
  (`晚上好，朋友们`), Show original off, server `/say` announcement translated for sender and
  receiver, own ordinary chat not translated, join/leave not duplicated.
- Screenshots are five 1280x720 JPEGs captured in the local test world.

### Known limitations

- OpenAI-compatible chat-completions APIs only; traditional MT APIs (for example MyMemory)
  are not supported in v1.
- `http://` endpoints only; use a local server or a local HTTP reverse proxy for TLS.
- The mod does not bundle, download, start or manage Ollama or any model.
- Translation quality, including the UI label translations, is the model's; not reviewed by
  native speakers.
- Message text goes to the configured endpoint. The default local Ollama keeps it on the same
  machine; a remote endpoint receives it.
- No per-server toggle and no custom prompt setting in v1.
- Some client-localized system lines other than `multiplayer.player.*` can still receive a
  paraphrase when already in the target language.
