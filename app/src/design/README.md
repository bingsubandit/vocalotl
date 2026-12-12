# Design system

Own, small. Tokens in `tokens.css` (CSS custom properties), base styles in `base.css`, accessible primitives in `*.svelte`.

- **Tokens:** colours (`--bg --surface --text --text-muted --accent --warn --ok --border --focus --ref-dot`), type scale
  (`--text-sm` to `--text-3xl`, ratio 1.2), spacing (`--space-1..7`), radius, `--touch: 44px`.
- **Themes:** light and dark by `prefers-color-scheme`, overridable with `data-theme` on `<html>` (toggle in the header,
  `theme.ts`). Contrast of every text and UI pair is tested against WCAG AA in `contrast.test.ts` (4.5:1 text, 3:1 UI parts).
- **Neutral palette:** teal accent and warm greys. No pink/blue or other gender coding anywhere. On the map, label groups differ
  by marker shape (circle, triangle) and the caption, not by colour.
- **Mobile first:** single column, `max-width` 46rem, touch targets at least 44 px, visible focus ring, reduced motion honoured.
- **Colour is never the only carrier of meaning:** problems have an icon and a heading, map groups have shapes, states have text.
- **Primitives (Bits UI headless, our styles):** `Button`, `Dialog`, `Tabs`, `Tooltip`. No pre-styled kit.
- **Copy rule: short.** A result shows its value with the range on one line and at most one short sentence. Explanations (what the scale means, how
  ranges are computed, percentiles, the label caveat) go behind one "How are these measured?" disclosure. One fix per problem; its effect sits in a
  collapsed "Effect on the numbers". Provisional things are called provisional (`src/lib/describe.ts`, `src/lib/quality.ts`).

## Map (dataviz skill procedure)

- Two label groups, two categorical hues in order from the skill's validated palette, slots 2 and 3 (orange `--cat-1`, aqua `--cat-2`; slot 1 blue is not used so no
  pink/blue pairing appears). Identity is colour plus shape (circle, triangle) plus the legend and the table view. You: ink diamond with a surface ring and 95% range bars.
- Validator, all-pairs (scatter), `node validate_palette.js "<hex,hex>" --mode <m> --surface <s> --pairs all`:
  light `#f47230,#00b894` on `#ffffff`: lightness band, chroma, CVD (worst 12.6, deutan) and normal-vision (28.1) PASS; contrast 2.88 and 2.54 is the WARN relief band, covered by shapes, legend and table view.
  dark `#e76624,#00a888` on `#1d1c17` (our surface; same on `#191919`): all PASS (CVD 12.8, normal 27.4, contrast >= 3:1).
- Dots small and semi-transparent, hairline recessive grid, nearest-point hover (hit radius 14 px, 24 px for You), tap and arrow keys work, table view toggle.
