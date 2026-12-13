# Self-critique of the v3 mockups (design-critique and accessibility-review)

Researcher, 2026-12-13. Screens: every PNG in `png/` (1440 and 390 px, light; Result, Map and Progress also dark). Stage: high-fidelity proposal for approval.

## Pass 1: design critique of the first renders

### First impression
- Home (first visit): the eye goes to the title, then Record, then the map preview. Right order. The first render had the preview card covering the mascot's face; fixed by placing the mascot at the card's corner.
- Result: the two big numbers lead, then the strips. Right. The first render's strips were flat and their labels collided with the axis ticks and with the You line.

### Usability
| Finding | Severity | Change made |
|---|---|---|
| Chart text shrank to about 7 px on the phone because charts scaled a fixed viewBox | 🔴 | Charts now draw at their container width; fewer ticks below 420 px |
| Map: the hover tooltip covered You, and your 95% outline was drawn over the dots, hiding them | 🔴 | Outline drawn under the dots, diamond on top; tooltip placed away from you |
| Map on phone: the selected-voice sheet covered two thirds of the map | 🟡 | Sheet opens at a peek height (name, play, two numbers); "Swipe up to compare" |
| Level meter: green zone borders read as extra bars; the fill was accent whatever the level | 🟡 | Zone backgrounds (quiet / good / loud) and a fill colour that carries the state (grey, green, orange) plus the word |
| Recording ring: red progress arc on a red Stop button was invisible | 🟡 | Ink arc on a neutral track |
| Calendar scaled to the card and became huge on Home | 🟡 | Fixed cell size (14 px) with month and weekday labels |
| Progress: the male range for pitch is off-scale and showed as a stray dot | 🟢 | Off-scale ranges show a chevron in the group colour |
| Progress on phone: the two trend cards filled the first screen | 🟢 | Secondary sentence hidden below 640 px (kept in the tooltip) |
| Map tooltip "Zoom in +" shown on phone where there is no hover | 🟢 | Hidden on touch layouts |
| Mascot's waving arm started on its head | 🟢 | Arm redrawn from the body |

### Visual hierarchy
- Result reads number → strip → map → neighbours → checks. The checks summary is also in the header chip, so a problem is visible without scrolling.
- Progress reads trend sentence → charts → calendar and sessions. The destructive actions are in a menu, not on the rows (the lead's step-4 finding).

### Consistency
| Element | Issue | Change |
|---|---|---|
| Chart text in dark mode | Strip and calendar labels were black on dark | All chart text uses `--text-muted` |
| Card headings | Mixed h2 and h3 sizes | One card-heading style (16 px semibold, Outfit) |

### What works
- One colour language: rose circle, cobalt triangle, ink diamond, cyan for "you over time".
- The 95% range is shown the same way for pitch and resonance everywhere.
- Record is in the same place on every screen and turns into Stop while recording.

## Pass 2: accessibility review (WCAG 2.1 AA)

Automated: axe-core 4.14.1 over 9 pages x 2 themes x 2 widths (36 scans; `mockups/render.cjs --axe`). Manual: contrast of every token pair (formula in `design-system.md`), touch sizes, keyboard order by reading the markup.

### Findings and fixes
| # | Issue | WCAG | Severity | Fix |
|---|---|---|---|---|
| 1 | Dark danger button: white on `#f87171`, 2.8:1 | 1.4.3 | 🔴 | `--on-danger` ink `#1a0606` in dark (7.4:1) |
| 2 | Reading: already-read text at 70% opacity, 3.2:1 | 1.4.3 | 🔴 | Full `--text-muted` (6.0:1); the highlight carries "current" |
| 3 | Light badges: warn 4.48:1 and ok 4.42:1 on their tints | 1.4.3 | 🟡 | `--warn #a84d07` (5.0), `--ok #136f35` (5.5) |
| 4 | Dark Record / Stop: white on `#ef4444`, 3.8:1 | 1.4.3 | 🟡 | `--record #dc2626` in both themes (4.8) |
| 5 | Strips on Home had `role=img` with an empty name | 1.1.1 | 🟡 | Sentence labels ("Pitch 193 Hz, inside the female range") |
| 6 | Record in the 88 px rail lost its name when the label is hidden | 4.1.2 | 🟡 | `aria-label` on the button |
| 7 | Export switch without a name | 4.1.2 | 🟡 | `aria-labelledby` the visible label |
| 8 | No h1 on Sound check, Reading, Home (returning); h1 then h3 on cards | 1.3.1 | 🟢 | h1 added (hidden on Reading); card headings are h2 |
| 9 | Reading dock and map sheet outside landmarks | 1.3.1 | 🟢 | Labelled `section` landmarks |
| 10 | Chips 36 px and phone map controls 40 px tall | 2.5.5 | 🟢 | 44 px under `pointer: coarse`; map controls 44 px |

Result after the fixes: 0 axe violations in all 36 scans.

### Keyboard (to build in Phase 2)
| Element | Tab | Enter / Space | Escape | Arrows |
|---|---|---|---|---|
| Navigation | first after skip link | go | | |
| Filter chips | each | toggle | | |
| Map plot | one stop | select focused voice | clear selection | move between nearest voices; +, -, 0 zoom |
| Inspector / sheet | after the plot | play, compare | close, focus back to the voice | |
| Waveform | one stop | play / pause | | ±5 s |
| Time series | one stop per chart | open session | | previous / next session |

### Not checked
- Screen readers (VoiceOver, NVDA) were not run; zoom to 200% and 320 px reflow were not rendered; Windows high-contrast mode (`forced-colors`) was not designed; the mockups' JavaScript-drawn charts have no keyboard behaviour, so focus order inside charts is specified, not tested.
- The mockups were not shown to users (no user research in this phase).

## Remaining issues for Phase 2
1. The toast on phone overlaps content above the tab bar; give it a lane or show it in the top bar.
2. Session result page (from Progress), Table view and target editor are described, not drawn.
3. Dark-mode cyan vs rose sits in the CVD warning band (7.7); the diamond shape and the "You" label are required, never colour alone.
