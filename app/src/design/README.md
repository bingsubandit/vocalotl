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
- **Copy rule:** every number shows what it means and how sure we are, in plain language (`src/lib/describe.ts`). Say "no white,
  see-through" style plain words, not jargon; call provisional things provisional.
