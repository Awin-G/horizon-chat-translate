**Project:** `chat_translate` — **update existing entry**

**File** (one new `[[versions]]` record):

- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.5/chat_translate-0.1.5.hmod

- [x] I made it, or I am allowed to publish it, under the licence the entry names.
- [ ] If it ports or translates another mod, the original's licence allows it (or its authors agreed), and my page credits and links the original.
- [x] It has no code, assets or data from Minecraft, Mojang or Microsoft, and nothing that harms players.
- [x] I read and accept the [mod policy](https://github.com/horizon-rust/horizon-mods/blob/main/MOD-POLICY.md): I am this project's author or publisher and responsible for it; the Horizon project is not.
- [x] The `source` link has the code this file was built from.
- [x] I ran `cargo horizon-mod check <file>` and it passed.

The port/translation box is unticked because this is original work, not a port or translation of another mod; no upstream code, assets or language text is used.

This updates the existing `chat_translate` entry with **0.1.5**, keeping 0.1.4–0.1.0 for history.

> **New release:** `chat_translate-0.1.5.hmod` (**487,542 bytes**, SHA-256
> `b75dd5db87263d6eff24bc6d969bbfef5a50294f5e6cee2d63f3560e49b764a3`), built by the
> repository's release workflow and passing `cargo horizon-mod check`.

### What's new in 0.1.5

- **Recent chat and player-ID context.** Incoming chat and `/translate` / `/ts` requests now carry up to **4 previous player-chat lines** (`Sender: original text`, oldest first) and a list of **recently active player IDs** from the last 8 player-chat lines within a 10-minute window. The prompt asks the model to translate only the current message and keep player names, shorthand forms (e.g. `2lost` for `2Lost4Minecraft`), `/commands` and Minecraft identifiers verbatim. Context is in memory only, 200 characters per line, drops consecutive exact duplicates and is cleared on logout; join/leave, system announcements, overlays and cancelled messages are not recorded. The local player's own chat is kept as context but is still not translated back.
- **Short activation keywords, not full framing.** The always-on context block uses only a short tunable game-keyword line (`CONTEXT_KEYWORDS` in `src/http.rs`, a placeholder in 0.1.5). The full Minecraft framing prompt remains only in the gated Simplified Chinese glossary branch. Messages without context keep the 0.1.4 prompts unchanged.
- **`CHAT_TRANSLATE_MODEL` environment override.** Selects a model ID without changing the built-in settings list (`translategemma:4b`, `translategemma:12b`, `aya-expanse:8b`, `qwen3.5:9b`).
- **README recommendation.** The README now recommends Tencent **Hy-MT3-1.8B** (`tencent/Hy-MT3-1.8B-GGUF` on Hugging Face and ModelScope, Apache 2.0). It is not bundled; the local context tests used a Q8_0 Ollama import named `hy-mt3-1.8b:q8_0` selected with `CHAT_TRANSLATE_MODEL`.
- Prompt-echo detection now also rejects echoed context blocks.
- **Privacy note updated:** recent chat lines and player IDs in the context block are sent to the same configured API as the translated message (local Ollama by default). Context is memory-only and cleared on logout.

### Verification

- `cargo test`: **27 passed, 3 ignored**. The three ignored live tests passed against local Ollama: `translategemma:4b` generic round trip, `translategemma:4b` glossary prompt, and `hy-mt3-1.8b:q8_0` with context (`yo 2lost what should i play? solos bw or doubles` preserves `2Lost` and no longer returns `我输了`).
- `python3 tools/verify_langs.py`: 145 language files x 30 setting keys pass.
- `cargo horizon-mod build`, `check` and `fits` pass; the release asset is 487,542 bytes with the SHA above. `uses.json` is updated (178 API items); `cargo horizon-mod fits` reports `ee172b7` and `0342a42` both fit.
- **0.1.5 context behavior is not separately in-game tested**; it is covered by unit tests (sender extraction, context snapshot/ring, prompt construction, echo detection) and live Ollama API tests. The official-server end-to-end context run is still pending. Earlier in-game checks (0.1.3 UI/system-toggle on 26.4.1 `0342a42`, two offscreen clients, local offline dedicated server) remain valid; the seven screenshots are unchanged and still accurate.

### Build proof

- Built with `cargo-horizon-mod` at the manifest's pinned Horizon `c666da0ce8ba97d5542e9d321d40f9df10455e29` (Mixins `e59da9094f0c2fdda6c627fe9eff22dec6a906f0`), using only the public mod API. The release workflow built the same asset from tag `v0.1.5`. `uses.json` is in the package and the source contains no `unsafe` code.
- Local `cargo horizon-mod check` on `chat_translate-0.1.5.hmod` passes: 487,542 bytes, `b75dd5db...`.

No other registry entry is changed.
