# Owner review 1: passages

Owner, 2026-12-18: "Also add some other relevant readings so it's not only rainbow passage."

Research: `docs/research/extra-passages.md` (texts and licences), `docs/research/passage-shift-results.md` (do the measures shift with the text). No app code in this round.

## Owner decision, 2026-12-18

Owner: "Approved." The five recommendations below are approved as written:

1. Add The North Wind and the Sun (Townsend 1867 wording), *Bakery* and *Storm*.
2. Townsend's wording, not the 1912 IPA printing.
3. Compare only sessions of the same text; the text joins the change rule's setup key with its own reason, shown as "Not compared · Different text"; no per-text offsets; the Map and the perception estimate still show for every text, marked with the text's icon.
4. The choice lives on the Read step as four tiles, defaulting to the last text used; no Settings entry.
5. Progress shows one text at a time with a text control; the other texts' sessions are faint and not joined.

Built from these mockups on 2026-12-18 (`docs/research/extra-passages.md`, list of required changes). Choices made at build, not shown in the mockups: a goal keeps one start session; on Progress it counts only when it is a session of the chosen text (else the first session of that text); on Home the goal row says "Different text" when its start session and the latest session are of different texts. A file chosen on Home is analysed as the text last used (no picker there).

## Screens

| screen | light | dark |
|---|---|---|
| Choose the text (Read step, before recording) | `png/passage-pick-390.png`, `png/passage-pick-1440.png` | `png/passage-pick-dark-390.png`, `png/passage-pick-dark-1440.png` |
| Choose another text: one badge, said once | `png/passage-pick-wind-390.png`, `-1440` | `png/passage-pick-wind-dark-390.png`, `-1440` |
| Result: Not compared · Different text | `png/passage-result-390.png`, `-1440` | `png/passage-result-dark-390.png`, `-1440` |
| Result: same text, compared | `png/passage-result-same-390.png`, `-1440` | |
| Progress: one text at a time | `png/passage-progress-390.png`, `-1440` | `png/passage-progress-dark-390.png`, `-1440` |
| Progress: the other text | `png/passage-progress-wind-390.png`, `-1440` | `png/passage-progress-wind-dark-390.png`, `-1440` |

Mockups: `mockups/passage-pick.html`, `passage-result.html`, `passage-progress.html` (shared parts `assets/passages.js`, `passages.css`, `passages-icons.js`). Rendered with `render.cjs --only passage`.

## What the design does

- **Mark per text.** Each text has a Lucide icon in a tinted square (Rainbow `rainbow`, North Wind `wind`, Bakery `croissant`, Storm `cloud-rain-wind`). The same mark names the text in the picker, the result, the chart legend and the session list. Names are 1-2 words.
- **Choice lives on the Read step**, above the text, while nothing is recording. Four tiles; dots under each = your sessions with that text (a number from 6 up). Default: the text of your last session. No Settings entry.
- **Said once.** Picking a text other than your usual one shows one badge, "Compared only with North Wind". Nothing else explains it on the main screens.
- **Not compared · Different text.** On the result, the change row shows the two marks with ≠ between them and "Not compared · Different text". It is the same claim state as "Different mic", with its own reason.
- **Progress per text.** A segmented control (mark, name, count) picks the text. Its sessions are joined by a line; the other text's sessions stay on the chart as faint dashed squares, never joined, labelled "not compared" in the legend. Trend cards use the chosen text only.

## Self-critique (design-critique and accessibility-review checklists)

- axe-core 4 (wcag2a, wcag2aa, wcag21aa, best-practice): no violations on all 22 renders (3 pages and 3 variants, light and dark, 390 and 1440).
- The tint never carries meaning alone: every mark has its name or an accessible label beside it; the chart's other-text points differ by shape (dashed square against filled dot), not only colour.
- Picker tiles are radio buttons in a radio group, at least 44 px tall; the selected tile has a 2 px border and a check, not only a fill.
- Words on the main screens: picker 4 names; result 4 words for the state; progress legend 3 words. No paragraph anywhere.
- Open: on the selected Rainbow tile the mark's tint matches the tile fill, so the icon square disappears (the icon stays). Fix at build: a white mark background when selected. The 390 Progress trend cards stack; at build they could sit side by side.

## Questions for the owner (5)

1. **Which extra texts?** Recommendation: three, all with clear terms: *The North Wind and the Sun* (Townsend 1867, public domain everywhere), and two texts written for Vocalotl, *Bakery* and *Storm*, which carry more of the sounds the measures use (every resonance vowel 4+ times, /s/ about twice as often as Rainbow). Rejected for unclear or restrictive terms: Please call Stella (non-commercial, share-alike), Grandfather, Arthur the Rat, Caterpillar.
2. **Which North Wind wording?** Recommendation: Townsend's 1867 wording (public domain everywhere). The phonetics wording ("...were disputing which was the stronger...") is the famous one but its 1912 printing names no author, so it is clear only in the US.
3. **Comparing across texts.** Recommendation: compare only sessions of the same text, as the mockups show. Measured on 105 VCTK speakers reading four texts (`docs/research/passage-shift-results.md`): pitch is comparable across texts, resonance is not (false claims 5.9-9.4% against at most 5%), and a fixed offset per text does not fix it. For a new text, the Map and the perception estimate would compare against voices measured on other texts: show them with the text mark (Rainbow-based evidence) or hide them for that text. My recommendation: show them, with the mark, since the map already compares across texts today.
4. **Where the choice lives.** Recommendation: on the Read step above the text, defaulting to your last text (mockups `passage-pick`). Alternative: a Settings entry; it hides the choice from the moment it matters.
5. **Progress.** Recommendation: one text at a time, with the other text's sessions faint and not joined (mockups `passage-progress`). Alternative: all sessions in one line with a mark per text, which invites comparing what we cannot yet compare.
