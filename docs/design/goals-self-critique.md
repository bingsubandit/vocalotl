# Self-critique: goal profiles, label-free map and take comparison (M4b)

Design round 5, 2026-12-15. Phase 1 (design only, no app code). Owner review index: `goals-review-1.md`.

Sources: `docs/plan.md` (M4b, the Release 1 goals row, M3c, "Progress claims", "Targets and progress"), `design-system.md` (section 9 copy rules), `tokens.css`, the approved mockups. Skills followed: design-critique and accessibility-review checklists (anthropics/knowledge-work-plugins `design`), dataviz for the strips and the map.

New files: `mockups/goal-start.html`, `goal-edit.html`, `goal-mix.html`, `map-free.html`, `home-goal.html`, `session-goal.html`, `progress-goal.html`, `compare.html`; `mockups/assets/goals.css`, `goals.js` (profile data, strips, label-free map), `goals-icons.js` (11 more Lucide icons). `charts.js` `series()` gained an optional `noGroups` flag (hides the female/male margin; existing pages unchanged). `render.cjs` lists the new pages and states. No new tokens. No illustrations: the starting-point glyphs are small pitch-by-resonance diagrams drawn from lines and boxes, plus the Lucide compass.

## Decisions in the drawings

- **No gender needed anywhere.** Starting points are named by what changes ("Higher and brighter", "Lower and darker", "A mix of both", "Set each part yourself", "Just explore"). A small optional hint ("Often chosen for a more feminine voice") is open question 1.
- **One objective per part:** Ignore, Keep, Raise, Lower, Target (a radio group per part). "Target" opens a range editor on the user's own axis (start, now with its 95% range, the band, two thumbs and two number fields). Raise and Lower have no end point and are measured from the start session. Parts in the app today: Pitch, Upper pitch (highest 10%), Pitch movement, Resonance. Vocal weight, brightness of "s" and vowel spread are listed as "Being tested" and cannot be chosen.
- **Start session and favourite voices** sit in the editor's side column with a small label-free map of the goal.
- **A mix of both** (`goal-mix`): two sets of real reference voices, "Same pitch, different resonance" (about 175 Hz, 0.92 to 1.12) and "Same resonance, different pitch" (about 1.03, 130 to 210 Hz), on a map with the two strips shaded. The page says there is no single middle point. Starred voices give the target ranges.
- **Pitch alone never counts for resonance.** When pitch is more than 2 semitones above the start, the resonance line says "This reading doesn't count toward resonance" (Home, Session, Progress), and Progress draws those sessions hollow with the reason under the chart. Compare says when the two takes are fair to compare (pitch within 2 semitones).
- **Explore** has no tags, no target, no status colour, only "start → now" with "difference only" or "within measurement noise", and the line "There is no score and no right direction."
- **Verdicts follow `change.ts`:** resonance gets "No clear change yet" / "within measurement noise"; pitch, upper pitch and pitch movement get a difference only. Target position ("Above target", "Below target", "In target") is a position with the 95% range next to it, not a grade.
- **Label-free map** (`map-free`): every reference voice is the same grey dot; axes read "Pitch (Hz), ← lower / higher →" and "Resonance (scale), ↑ brighter / ↓ darker". "Gender labels" is an off-by-default chip; on, a note says the labels are what each speaker reported to the dataset, describe the recordings, and are not used for the goal. The inspector shows per-axis distance to the user with the user's 95% range, and whether the voice is inside the target. A List view (table on desktop, rows on phone) gives the same data with keyboard keys, clip length or "No clip" per voice.
- **Migration:** legacy Targets become a profile called "My goal" with no starting point; Home shows a one-time banner ("Nothing else was added or guessed"); Progress shows each session's goal snapshot.
- **Female/male strips** are replaced on goal screens by the user's own axis (start, now, target). The group strips stay only on the existing result page and the map with labels on.

## Pass 1: design critique

| Finding | Severity | Change made |
|---|---|---|
| Compare: the "What changed" table broke into the wrong columns (a CSS rule sized every SVG, icons included, to 100% width) | red | Rule scoped to chart SVGs; all rows checked again at 1440 and 390 |
| Compare: "Against your goal" used difference bars around zero, so the target sat left of zero and read as nonsense | red | Replaced by one axis per part with the target band and both takes (A filled, B hollow) with their ranges |
| Home and goal editor: strip labels rendered at 9 px because the SVG was scaled down | yellow | Strips drawn at the width they are shown at (300 to 480 px), labels 12 px |
| Map: the rotated "darker / brighter" labels overlapped the axis title in small maps | yellow | Direction words moved inside the plot corners with a surface halo; axis title stays rotated |
| Mix page: favourite summary drew two dots on zero with no meaning | yellow | Replaced by an axis per part with C and G marked and the derived range |
| Goal lines were long ("your 95% range 183–204 overlaps it") | yellow | Shortened to "8 Hz above · 95% range 183–204 reaches it"; the pitch-check sentence only on Progress and Session |
| Compare pickers wrapped to two lines on phone | green | Short dates on phone ("A · 2 Dec") |
| Map toolbar wrapped on phone | green | Voice count hidden below 640 px |
| Map list: values printed "−0.00" and "−0.0" | green | Zero shown as 0.00 / 0.0 |
| Map list never showed a voice without a clip | green | One row shows "No clip" so the state is drawn |
| Progress resonance chart still drew female and male margins on a label-free screen | yellow | `series()` `noGroups` flag; goal pages use it |
| Hierarchy | ok | Each page has one filled button at most (Continue / Save goal in focus mode; Record elsewhere). Home keeps "New recording" secondary |

## Pass 2: accessibility review (WCAG 2.1 AA)

Automated: axe-core (wcag2a, wcag2aa, wcag21aa, best-practice) over all 8 pages and 11 states, light and dark, 1440 and 390. First run: `aria-required-children` x2 on `goal-mix` (lists without list items). Fixed. Final run: 0 violations everywhere.

| Check | Result |
|---|---|
| Contrast | Only existing tokens. Objective tags: accent on accent-soft 4.7:1 (light), link step on soft 6.9:1 (dark). Chart text `--text-muted` 6.9:1 / 8.0:1. "Doesn't count" note: text on `--warn-soft` 15:1, icon `--warn` 5.0:1 |
| Colour alone | Never: target = dashed outline plus the word; status = icon plus word; take A filled vs B hollow plus letters; labels on = circle vs triangle plus "(self-reported)" |
| Keyboard | Objectives are radio groups (one tab stop, arrows move); the range thumbs are `role=slider` with `aria-valuetext` ("185 Hz") and number fields next to them; map: arrow keys move to the next voice that way, Enter selects, F favourites, L opens the list; the list rows are one tab stop with arrow keys (focus state drawn in `map-free-list-1440` and `goal-edit-focus-1440`) |
| Targets | Buttons, chips, radios 36 px under a fine pointer and 44 px under `pointer: coarse`; thumbs 22 px with a 44 px hit area; play rings 44 / 64 px |
| Screen-reader names | Every chart `role=img` with a sentence (start, now, target); favourite toggles `aria-pressed` with "Add voice C to favourites"; picker buttons "Take A: Wed 2 Dec. Change"; the compare table uses table roles with row headers; no-clip rows say "No clip" |
| Motion | No new animation; existing motion tokens apply |

## Not fixed

- Each grey map dot is below 3:1 against the surface (as in the approved map). The cloud is read as a whole; the List view is the accessible alternative.
- In the range editor the "Start" label can touch a thumb when the start is near a band edge.
- The "Against your goal" strips on Compare have no tick labels; the numbers are in the text beside them.
- On the map, favourite stars can hide under the selected voice at this zoom.
- The Progress chart's right-margin labels "Target" and "Start" overlap when the two are close (an existing `series()` behaviour).
- axe does not check SVG text contrast; it was checked by hand against the token table.
