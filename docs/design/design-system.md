# vocalotl design system v3 (design pass, Phase 1)

Status: proposal for the owner's approval. No app code changes yet. Researcher, 2026-12-13.

Files in this folder:

| File | What |
|---|---|
| `tokens.css` | Every token (colour light and dark, type, spacing, radii, elevation, motion, z-index). The app's `app/src/design/tokens.css` is replaced by it in Phase 2. |
| `mockups/*.html` | Static, responsive mockups built only from the tokens (`mockups/assets/ui.css`, chart drawing in `mockups/assets/charts.js`, Lucide icons inlined in `mockups/assets/icons.js`). Add `?theme=dark` to any page for dark mode. The scatter uses the real 2,023 reference voices (`mockups/assets/reference-sample.js`, generated from the deployed `data/reference.json`). |
| `mockups/render.cjs` | Renders every mockup to `png/` with Playwright (1440x900 and 390x844, deviceScaleFactor 2) and can run axe-core over them. |
| `png/` | The rendered mockups. `-full` = whole page; without it = the first viewport. |
| `before/` | The live app at commit `301ed38` (Pages build), same sizes, for comparison. |
| `self-critique.md` | The design-critique and accessibility-review pass on these mockups, and what it changed. |

## 1. Method

Skills followed (anthropics/knowledge-work-plugins `design`, local copies): `design-system` (audit, then document and extend), `design-critique` and `accessibility-review` (run on the mockups, `self-critique.md`), `ux-copy` (section 9), `design-handoff` (section 11). The dataviz skill's references (`choosing-a-form`, `marks-and-anatomy`, `interaction`, `palette`, `color-formula`) drove every chart, and its `validate_palette.js` validated the data colours.

Inputs: the owner's three rounds of critique (quoted in the brief), the live app (`before/`), `app/src/` components and tokens, `docs/design-spec.md` (v2) with its UX survey, and the lead reviews in `docs/design-reviews/`.

### Audit of the current app (design-system audit, short form)

| Area | Finding | Consequence in v3 |
|---|---|---|
| Colour | Beige neutrals plus one violet do all the UI work; colour carries almost no meaning. Violet accent is hue-adjacent to the male cobalt: validator all-pairs ΔE 9.3 normal vision, 2.5 protan (fails the 15 and 8 floors). | New lagoon-cyan accent that passes against both group colours (section 3). |
| Hierarchy | Every block is a same-weight bordered card; numbers, explanations and controls share one text size; the map is a third of the width with the filters above it in prose. | Three levels: hero number, visual, secondary text. Explanations move to `?` popovers and disclosures. |
| Charts | Range strips are thin bars with tiny labels; the map has 6 text lines before the plot; the progress charts have 3 lines of legend prose; the calendar is unlabelled rings. | Density strips with direct labels, a full-width explorer with an inspector, one-line legends with glyphs, a labelled contribution calendar. |
| Navigation | Top text tabs on desktop, bottom tabs on phone, Record only on Home. | One shell (section 6) with Record in the navigation on every screen. |
| States | Hover only on some buttons; no pressed state; cards do not respond; nothing eases. | Every interactive part has hover, pressed, focus-visible, disabled and (where relevant) selected (`png/components-1440-full.png`). |
| Tokens | Spacing in rem steps of 0.25 to 3 with gaps; one shadow scale; motion has 3 durations and no exit curve. | 4 px scale, 4 elevations, named motion roles. |

## 2. Principles

1. **Visual first, words second.** A number, a mark and a colour answer the question; a sentence explains it on demand (`?` popover, tooltip or disclosure). Every chart has a one-line legend made of glyphs.
2. **One clear action per screen.** Record is always one tap away (navigation) and is the only filled primary button on a screen. In-page starts of a session (the Home check-in card, the first-visit hero, Result, empty states) are secondary buttons, so the navigation Record is never doubled by an equal button (round 3).
3. **Honest numbers.** Every measured value shows its 95% range, for pitch and resonance alike (the owner asked why only resonance had one). A verdict on a change ("a real change", "no clear change yet", "within measurement noise") appears only for a measure that has a cross-session smallest detectable change (SDC) in `app/src/lib/change.ts`, and only when the change passes the reliable-change rule. Today only resonance has one (`SDC_SCALE_REL`); `SDC_F0_REL` is null, so pitch changes are shown as a plain difference ("Pitch +25 Hz, 168 → 193 Hz") with no verdict and no verdict styling (neutral icon, not the accent "up" tile) until a pitch SDC is measured.
4. **Colour plus shape, never colour alone.** Female = rose circle, Male = cobalt triangle, You = ink diamond. Status = colour plus icon plus word.
5. **No UI colour reads as a gender.** The accent is lagoon cyan; rose and cobalt appear only on data about the reference groups.
6. **No drawn illustrations (owner's standing rule, Dec 13).** No AI-drawn or generated illustrations, mascots or decorative art anywhere: in the app, the mockups or the docs. Visuals come from data, typography, Lucide icons and the colour system only, unless the owner supplies art. The logo is the wordmark "vocalotl" in Outfit 600, text colour, no mark. Empty, onboarding and loading states use an icon badge (a Lucide icon in an `--accent-soft` circle; `IconBadge.svelte`, `iconBadge()` in the mockups) or a ghosted chart or skeleton, plus one line of text.
7. **Calm.** No streaks, no guilt mechanics (Duolingo and Headspace lesson from the survey); the calendar records, it does not nag.

## 3. Colour

All pairs are WCAG 2.1 AA: 4.5:1 for text, 3:1 for large text, UI parts and chart marks. Ratios computed with the WCAG formula; the data colours with `validate_palette.js`.

### Light (default)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--bg` | `#f6f7f8` | page | |
| `--surface` | `#ffffff` | cards, chart surface | |
| `--surface-2` | `#eef0f2` | wells, segmented track, hover wash | |
| `--border` | `#dde1e5` | decorative hairlines only | |
| `--border-strong` | `#7d848c` | input and chip outlines | 3.8 on surface, 3.5 on bg |
| `--text` | `#15181c` | body | 17.8 on surface |
| `--text-muted` | `#545b64` | secondary text | 6.9 on surface, 6.0 on surface-2 and accent-soft |
| `--accent` | `#0e7490` | primary buttons, links, selection | 5.4 on surface; white on it 5.4 |
| `--accent-soft` | `#e3f3f5` | selected wash, target band | accent text on it 4.7 |
| `--accent-data` | `#0891b2` | "your sessions" line and marks | 3.7 on surface |
| `--female` / `--female-text` | `#d6336c` / `#b5235a` | group marks / group-coloured text | 4.6 / 6.3 |
| `--male` / `--male-text` | `#2563eb` / `#1d4ed8` | | 5.2 / 6.7 |
| `--you` | `#15181c` | the You diamond (white ring, cyan halo) | 17.8 |
| `--ok` | `#136f35` | check passed | 6.3 on surface, 5.5 on `--ok-soft #e6f4ea` |
| `--warn` | `#a84d07` | a note to act on | 5.6, 5.0 on `--warn-soft #fdf0e1` |
| `--danger` | `#b91c1c` | destructive, problem | 6.5, 5.6 on `--danger-soft #fdeaea`; white on it 6.5 |
| `--record` | `#dc2626` | live recording only | white on it 4.8 |

### Dark

| Token | Hex | Contrast |
|---|---|---|
| `--bg` / `--surface` / `--surface-2` | `#0f1113` / `#16181b` / `#1f2226` | |
| `--border-strong` | `#79818b` | 4.5 on surface |
| `--text` / `--text-muted` | `#eceef0` / `#a7aeb7` | 15.3 / 8.0 |
| `--accent` (fill and data) | `#27afbc` | 6.7; ink `#071b1e` on it 6.7 |
| `--accent-link` | `#5cc8d3` | 9.0 |
| `--female` / `--female-text` | `#e8508a` / `#f07aa6` | 5.0 / 6.8 |
| `--male` / `--male-text` | `#4c8df6` / `#7fb0fa` | 5.5 / 8.0 |
| `--you` | `#ffffff` (ring `#0f1113`) | |
| `--ok` / `--warn` / `--danger` | `#4ade80` / `#fbbf24` / `#f87171` | 10.2 / 10.7 / 6.4; on their soft fills 8.9 / 9.3 / 6.1 |
| `--on-danger` | `#1a0606` | on danger 7.4 (white failed at 2.8, found by axe) |
| `--record` | `#dc2626` | white on it 4.8; 3.7 against the surface |

### Data colours: validator results

`node validate_palette.js "<hexes>" --pairs all` (all pairs, because the map is a scatter):

| Set | Mode, surface | Worst CVD ΔE | Worst normal ΔE | Result |
|---|---|---|---|---|
| female, male | light, `#ffffff` | 20.4 (protan) | 32.7 | PASS all checks |
| female, male, violet `#6d4aff` (v2 accent) | light | **2.5** (protan) | **9.3** | FAIL: violet and cobalt are the same colour to many viewers |
| female, male, cyan `#0891b2` (v3 accent-data) | light | 11.8 (deutan) | 16.3 | PASS all checks |
| female, male, cyan `#27afbc` | dark, `#16181b` | 7.7 (deutan, WARN band) | 16.0 | PASS; legal only with secondary encoding, which the diamond shape and the "You" label provide |

Other accents tried and rejected: teal `#0f766e` (chroma too low, CVD 5.5 to rose), orange `#c2410c` (normal-vision 11.5 to rose, also reads as warning), amber `#d97706` (passes, but collides with the warning status), lime `#65a30d` (passes, collides with "ok" green). In dark mode no cyan clears the 8 CVD target against `#e8508a` and `#4c8df6` while staying in the lightness band (a 72-candidate search); `#27afbc` is the best and the shape rule makes it legal.

Rules: the accent never sits on a reference-voice mark; "you" is ink, not accent (the halo is the only accent near the dots). Status colours always carry an icon and a word.

## 4. Type, spacing, radii, elevation

- **Type.** Body: system UI stack. Display: Outfit Variable (already self-hosted, SIL OFL 1.1) for headings and hero numbers only. Scale (px): 12, 14, 16, 18, 22, 28, 36, 48. Line height 1.5 body, 1.3 snug, 1.15 display. Numbers in tables, axes and session rows use tabular figures. Section labels inside cards are 14 px uppercase with 0.06 em tracking.
- **Spacing.** 4 px base: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Card padding 20 (16 on phone), gaps between cards 20, page padding 40 desktop / 16 phone.
- **Radii.** 4 (badges, tooltips), 8 (inputs, chart tooltips), 12 (buttons, rows), 16 (cards), 24 (sheets, hero card), full (chips, pills, round buttons).
- **Elevation.** 0 flat; 1 cards (two soft shadows); 2 hover lift, popovers, map controls, chart tooltips; 3 sheets, dialogs, menus, toasts, the tab-bar Record button. Dark mode uses stronger, darker shadows plus the surface step.
- **Sizes.** Touch target 44 px minimum; chips and segmented buttons grow from 36 to 44 px under `pointer: coarse`. Icons 16 / 20 / 24 px, stroke 2.

## 5. Motion

| Role | Duration | Easing | Notes |
|---|---|---|---|
| Hover colour, press feedback | 100 ms | standard `cubic-bezier(.2,0,0,1)` | press = scale .98 |
| Hover lift (cards, Record), chip toggle, tooltip in | 150 ms | standard | tooltip after 400 ms delay, out 100 ms |
| Expand / collapse (disclosures, checks), tab indicator, dot grow on hover (1.6x + ring) | 220 ms in / 180 ms out | standard / exit `cubic-bezier(.3,0,1,1)` | chevron rotates 180 degrees |
| Inspector (side panel), bottom sheet, dialog | 300 ms in / 220 ms out | standard / exit | panel: 24 px slide plus fade; sheet: from below; dialog: scale .97 to 1 plus fade |
| Chart domain change from a button (zoom +/-, reset, Find me, filter, time range) | 450 ms | standard | wheel, drag and pinch are direct manipulation: no easing, follow the input |
| Filtered dots in/out | 220 ms | standard | fade only |
| New result: number tween, your point dropping onto the map | 600 ms / 450 ms | standard | |
| Play ring fill, recording ring, waveform playhead | per animation frame | linear | driven by `currentTime`: easing would misreport the position |
| Level meter | per frame | none | peak holds 1 s, then falls about 20 dB/s |
| Toast | 300 ms in / 220 ms out | standard / exit | stays 5 s; paused while hovered or focused |

`prefers-reduced-motion: reduce`: no transforms, slides or scale; every transition becomes a fade of at most 120 ms; chart domain changes are instant; the icon badge's breathing pulse stops. The play ring and level meter keep updating, because they carry information, without any smoothing.

## 6. App shell

Use: mostly on a phone while practising, also on a laptop for the map and progress.

| Option | For | Against | Decision |
|---|---|---|---|
| Desktop-style top menu bar plus toolbar (File / View menus, a toolbar of tools) | Dense; familiar from desktop tools | A web app with five destinations has nothing to put in menus; menus hide the four places behind two clicks; does not exist on phones, so two navigation models; Record would become a toolbar icon among many | Rejected |
| Top text tabs (current) | Simple | Record is not in it; on desktop the 1440 px bar is mostly empty while content is narrow | Rejected |
| Bottom tab bar on phone, left sidebar on desktop, same items (chosen) | One model at every width (Material "navigation bar / rail / drawer" pattern, Strava and Apple Health); Record is a raised centre button on phone and a filled pill at the top of the sidebar | Costs 240 px on desktop (collapses to an 88 px rail below 1024 px) | **Chosen** |

Layout parts:

- **Main area**: max 1080 px content, cards in a 2-column grid that becomes 1 column below 900 px.
- **Inspector** (right, 360 px) only where something is selected: the Map (selected voice: play, numbers, compare with me, voices near it). On Progress, a row opens the session's result page instead (no inspector: the session result is a full page). Below 1024 px the inspector overlays from the right; below 640 px it is a bottom sheet (peek height: name, play, two numbers; swipe up for the comparison).
- **Status bar**: rejected as a permanent bar (it would say "idle" 99% of the time and costs 24 to 32 px on a phone). Recording state is shown where the user looks: the Record button becomes a red Stop with the timer (sidebar and tab bar), a "REC 0:41" badge in the phone top bar, and the dock in the reading screen.
- **Focus mode** for Sound check and Reading: navigation is hidden, a stepper (Sound check, Read, Result) and a close button take its place, the mic picker sits top right. Leaving mid-recording asks first. This prevents a stray tap from ending a take.
- **Breakpoints**: compact < 640 px (top bar with brand and settings, bottom tab bar Home, Progress, Record, Map, Practice); medium 640 to 1023 px (88 px icon rail with small labels, round Record at the top); expanded >= 1024 px (240 px sidebar with labels, Record pill, Settings at the bottom).
- **Practice** has its tab now, marked "Soon" and leading to a placeholder page, so the navigation does not change when it ships.

## 7. Components (states in `png/components-1440-full.png`)

| Component | Variants | States | Accessibility |
|---|---|---|---|
| Button | primary (one per screen), secondary, ghost, danger; sizes md 44, lg 56 | hover (darker fill plus elevation 2), active (pressed fill, scale .98), focus-visible (2 px accent ring, 2 px offset), disabled (45% opacity, no shadow) | native `button`; verb labels |
| Icon button | plain, boxed (map controls) | hover wash, focus ring, tooltip with the name and shortcut | `aria-label` = the tooltip text |
| Record (navigation) | idle (accent, mic), live (record red, square, timer) | hover lift | `aria-label` "Record" / "Stop recording, 0:41" |
| Chip (filter) | group chips tinted with the group colour plus its glyph; neutral chips with a check when on | on, off, hover, focus | `aria-pressed`; count in the name |
| Segmented control | 2 to 3 options | selected = raised surface | `role=group`, `aria-pressed` |
| Switch, range slider | | on / off; two thumbs for a target range | `role=switch` plus visible label; slider thumbs with `aria-valuetext` "185 Hz" |
| Metric tile | pitch (Hz, note chip), resonance (scale) | | value, unit, 95% range, verdict chip with glyphs, distribution strip |
| Distribution strip | full (direct labels), compact (no labels, Home) | | female density above the axis, male below, IQR bars, your 95% range as a halo bar, your diamond, a p90 tick for pitch; `role=img` with a sentence label |
| Play ring | 44 px and 64 px | idle (play), playing (pause, accent ring fills clockwise, remaining seconds under the 64 px ring) | one clip at a time; label "Play voice" / "Pause" |
| Stop ring (recording) | 72 px | ink ring fills with elapsed time over about 60 s | label includes the time |
| Waveform scrubber | own recording only | played part in accent, handle at the position | `role=slider`, arrow keys 5 s, Home/End |
| Level meter | | too quiet (grey fill), good (green), too loud (orange); peak tick; zone backgrounds | value as text next to it ("Good") |
| Quality-check tile | ok, note, problem | icon, name, measured value, status icon; a note expands a fix with the plain-language advice from `lib/quality.ts` | list semantics |
| Badge | ok, warn, danger, accent, neutral | | text plus icon |
| Collapsible | card disclosure | closed, open (chevron 180 degrees) | `details/summary` |
| List row | session, voice | hover wash, chevron, tooltip "Open session"; the whole session row is one link (stretched link; the `...` button sits above it); actions in a `...` menu with confirmations | link name "Open session, Wed 2 Dec"; `...` named "Actions for Wed 2 Dec" |
| Session entry points | Progress row, Progress chart point (both charts), filled calendar day, map trail diamond, Home Latest card | hover: ring or wash plus pointer cursor and an "Open session" tooltip (chart and map tooltips end with an "Open session" line); focus: the same ring with the focus colour; click or Enter opens the session details page | every entry is keyboard reachable (charts: arrow keys move between points, Enter opens) |
| Session details | latest (the Result layout) or any earlier session | header: date, "Session 6 of 7 · time · source", previous/next arrows, checks chip, "Compare with latest" chip, Back to Progress, `...` menu (Download recording, Delete recording only, Delete session); compare panel; player or, without stored audio, a one-line "No recording kept" note; tiles, map, voices near, checks | arrows named "Previous session, Sun 22 Nov"; compare chip `aria-expanded`; disabled menu items `aria-disabled` |
| Menu, dialog, toast | | | menu `role=menu`; dialog names the action ("Delete session" / "Keep session"); toast `role=status` with Undo where possible |
| Bottom sheet, inspector | | peek, open | landmark with a label; Escape closes |
| Icon badge (empty, onboarding, loading) | no trend yet (`chart-spline`), analysing (`audio-lines`, slow breathing pulse), no matches (`list-filter`), first-visit hero (`mic`), sound check (`ear`, pulse) | | 88 to 120 px circle in `--accent-soft`, icon at 44% of the circle in `--accent`, `aria-hidden` (the heading next to it carries the meaning); one heading line plus at most one line of text and one action |

Logo: the wordmark only. No mascot or illustration (principle 6).

## 8. Charts (dataviz skill)

- **Form choices** (`choosing-a-form`): distribution of a group on one measure plus one value = mirrored density strip (not two bars); two measures with 2,023 points = scatter with group regions; change over time with uncertainty = dot plus 95% range bar plus line, two aligned panels sharing the date axis (not a dual axis); when you practised = contribution calendar.
- **Encodings**: female circle and male triangle in their group colour; you = ink diamond with white ring and cyan halo; earlier sessions = hollow diamonds on a dashed trail; your 95% range = dashed outline (map) or halo bar (strip) or vertical capsule (time series). Asymmetric ranges are drawn asymmetric (the resonance range 0.95 to 1.28 is honest even though it looks odd).
- **Direct labels instead of legends** where possible ("Female", "Male", "Start", "Target"); otherwise a one-line glyph legend under the chart.
- **Map explorer** (`interaction`): wheel, drag and pinch zoom (1x to 12x) with buttons (+, -, reset, Find me) and keys (+, -, 0, arrows); a toolbar row above the plot (never over the data) holds the zoom badge, the count in view, the overview with the viewport rectangle (desktop) and the +, -, reset and Find me buttons; group regions (50% and 90%) below 2x zoom, dots above; hover = grow 1.6x plus ring plus tooltip (group, dataset, pitch, scale, "Click to select"); select = ring plus inspector; nearest-point picking within 24 px touch / 14 px mouse, with a chooser when 2 or more voices are within 6 px; filter chips with live counts; a Table view in sync. On phone the map embedded in a page is static (one finger scrolls the page); the Map tab is the full-screen explorer where one finger pans.
- **Time series**: a shared hover guide across both panels and one tooltip with both values; the target is an accent-tinted band (not green, which is a status colour); the start line is dashed with its label outside the plot; a right margin shows the female and male typical ranges (IQR thick, 5 to 95% thin, or a chevron when off-scale); a range that leaves the plot is clipped with an arrow; resonance points where pitch was 2+ semitones above the start are hollow (with the legend sentence).
- **Gridlines** hairline; axis labels 12 px muted; no chart junk; every chart is one tab stop with arrow-key navigation and a text alternative (the session list, the Table view).

## 9. Copy rules (ux-copy)

- Labels: "Female", "Male" (never "labelled"); the note that these are dataset labels, not self-identification, lives in the map's info popover.
- Buttons start with a verb: Record, New recording, Use a file, Export, Import, Update, Delete session / Keep session, Back to Progress.
- Action labels never imply replacing or overwriting saved data unless they do. Starting another session is "New recording" (mic icon, tooltip "Start a new session; this one stays saved"), never "Record again", "Measure again" or "Redo". Body copy follows the same rule ("Make a new recording on another day..."). Destructive actions name exactly what goes ("Delete recording only", "Delete session").
- Verdicts are positions, not grades: "Female range", "Between groups", "Male range".
- Change sentences follow principle 3: a measure with an SDC gets a verdict ("Resonance: no clear change yet", "still within measurement noise"); a measure without one gets the difference only ("Pitch: +25 Hz since you started", "difference only").
- Quality notes: what happened plus the fix, one sentence each ("Some reading was creaky; it was left out of your pitch." / "Take a breath before each sentence...").
- Numbers: Hz with no decimals, scale with two decimals, semitones with one, ranges with an en dash ("183–204 Hz").

## 10. Where every feature lives

| Feature | Place (mockup) |
|---|---|
| Record with microphone | Record in the navigation (every screen) and the Home hero; `home-first`, `home-returning` |
| Sound check: silence plus held vowel, live level | Focus mode, three-phase timeline, level meter, live checks; `soundcheck` |
| Reading the Rainbow Passage, analysing | Focus mode, passage with the current sentence highlighted, dock with stop ring, timer, level; analysing = icon badge with a pulsing `audio-lines` icon (`components`) |
| Upload a file | "Use a file" next to every Record CTA on Home |
| Result: pitch median, note, p90, 95% range | Pitch tile; `result` |
| Resonance with 95% range | Resonance tile |
| Where you sit among female/male | Strips plus the "Where you sit" mini map with trail |
| Recording checks with fixes (level, clipping, noise/SNR, gating, auto-gain, band limit, Voice Isolation, creaky) | Header chip "7 of 8 checks fine" plus the checks disclosure |
| Prediction placeholder | Dashed "How listeners may hear you, coming later" card on Result; Home "Coming later" row |
| How are these measured? | Disclosure on Result; `?` popovers on each tile; Settings > Measurement |
| Own waveform with playback | Player card on Result |
| Map: 2,023 voices, female/male colour, filters (group, dataset, has clip), zoom/pan/pinch, select, play, compare with me, voices near you, your ellipse and trail, table view | `map` (inspector / sheet); "Voices near you" also on Result |
| Session details for any session (not only the latest): same template as Result with that session's date, previous/next, Compare with latest, Back to Progress, delete menu | `session` (`png/session-past-*`, `session-past-noaudio-*`, `session-past-menu-1440`); opened from Progress rows, Progress chart points, calendar days, map trail diamonds and the Home Latest card (`progress-hover-1440`, `map-trail-hover-1440`, entry-point states in `components`) |
| Progress: pitch and resonance over sessions with 95% ranges, baseline, target, change sentences (verdict only where an SDC exists), high-pitch flag, calendar, session list (open, delete session, delete recording) | `progress` (Targets button opens the range-slider editor) |
| Settings: theme, export/import (with recordings), delete all recordings, about/attribution, early-version notice | `settings` |
| Recompute notice | Banner on Home when sessions have an older method version; status in Settings |
| Onboarding / empty states | `home-first`; empty states in `components` |
| Later: Practice (live meters with target zones), shifted-voice demos, perception prediction | Practice tab ("Soon"), "Coming later" cards on Home and Result |

## 11. Handoff notes for Phase 2

- Replace `app/src/design/tokens.css` with `tokens.css` (keep the `@media (prefers-color-scheme: dark)` copy of the dark block, as the current file does) and update `contrast.test.ts` with the pairs in section 3.
- Shell: `Nav.svelte` becomes a sidebar / rail / tab bar with the Record button; Sound check and Reading get a focus-mode layout.
- `RangeStrip.svelte` becomes the density strip (`mockups/assets/charts.js` `strip()` shows the geometry); `ClipButton.svelte` already fills a ring: restyle to the ring spec; `CalendarStrip.svelte` to the contribution grid with month and weekday labels; `MapPanel.svelte` to the inspector / bottom sheet.
- Map: add the toolbar row (overview, zoom badge, controls) above the plot; move the filters into chips above a full-width plot (one scrolling row with an edge fade on phone). The phone sheet is one compact row (play ring, numbers, difference from you, Compare) and sits above the tab bar, which stays on top.
- Result: confirm saving with a "Saved to Progress" badge in the page header, not a toast (a toast covered "Voices near you").
- Done in round 2 (commit 06825bb): `Axolotl.svelte` deleted, every use replaced by `IconBadge.svelte`.
- Decisions that overturn `docs/design-spec.md` v2: violet accent replaced by lagoon cyan (validator evidence above); desktop top bar replaced by a sidebar; the mascot is removed (no illustrations, principle 6); Sound check and Reading hide navigation; Practice tab reserved now.
- Session details (round 3): a route per session (for example `#/session/<id>`) rendering the Result layout; the latest session's page is the same page. Header, compare panel and menu as in section 7. The compare panel uses `change.ts`: the resonance verdict when reliable or "within measurement noise", pitch as a difference only while `SDC_F0_REL` is null.
- Rename in the app (round 3 copy rule): "Record again" / "Measure again" become "New recording" (occurrences listed in the round 3 report and `self-critique.md`).
- Not specified here: the Table view and the target editor sheet.
