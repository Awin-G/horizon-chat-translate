# Prompt experiment results

Date: 2026-12-25. Model: local `translategemma:4b`, target Simplified Chinese (`zh-Hans`),
temperature 0. All tests used the same 41-message challenge set from the last 30 minutes of
official-server chat (saved under the ignored `data/` directory).

The 41 messages included Minecraft terms, context-dependent replies, slang, typos, and some
German messages. Thirty-four had a paired translation from the current in-game prompt.

## Variants

- `baseline`: the current prompt (no Minecraft framing, no context).
- `mcN`: Minecraft framing plus the last N previous messages, for N = 0, 1, 2, 4, 8, 16.
- `mcNg`: the same, plus a compact Minecraft/server glossary. The glossary itself mentions
  Minecraft and lists common terms such as creeper, mace, chunks, spawn point, hopper, BedWars,
  enchantment names and common chat abbreviations.

## Targeted rubric

Sixteen cases were selected where the correct reading was reasonably clear. Each was scored
0/1/2 for meaning, terminology and context resolution (max 32). This is a small, hand-scored,
in-sample evaluation, not a held-out benchmark or a statistical significance test.

| Variant | Score |
|---|---:|
| baseline | 16 |
| mc0 | 13 |
| mc1 | 21 |
| mc2 | 19 |
| mc4 | 24 |
| mc8 | 17 |
| mc16 | 20 |
| mc0g | 27 |
| mc1g | 29 |
| mc2g | 30 |
| **mc4g** | **32** |
| mc8g | 23 |
| mc16g | 27 |

## Findings

1. **Minecraft framing alone helps terminology, but can hurt without context.** It fixed
   `chunks` (数据块 → 区块), `dc` (安德和迪克 → 掉线), `js` (JavaScript → 刚才/只是),
   `key toast` (早餐 → 钥匙), `doubles/solos` (演奏 → 双人/单人模式), and similar terms.
   Without context it sometimes changed a correct reading into a wrong one: `gm` became
   "进入游戏", `spawn` became "主世界", and `bist du raus?` became "你准备好了吗？".
2. **1–4 previous messages are the useful range.** The biggest gains came from the last
   1–4 messages: `i see` (我看到了 → 我明白了), `spawn` (主世界 → 出生点), `smp spawn`
   (SMP 实例 → SMP 服务器的出生点), `flaying` (飞行 → 继续玩), and `bist du raus?`.
   In the targeted rubric, 4 messages was the best balance in both sweeps.
3. **8+ messages are not better and often regress.** In the non-glossary sweep, 8 or 16
   messages changed `funnels` to 引流装置, produced unrelated output for `goat`, and lost
   `mace` in some variants. With the glossary, 8/16 still regressed on `i see`, `flaying`,
   `mace time`, `bist du raus` and `solos bw or doubles`. A larger context window is not a
   free accuracy gain for this small model.
4. **The compact glossary matters a lot.** It fixed the remaining domain/slang errors:
   `creeper grinder` → 苦力怕农场, `we cooked` → 我们赢了, `oh mb` → 我的错,
   `goat` → 大神, `bedwars` → 起床战争, `mace time` → 重锤时间,
   `nautilus armor` → 鹦鹉螺盔甲, and the enchantment names.

## Examples (source message only; player names omitted)

| Message | Current/baseline | `mc4g` |
|---|---|---|
| every smp spawn be like this | 每个 SMP 实例都像这样 | 每个 SMP 的出生点都是这样的 |
| i see | 我看到了 | 我明白了 |
| we cooked | 我们做了 | 我们赢了 |
| anyone got a clue how to stop spiders from spawning in a creeper grinder? | 有人知道如何阻止蜘蛛在“爬行者研磨器”中繁殖吗？ | 有没有人知道如何阻止蜘蛛在苦力怕农场中生成？ |
| mace time :D | 玛奇时间：D | 重锤时间：D |
| goat | 山羊 | 大神 |

## Selective glossary A/B

After the static-glossary sweep, two selective variants were tested on the same 41
messages:

- `mc4s`: match glossary terms from the **current message only**, plus the last 4
  messages of context.
- `mc4sc`: match glossary terms from the current message **and** the last 4 context
  messages.

On the same 16-case rubric, both scored **28/32**, versus **32/32** for the static
glossary (`mc4g`). Selective matching did fix some cases the static prompt missed
(for example `Mending` became 经验修补), but it lost `mace time` (开始工作了 instead of
重锤时间) and `flaying` (使用飞翼 instead of 继续玩). Matching the context in `mc4sc`
also added unrelated terms such as `dc`, `js` and `we cooked` to messages where they
were not relevant; it did not improve the score.

This is a small in-sample A/B, so it does not prove selective matching is worse in
general. It does show that for this 4B model, a shorter matched list is not
automatically more accurate: the model is sensitive to prompt format and to the
presence of a few priming terms. A hybrid worth testing is a small always-on core
of high-frequency server slang/abbreviations plus selectively matched domain terms,
using the same semicolon format as the static glossary.

## Recommendation

For the next runtime prompt iteration, try **Minecraft framing + a compact Minecraft
glossary + the last 4 previous messages**. Keep the context window configurable and cap it
at 4; do not enable 8 or more by default. Validate on new, held-out chat before changing the
default, because the 16 rubric cases were selected and scored in-sample and the model may
overfit the glossary.

The glossary is a prompt, not bundled game data. It should stay generic and avoid
server-specific rules or private information.

## Hybrid and gated hybrid

The hybrid shape was then tested: a small always-on core (`mb`, `gm`, `dc`, `js`,
`we cooked`, `goat`, BedWars/bw) plus domain terms matched in the current message.
Without context it fixed many domain cases, but the first wording echoed the prompt
once for a short `funnels` message and translated `agent` as 特工. Adding a clear
"Message to translate:" delimiter and a "do not repeat the term list" instruction
removed the prompt echo.

The runtime-friendly variant is **gated**: use the Minecraft framing + core +
matched domain terms only when at least one known term appears; otherwise use the
original generic prompt. On the same 16-case rubric, this no-context gated prompt
scored **26/32** versus **16/32** for the baseline. It fixed term-heavy cases
(`chunks`, `mace`, `creeper`, `spawn`, `BedWars`, `solos`/`doubles`, `funnels`)
while leaving general/context-only messages such as `agent`, `i see` and `flaying`
on the baseline prompt. This is the variant selected for the runtime; full context
remains a separate follow-up.
