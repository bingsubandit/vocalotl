# Design system

Style guide (source of truth for the redesign: colour, type, motion, icons, components, shell, charts, rules): [`docs/design/design-system.md`](../../../docs/design/design-system.md), tokens in [`docs/design/tokens.css`](../../../docs/design/tokens.css), mockups in `docs/design/png/`. This folder is the app's current implementation.

Own, small. Tokens in `tokens.css` (CSS custom properties), base styles in `base.css`, accessible primitives in `*.svelte`.

- **Tokens:** colours (`--bg --surface --surface-2 --text --text-muted --accent --accent-soft --warn --ok --border --focus --ref-dot`,
  group colours `--female --male`), type scale (`--text-sm` to `--text-3xl`, ratio 1.2), spacing (`--space-1..7`), radius, `--touch: 44px`,
  elevation (`--elev-1`, `--elev-2`), motion (`--ease: cubic-bezier(.2,.8,.2,1)`, `--dur-1/2/3` = 120/200/320 ms).
- **Themes:** light and dark by `prefers-color-scheme`, overridable with `data-theme` on `<html>` (theme choice in the settings menu,
  `theme.ts`). Contrast of every text and UI pair is tested against WCAG AA in `contrast.test.ts` (4.5:1 text, 3:1 UI parts).
- **Colour (owner decision, Dec 12 2026, reverses the earlier "no pink/blue, no gender coding" rule):** the brand accent is violet
  (`#6d4aff` light, `#a996ff` dark), so no UI colour reads as a gender. Female is rose (`#d6336c` light, `#e8508a` dark) and Male is cobalt
  (`#2563eb` light, `#4c8df6` dark); they are used for the two groups only. Shapes stay as backup (circle female, triangle male) and
  the legend and table view name the groups: colour is never the only carrier. Labels are just "Female" and "Male"; the note that
  these are the datasets' self-reported labels lives in the info disclosures ("About the labels", About, "How are these measured?").
- **Type:** system stack for body text; headings use Outfit Variable (OFL 1.1, latin subset, self-hosted in `src/assets/fonts/`, credited in
  `ATTRIBUTION.md`); numbers use tabular figures (`.num`, tables, meters).
- **Icons:** Lucide (`@lucide/svelte`, imported per icon). Every button is an icon plus a label (`Button` takes an `icon` prop).
- **Motion and states:** every control has hover, press and focus-visible states; cards lift 2 px on hover; transitions use the motion
  tokens. Under `prefers-reduced-motion` `--dur-2` and `--dur-3` become 120 ms, animations are off and hover/press transforms are off, so
  nothing moves and every transition is a fade of at most 120 ms (e2e: `nav.spec.ts`).
- **Navigation:** hash routes (`#/`, `#/progress`, `#/map`, `lib/router.svelte.ts`); the same `Nav` is the top-bar nav on desktop and a
  bottom bar below 720 px; the gear (top bar) and the Settings link (sidebar, rail) open the Settings page (`#/settings`). A route change moves focus to the page.
- **Mobile first:** single column, `max-width` 46rem, touch targets at least 44 px, visible focus ring, reduced motion honoured.
- **Colour is never the only carrier of meaning:** problems have an icon and a heading, map groups have shapes, states have text.
- **Buttons:** `primary` (filled accent), `secondary` (tonal: soft accent fill, no outline or shadow, so it weighs less than the content), `ghost`
  (text only) and `danger`. Every button has hover, press, focus-visible and disabled states.
- **Icon badge** (`IconBadge.svelte`): a Lucide icon in an accent-tinted circle, the visual for onboarding, loading (`pulse`) and empty states. No drawn or generated illustrations anywhere (owner rule). Decorative (`aria-hidden`); the text next to it carries the meaning.
- **Play button** (`components/ClipButton.svelte`, the one play control): a 44 px circle whose SVG ring fills with `currentTime / duration`
  (stroke-dashoffset, set every animation frame while it plays), a play/pause icon that turns between the two, and the seconds left.
  `data-progress` carries the drawn fraction (tested within 5% of the audio position). One clip plays at a time.
- **Level meter** (`LevelMeter.svelte`): `role="meter"`, a bar that eases up and down with a peak tick.
- **Range strip** (`components/RangeStrip.svelte`): the middle 80% and middle half of Female and Male reference speakers on two rows, your
  diamond and 95% whisker on a third; text summary in `aria-label`. Dataviz anatomy: bars 10 px with rounded ends, hairline grid, 2 px
  surface ring on the marker. SVG text is 11 px (not a type token: it is drawn in a fixed-width viewBox that scales with the card).
- **Primitives (Bits UI headless, our styles):** `Button`, `Dialog`, `Tabs`, `Tooltip`. No pre-styled kit.
- **Copy rule: short.** A result shows its value with the range on one line and at most one short sentence. Explanations (what the scale means, how
  ranges are computed, percentiles, the label caveat) go behind one "How are these measured?" disclosure. One fix per problem; its effect sits in a
  collapsed "Effect on the numbers". Provisional things are called provisional (`src/lib/describe.ts`, `src/lib/quality.ts`).

## Progress and own recording (step 4)

- **Charts** (`TimeChart.svelte`, two stacked, `lib/progress.ts` for the maths): pitch on a log axis (Hz) and resonance, sharing the date axis
  (same domain and margins, dates under the lower chart). A session is a 5 px dot with a bar for its 95% range; baseline (first session) is a
  dashed line, the target a green band labelled "Target" (`--ok`, set in a dialog with plain-number fields, stored in localStorage), a method
  change a dotted vertical break. A resonance point whose median F0 is more than 2 semitones above the baseline's is a hollow ring (shape, not
  colour) and the page says why. Hover, tap, focus and the arrow keys select a session; the tooltip shows in the chart in use, the guide line
  in both. One tab stop per chart. Draw-in animation 320 ms; none under reduced motion (base.css).
- **Trend sentence**: only through `reliableChange` (`lib/change.ts`), first session against latest, same method version.
- **Calendar strip**: last 12 weeks, filled dot = a day with a session, ring = none; caption in words.
- **Waveform** (`Waveform.svelte`): peaks of the stored recording (120 bins, scaled to the loudest), a `role="slider"` (drag, tap, arrows, Home/End),
  the same ring play button (`ClipButton` takes any `PlaySource`; `LocalPlayer` is the one for recordings, one clip at a time with the reference player).
- Chart colours: the accent for data, `--ok` for the target; no group colours (nothing here is a group). Axe clean at 390 and 1280, light and dark.

## Map (dataviz skill procedure)

- Two label groups: Female rose and Male cobalt (see Colour above), plus shape (circle, triangle), the legend and the table view. You: ink diamond with a surface ring and 95% range bars.
- Validator, all-pairs (scatter), `node validate_palette.js "<hex,hex>" --mode <m> --surface <s> --pairs all`:
  light `#d6336c,#2563eb` on `#ffffff`: all PASS (CVD worst 20.4 protan, normal-vision 32.7, contrast >= 3:1).
  dark `#e8508a,#4c8df6` on `#1d1c17` (our surface): all PASS (CVD worst 17.0 protan, normal-vision 28.1, contrast >= 3:1).
  The dark steps are lighter than the light ones; the first tried dark pair `#f06595,#6a9bff` failed the lightness band.
- Dots small and semi-transparent, hairline recessive grid, nearest-point hover (hit radius 14 px, 24 px for You), tap and arrow keys work, table view toggle.

## Map v2 (step 2)

- `VoiceMap` (page body, `variant="full"|"preview"`), `MapPlot` (zoom, pick, draw), `MapFilters` (chips = legend), `MapPanel` (side panel, in-page card or bottom sheet). Pure logic: `lib/mapgeom.ts` (Delaunay picker, overlap chooser, You 95% ellipse, density regions, compare), `lib/mapfilter.ts`, `lib/mapmotion.ts`.
- `preview` embed: `<VoiceMap {reference} {user} {past} variant="preview" />` is static (no zoom, controls, filters or picking) and a link to `#/map`.
- Keys on the plot: + - zoom, 0 reset, arrows pan, Shift+left/right step through voices in pitch order, Home jumps to you, Enter plays, Escape clears. (Arrows pan as the spec says, so the old plain-arrow voice walk moved to Shift+arrows.)
- Map controls +, -, reset are icon-only (aria-label and title), a deliberate exception to "icon plus label" for map chrome; Find me shows its label from 720 px.
- Button variants `tonal` and `ghost` are the quiet secondary styles.
- You: joint 95% ellipse = the two 95% ranges scaled by sqrt(chi2_2(0.95))/1.96, errors taken as independent (separate bootstraps).
- Dots: circles are zero-length round-capped segments (short path text), built in zoomed units and moved by a group translate while panning.
