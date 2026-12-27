**Project:** `chat_translate` — **update existing entry**

**File** (one new `[[versions]]` record on top of main's 0.1.5):

- https://github.com/Awin-G/horizon-chat-translate/releases/download/v0.1.7/chat_translate-0.1.7.hmod

- [x] I made it, or I am allowed to publish it, under the licence the entry names.
- [ ] If it ports or translates another mod, the original's licence allows it (or its authors agreed), and my page credits and links the original.
- [x] It has no code, assets or data from Minecraft, Mojang or Microsoft, and nothing that harms players.
- [x] I read and accept the [mod policy](https://github.com/horizon-rust/horizon-mods/blob/main/MOD-POLICY.md): I am this project's author or publisher and responsible for it; the Horizon project is not.
- [x] The `source` link has the code this file was built from.
- [x] I ran `cargo horizon-mod check <file>` and it passed.

The port/translation box is unticked because this is original work, not a port or translation of another mod.

This supersedes the blocked 0.1.6 draft in this PR (0.1.6 was never published to the registry). The reviewer's blocking issue is fixed: `OPENAI_API_KEY` is now sent only to the configured `OPENAI_BASE_URL` / `OPENAI_API_BASE` endpoint; all other startup-discovery probe URLs (common local ports and `CHAT_TRANSLATE_SCAN_URLS`) receive no bearer token. A new unit test (`discovery_sends_the_api_key_only_to_the_configured_base_url`) covers it.

> **New release:** `chat_translate-0.1.7.hmod` (**596,201 bytes**, SHA-256
> `48d2ddc1eb8c43b47516ec1686fe296fa09daa31e403bb7284cbad8d702903f0`), built by the
> repository's release workflow from tag `v0.1.7` and passing `cargo horizon-mod check`.

### What's new in 0.1.7

- **`/ts` target languages and private messages.** `/translate` / `/ts` accept
  `/ts [@player] [#language] <message>`: `#language` overrides the Send language and
  `@player` sends the translation with `/msg <player> <translation>`. The rest of the line
  is the message with internal spaces preserved; `--` escapes a message starting with `@`/`#`.
- **`#` language and `@` player completion.** A custom Greedy command argument completes
  target languages by the current interface language's name or short code, and players from
  the client Tab list (falling back to recent chat peers), replacing only the current token.
- **UI-language language names.** All 145 language files now have CLDR/Babel-localized
  settings labels with region (`英语 (美国)` / `English (United States)`) and shorter `/ts`
  target names (`#西班牙语`, `#俄语`, `#繁体中文` / `#Chinese`, `#Spanish`,
  `#Traditional Chinese`). Short codes and English aliases still work; joke/constructed
  variants keep their native name when CLDR has none.
- **Private-message translation with isolated context.** Incoming `/msg` lines translate
  regardless of the Translate system messages toggle, keeping the sender prefix and styling;
  Show original / Fold original still apply. Outgoing `/msg` lines are recorded but not
  translated, and private context is per peer, separate from public chat.
- **Recommended model and dynamic discovery.** Added `hy-mt3-1.8b-mc:q8_0` with friendly
  localized labels, smallest-available first-run default, sorted/deduplicated `/v1/models`
  discovery, one-line model tooltips, missing-model hint, and removal of the
  `CHAT_TRANSLATE_MODEL` override so the visible choice is always sent.
- **Scoped API key in startup discovery.** `OPENAI_API_KEY` is only sent to the configured
  base URL; probe URLs receive no `Authorization` header.

### Verification

- `cargo fmt -- --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`:
  **36 passed, 3 ignored** (new tests cover `/ts` parsing, language aliases/UI names,
  `#`/`@` completion, private-message body/peer extraction, per-peer context isolation and
  key-scoped discovery).
- `python3 tools/verify_langs.py`: 145 languages x (31 setting keys + 145 localized
  settings names + 83 localized target names).
- `cargo horizon-mod build`, `check` and `fits` pass (`050b304 fits`); `uses.json` is synced
  from the built package. Release workflow built and published the asset from tag `v0.1.7`.
- In-game verification of the new `/ts` completion and private-chat paths is still pending;
  the earlier 0.1.3 two-client checks remain valid for unchanged UI behavior.
