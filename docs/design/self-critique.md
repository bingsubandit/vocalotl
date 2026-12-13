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
1. The toast on phone overlaps content above the tab bar; give it a lane or show it in the top bar (Result now uses a header badge instead).
2. Session result page (from Progress), Table view and target editor are described, not drawn.
3. Dark-mode cyan vs rose sits in the CVD warning band (7.7); the diamond shape and the "You" label are required, never colour alone.

## Round 2 (Dec 13): owner feedback

Owner: "Much better. Are you committing our style guide into the repo? There's still some odd positioning bugs in some places in your mockups, but overall they look good. Get rid of the axelotl you drew, I don't do AI art."

- Style guide: yes, it is in the repo (`docs/design/design-system.md`, `tokens.css`, `mockups/`); pointers added to `README.md` and `app/src/design/README.md`.
- Illustrations: the drawn axolotl is gone from the mockups (logo, first-visit hero, sound check, empty and loading states) and from the live app (`Axolotl.svelte` deleted; `IconBadge.svelte` instead, commit 06825bb; e2e selector fix 3125741). New standing rule: principle 6 in `design-system.md`. The logo is the wordmark only.

### Positioning fixes (24)

Every page was re-rendered at 1440 and 390, light and dark (38 PNGs) and checked by eye plus a DOM lint for page overflow, text-box overlaps and clipping.

1. result-1440/390: the "Saved" toast covered "Voices near you"; replaced by a "Saved to Progress" badge in the page header.
2. map-1440: the "Zoom in +" tooltip sat next to the hover tooltip; removed (the button has an aria-label).
3. map: the overview inset and the zoom controls covered dots and the trail; moved to a toolbar row above the plot.
4. map: the hover tooltip floated detached from its point; now placed beside the point inside the plot.
5. map-390: the bottom sheet covered the tab bar and the You marker; the sheet now sits above the tab bar, is one compact row, and the y range was recentred.
6. map-390 dark: the raised Record button was cut by the sheet; the tab bar now stacks above the sheet and the sheet has more bottom padding.
7. map/result-390: the filter chip row was cut mid-word; it now scrolls with an edge fade.
8. home-returning-390: "check-/in?" broke at the hyphen; non-breaking hyphen.
9. home-returning-390: orphaned "s)." in the update banner; non-breaking spaces in "about 20 s".
10. home-returning: the diagonal stripe in the Record card was a hard step of the 120-degree gradient after PNG quantisation; replaced by a flat tint.
11. home-returning-1440: the Latest card had a large empty area under the strips; it now ends with the glyph legend pinned to the bottom, level with the calendar card.
12. Density strips: group labels collided with tick labels and the You line crossed the tick labels; the strip geometry is now computed from whether labels are shown.
13. result-390: the header chip wrapped alone under the title; the spacer is hidden on phone and the chip aligns.
14. result mini map: the trail and the "Earlier" legend crowded the You label; trail removed, label below-right.
15. result-390: "Voices near you" subtitle truncated; the locate button is desktop-only.
16. result: "Recording checks" summary wrapped under its icon; summary wraps as a flex row with padding.
17. result: "coming later" orphan; non-breaking space.
18. progress-390: page overflowed to 458 px (inline grid); now a `minmax(0,1fr)` grid.
19. progress-390: "Targe" clipped, the "193 Hz" pill wrapped, and the row menu crowded the date; label fixed, pill nowrap, menu desktop-only, date column 84 px.
20. Full-page captures showed the tab bar mid-page; the capture now pins it to the page bottom.
21. components: the "3.7 s" ring caption overlapped the next label; caption spacing fixed. The disclosure card no longer stretches to the list height, and icon names no longer wrap ("locate-/fixed", "arrow-left-/right" and four more; 5 columns, nowrap, 12 px instead of 10 px).
22. soundcheck-390: "Too loud" wrapped onto two lines; the meter scale is a three-column grid with no wrapping.
23. settings-390: icons and switch labels were misaligned with the text column, the "All up to date" badge sat under the icon, and the storage legend had a large gap; all now align to the 52 px text column with tight legend rows.
24. settings-390: credits wrapped "CC BY / 4.0" and labels and values looked alike; one column on phone, non-breaking licence names, values in text colour.

### Re-run checks

- Design critique: hierarchy unchanged (title, Record, data); no decoration left that is not data, type, icon or colour.
- Accessibility: axe-core 4.14.1 on 9 pages x light/dark x 1440/390 (36 scans): 0 violations. Icon badges are `aria-hidden`; the adjacent heading carries the meaning.
- DOM lint: no page overflow, no overlapping or clipped text, except the visually hidden h1 on Reading (intended).
- App: `IconBadge` breathing pulse is off under reduced motion (base.css rule); home unit tests and the step-3 e2e assert the badge icons (the first push missed the e2e selector and failed Pages; fixed forward in 3125741).

### Not checked in round 2

- Real devices (only Chromium emulation); 1024 to 1439 px and 640 to 1023 px widths were not re-rendered.

## Round 3 (Dec 13): session history, honest pitch change, "New recording"

Owner: "this looks good, but just to confirm: The details on a single recording, is that now only visible for the latest one? Is there still a clear way to see your recording history and the same details page for each one?" and ""Record again" is also confusing, it sounds as if it's overriding the recording but I assume this is to just take a new recording?"

What changed:

1. Session details for any session: new `mockups/session.html`, the Result template for an older session. Header with that session's date and "Session 6 of 7 · 19:12 · Microphone", previous/next arrows, the checks chip, an expanded "Compare with latest" chip and panel, "Back to Progress" (no "New recording" on a past session), and a `...` menu (Download recording, Delete recording only, Delete session; the first two disabled when no audio is kept). Without stored audio, the player card becomes one line: "No recording kept. The audio was deleted; the results below stay." PNGs: `session-past-1440`, `session-past-390-full`, `session-past-noaudio-390`, `session-past-menu-1440`, `session-dark-*`.
2. Entry points, each with a hover or focus state, pointer cursor and an "Open session" tooltip: Progress rows (whole row is a stretched link with a chevron), points on both Progress charts (`progress-hover-1440`), filled calendar days (`progress-1440`), map trail diamonds (`map-trail-hover-1440`, legend "Earlier sessions, click to open"), and the Home Latest card ("Open session" link). All four are also drawn side by side in `components-1440-full`.
3. Honest pitch change: Home and Progress no longer say "a real change" for pitch. `app/src/lib/change.ts` has `SDC_F0_REL = null`, so pitch is shown as a plain difference ("Pitch +25 Hz, 168 → 193 Hz · +2.4 st") with a neutral icon. Resonance keeps its verdict because `SDC_SCALE_REL` exists. The rule is in principle 3 of `design-system.md`.
4. Home desktop: the Latest card now has stacked rows (value and 95% range on the left, strip on the right) and a footer with the legend and "Open session", so the empty block is gone. The check-in card's button is a secondary "New recording" and the "Update" banner button is secondary, so the sidebar Record is the only filled primary. The first-visit hero follows the same rule ("Record your voice", secondary).
5. "Record again" is renamed to "New recording" (tooltip "Start a new session; this one stays saved") in Result and the components page, and the empty-state copy reads "Make a new recording on another day...". New ux-copy rule in section 9.

Positioning checks for the new screens (fixed before the render): session header arrows wrapped under the title on desktop; the phone header put the arrows, `...` and back link in one top row so the title and source fit; the compare panel icons took a full row on phone; "Download recording (WAV)" wrapped in the menu; the Progress chart tooltip covered its own hovered point (now placed below-left); the map trail tooltip's chevron was drawn at map size; the components icon grid overlapped names at 5 columns (now 4) and listed "Open" twice; the entry-point demo tooltips covered the hovered items.

Re-run checks:

- axe-core 4.14.1: 0 violations on 14 pages and states (9 pages plus session past, session no-audio, session menu, progress hover, map trail hover) in light and dark at 1440 and 390 (56 scans).
- DOM lint: no page overflow or clipped text. The remaining overlaps are the intended visually hidden h1 on Reading and the open `...` menu over the header in the `menu=1` state at 390 (that state is only rendered at 1440; on phone the menu should open as a bottom sheet, not drawn).
- Design critique: the session page answers "which session, compared with what" before the numbers; the compare panel keeps the honest-change wording.

Live app strings for the build step (not changed in this round):

- `app/src/App.svelte:393` "Measure again" (button)
- `app/src/components/Home.svelte:221` "Record again" (button); `Home.svelte:187` "Record again on another day to see how your resonance changes."
- `app/src/components/Progress.svelte:146` "Record again on another day to see a trend"
- tests that assert them: `app/src/components/home.test.ts:71,80,86`, `app/src/components/progress.test.ts:34`, `app/e2e/step3.spec.ts:55`
- `app/src/lib/quality.ts:86` "...then record again." is advice to redo a bad take; it may stay or become "then make a new recording".

Not checked in round 3: real devices; the phone `...` menu as a bottom sheet; keyboard flow across chart points (specified, not prototyped).
