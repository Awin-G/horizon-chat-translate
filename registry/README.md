# Registry submission kit

Files for the update pull request to `horizon-rust/horizon-mods`:

| File | Destination in the registry PR |
|---|---|
| `mods/chat_translate.toml.txt` | `mods/chat_translate.toml` |
| `icons/chat_translate.png` | `icons/chat_translate.png` |
| `screenshots/chat_translate/01..07-*.jpg` | `screenshots/chat_translate/01..07-*.jpg` |
| `pr-body.md` | Pull request description |

The entry's current release and the PR body match **`v0.1.4`**:
`chat_translate-0.1.4.hmod` (**482,310 bytes**, SHA-256
`59fde15fd4d2a0c6083392128d0a79585f0b0a1f74e01def87ea953790610458`). The update also
adds `0.1.3` (`chat_translate-0.1.3.hmod`, **478,219 bytes**, SHA-256
`e0d7df96d916a5141a135749c0dd0ee2abc17972f603f37dcc29bc9966e5eb2e`). The entry keeps
`0.1.2` (`chat_translate-0.1.2.hmod`, 460,560 bytes, SHA-256
`7504da49314f2f5936b057f1bdb47d37c64a5819806ece39f377b8dc76c66e37`), `0.1.1`
(451,897 bytes, SHA-256
`a6ac2d1ec83978b450bf59f6ba530a66a8d23a814b426b56dd74ebc0e46865d0`) and `0.1.0`
(SHA-256 `2f4b520290620912117dcf96ae2cb2dcaadba9d3d5394465d9c34226e6b35564`) for
history.

The initial PR [#4085](https://github.com/horizon-rust/horizon-mods/pull/4085) was
merged. The follow-up PR
[#4099](https://github.com/horizon-rust/horizon-mods/pull/4099) adds 0.1.4 and
0.1.3; the `stage`, `fetch`, `rerun` and `check` checks pass, and registry review
is pending.

## Install from GitHub note

The release asset is the supported GitHub install path. Use the repository URL
`https://github.com/Awin-G/horizon-chat-translate` (or its
`.../releases/tag/v0.1.4` URL): the launcher resolves the latest release and
installs `chat_translate-0.1.4.hmod`, which carries `uses.json`.

Do **not** use a commit or branch URL for an API-only native mod. With no release
asset, the launcher downloads the source archive and packs it itself; that source
packer does not carry the project's `uses.json`, so the launcher reports that the
package was made by an older tool and does not use it on a newer build. This is a
launcher source-pack path, not a missing file in this repository. If an earlier
source install exists, remove it and add the repository URL again after the release
exists; an update of a commit-based origin follows the source path and will not
switch to the release asset.

## What the entry says

- **Kind:** `native-mod`, source-only; `game = "26.3"`, package pinned to Horizon
  `c666da0ce8ba97d5542e9d321d40f9df10455e29` and Mixins
  `e59da9094f0c2fdda6c627fe9eff22dec6a906f0`.
- **Side:** `client`; no server install, no join-time mod check. The mod talks to an
  OpenAI-compatible API configured by the player, defaulting to local Ollama.
- **No bundled data:** no Minecraft/Mojang jars, assets, language files, world data
  or game-code tables. The 145 language files are the mod's own UI strings.
- **No bundled model/server:** TranslateGemma, Ollama, LM Studio, vLLM and other
  models/servers are external projects; the README and NOTICE say so.
- **Settings:** Enable translation (master switch, default On), Show original
  (default On), Fold original (default On), Translate system messages (default On),
  Show translation echo (default Off), Send language, Read language and Translation
  model. The settings page has eight rows; Translation model is below the scroll.
- **Commands:** `/translate <message>` and the short alias `/ts <message>`.
- **Privacy:** message text goes to the endpoint the player configures; the default
  is `127.0.0.1:11434`. No API key or configured remote endpoint is in the package;
  the default localhost URL is built into the code.
- **Limitations:** OpenAI-compatible chat-completions APIs only, `http://` only, no
  bundled model/server, no per-server toggle, no custom prompt and no user-editable
  glossary. The built-in glossary is a static Rust table in `src/glossary.rs`,
  currently only for Simplified Chinese and only when a known term appears; the
  runtime does not keep recent-message context.
- **Screenshots:** seven 1280×720 JPEGs, 90–166 KB each, captured in a local Horizon
  test world with a local offline dedicated server. In-game imagery belongs to its
  respective authors.

## Policy notes for reviewers

- **Original mod, not a port or translation.** The Rust code is original work by
  Awin-G. No upstream mod code, assets or language text is included. The name and
  icon are original.
- **No Mojang data.** The mod's UI translations are original AI-assisted text; the
  package contains no Minecraft language file, asset, data-pack file or jar.
- **External API is opt-in.** The player supplies the endpoint/key through the
  environment. The default Ollama endpoint is local; a remote endpoint receives the
  message text. The key is sent only when non-empty and is never logged.
- **Source-only native package.** The registry check may inspect it without
  compiling; the launcher compiles it against the exact signed SDK when the player
  installs it. `uses.json` is included in the package and kept in the project root
  for the launcher's `native-build`.
- **No server-side code.** The package is `side = "client"`; nothing is executed on
  a server and no server content is required.
- **AI-assisted UI translations.** The 145 language files are machine-generated
  (local `translategemma:4b` for translation of the mod's own labels) and not
  reviewed by native speakers; the README and entry say so. Corrections are welcome.
- **Verification limits.** In-game testing covered 26.4.1 (`0342a42`) with two
  clients, a local offline dedicated server and the default model. The other three
  model choices and remote/TLS endpoints were not separately tested; the README
  and entry list the known limitations. The 0.1.4 glossary prompt is covered by unit
  tests and two live-API tests; it was not separately tested in-game.

## Screenshots

| File | Content |
|---|---|
| `01-settings.jpg` | Options > Mods > Chat Translate > Config: Enable translation, Show original, Fold original, Translate system messages, Show translation echo, Send language, Read language (Translation model is below the scroll). |
| `02-mods-page.jpg` | The mod in Horizon's native mod list (icon, license, authors, description). |
| `03-chat-fr-en.jpg` | Incoming French chat with Fold original on: gray truncated original line above the translation. |
| `04-translate-zh-en.jpg` | `/translate 你好，世界！` with Show translation echo on: the local `[translate]` line and the server's `Hello, world!` echo. |
| `05-server-say.jpg` | A server `/say` announcement with the gray original above the translated announcement. |
| `06-translate-echo-off.jpg` | `/translate 晚安` with the default echo off: only the server's `Good night` echo. |
| `07-chat-fold-off.jpg` | Incoming chat with Fold original off: the original keeps its normal styling and wrapping. |

All seven are copies of the repository `screenshots/` files. The test server was
`online-mode=false` on `127.0.0.1:25575`; the screenshots contain no API key or
endpoint.
