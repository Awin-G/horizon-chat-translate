# Minecraft-context prompt experiment

Goal: test whether a translation prompt that explicitly mentions **Minecraft**
(and optionally recent chat context) produces more accurate chat translations
than the current plain prompt.

This is a research branch. The mod's runtime prompt has not been changed.

## Data

The running Horizon client writes received chat lines to its log. The official
server's player chat is logged as `[CHAT] <player> » <message>`. When the mod
is active, the next `[CHAT]` line is the processed line with a literal `\n`
between the original body and the translation.

`extract_chat_history.py` reads `latest.log` and the rotated `.log.gz` files and
writes, under `data/` (ignored by git):

- `chat-history.raw.log`: every `[CHAT]` line, with source file, line and time;
- `messages.jsonl`: cleaned player messages with the player prefix and message;
- `metadata.json`: source files and counts.

Raw chat contains other players' names and messages. Keep `data/` local and do
not publish it without permission. The branch's `.gitignore` excludes it.

## Prompt variants

The evaluation will compare the current prompt with variants that:

1. **Minecraft framing:** explicitly say the text comes from a Minecraft
   multiplayer server, describe Minecraft's game terms (blocks, mining, crafting,
   redstone, mobs, survival, etc.), and ask for natural in-game terminology.
2. **Minecraft framing + conversation context:** include a few recent messages
   so the model can resolve pronouns, references and continuing topics.

The target language for the first pass is Simplified Chinese (`zh-Hans`), matching
the player's current read language in the log. The model is the local
`translategemma:4b`; no remote or qwen model is used.

## Status

- History extraction: **2,044** player messages from the available Horizon logs (4,963 raw
  `[CHAT]` lines), saved under the ignored `data/` directory. The historical logs made a live
  30-minute recording unnecessary.
- Challenge set: 41 recent messages (Minecraft terms, context-dependent replies, slang and
  typos), with up to 16 preceding messages each and 34 paired current translations.
- Prompt comparison: **done** (two sweeps, 16-case targeted rubric). `mc4g` (Minecraft
  framing + compact glossary + the last 4 previous messages) scored best; 8+ context messages
  regressed on several cases.
- Selective glossary A/B: matching only terms in the current message (`mc4s`) or the
  current message plus 4 context messages (`mc4sc`) both scored 28/32, below the static
  glossary's 32/32. The idea reduces prompt size but did not improve accuracy in this small
  sample; a hybrid test is suggested in [RESULTS.md](RESULTS.md).
- Hybrid/gated test: the no-context gated hybrid (`mc0hg`) scored 26/32 vs 16/32 for the
  baseline and was selected for the runtime prompt; see [RESULTS.md](RESULTS.md).
- Runtime change: implementing the gated hybrid for Simplified Chinese.
