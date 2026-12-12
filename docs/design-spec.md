# vocalotl app design spec v2 (lead, 2026-12-12)

Why: the owner's review of the first app. It was mostly black and white, text instead of colour and icons, had no hover or easing, had a map you could not zoom or filter where close dots could not be clicked, used "labelled male/female", had a separate sessions page with unclear navigation, and had no progress chart. The UX survey (researcher, 2026-12-12) is summarised at the end. These decisions are binding for the implementation steps below.

## Information architecture
- Hash routes: `#/` Home, `#/progress` Progress, `#/map` Map, and later `#/practice`.
- Mobile: a bottom nav of Lucide icon plus label. Desktop: the same items in the top bar.
- Theme, export, import and about go in a settings menu (gear icon).
- There is no separate sessions page; the session list lives under Progress.
- Home:
  - No sessions yet: an onboarding hero with the axolotl, one line of text, a primary "Record" button and a small "Use a file" link.
  - With sessions: the latest result card, the change since baseline (only when the change is reliable), a mini trend sparkline, and "Record again".
- Result screen: one scroll, no tabs.
  - Pitch and resonance, each with its value and 95% range, plus a range strip: female and male bands, your marker and your 95% whisker.
  - A recording-checks status chip (check or alert icon) that expands.
  - An inline map preview that links to Map.
  - "Voices near you".

## Visual system
- Groups (owner decision, which reverses the earlier no-pink/blue rule): Female is a saturated rose (about #D6336C) and Male a saturated cobalt (about #2563EB), each with a tuned dark-mode step.
  - Shapes stay as backup: circle for female, triangle for male.
  - Labels are just "Female" and "Male". The note that these are the dataset's self-reported labels moves into the info disclosure.
- "You" is an ink diamond with a white ring and an accent halo.
- Brand accent: violet (about #6D4AFF in light mode, #A996FF in dark), so no UI colour reads as a gender.
- Every colour passes `validate_palette.js` and `contrast.test.ts` in light and dark.
- Icons: Lucide (`@lucide/svelte`). Every button is an icon plus a label.
- Type: the system stack for body text; one self-hosted variable display face, subset, for headings; tabular numbers for values.
- Motion tokens:
  - easing `cubic-bezier(.2,.8,.2,1)`;
  - durations of 120, 200 and 320 ms;
  - number tweens and your point dropping in via `svelte/motion`.
  - Under `prefers-reduced-motion` there is no movement, only fades of 120 ms or less.
- Every control has hover, press and focus states. Cards lift slightly on hover. A hovered dot grows 1.6x and gains a ring.
- Axolotl: one simple SVG line character in 3 poses (waving, listening, sleeping), used only in onboarding, loading (gills pulse) and empty states. Never next to a result judgement.

## Map v2
- Zoom and pan with d3-zoom: wheel, drag and pinch.
  - Buttons: +, −, reset and "Find me". Keyboard: + − 0 and the arrow keys.
  - Zoom range 1x to 12x.
- Rendering:
  - At 1 to 2x: per-group density contours (the 50% and 90% regions, tinted) plus faint dots.
  - Above 2x: full dots.
  - Switch to canvas only if a frame takes more than 16 ms.
- Picking: Delaunay `find` on zoomed screen coordinates, within 24 px for touch and 14 px for a mouse. When 2 or more voices lie within 6 px, show a small chooser ("3 voices here").
- Filter chips: Female/Male, LibriSpeech/VCTK (Common Voice later) and "has clip". Counts update live, and the table view stays in sync.
- Selection panel (a side panel on desktop, a bottom sheet on mobile):
  - pitch, scale, group and dataset;
  - a play button;
  - "Compare with me", giving the difference in semitones and %.
- You: a diamond plus a 95% ellipse. Past sessions show as a faded trail. An optional goal region can be dragged.
- Mobile: the map embedded in a page is static, so one finger scrolls the page. "Explore" opens a full-screen map where one finger pans.

## Audio
- Circular play button whose SVG ring fills with progress (stroke-dashoffset updated per animation frame).
  - The icon morphs between play and pause.
  - It shows the remaining seconds.
- A waveform only for your own recording: precomputed peaks, scrubbable.
- One clip plays at a time.

## Progress
- Two stacked time charts that share the date axis: pitch (log Hz) and resonance.
  - Each session is a point with its 95% band.
  - A baseline line and a target band the user sets.
- Trend sentence ("Your resonance is trending up"): shown only when a change exceeds both:
  - 1.96·sqrt(se1²+se2²);
  - the method's cross-session smallest detectable change (SDC).
  Until M3b is scored, this uses the dev estimate in `bench/DEV_M3B.md` for the method the app runs. It is replaced when the scored method ships.
- Flag resonance points where F0 rose more than 2 semitones from baseline: a hollow marker and a short note, because resonance estimates drift slightly with pitch.
- Below the charts: the session list with a calendar strip.
- Empty state when there are fewer than 2 sessions: a ghosted chart and "Record again on another day to see a trend".

## Build steps
Each step is one implementer, in this order; steps 2 and 3 may run in parallel after step 1.

1. **Foundation and navigation.**
   - Tokens, Lucide, display font, component states, router, navigation, settings menu, Sessions moved under Progress, the label change, and the stray-comma fix in "Voices near you".
   - Acceptance: palette and contrast tests pass; e2e covers navigation at 390 and 1280 px and by keyboard; under reduced motion, no transitions over 120 ms.
2. **Map v2.**
   - Acceptance: zoom changes the axis domain (e2e with wheel, plus a simulated pinch); two dots 3 px apart open the chooser; filter counts match the table; a keyboard-only user can select and play a clip; under 16 ms per frame while panning with 4x CPU throttle.
3. **Result screen, Home and audio.**
   - Acceptance: component tests for both Home states; ring progress within 5% of currentTime; aria labels kept; lead reviews screenshots.
4. **Progress charts.**
   - Acceptance: the reliable-change rule is a pure, tested function; e2e with seeded IndexedDB renders N points and the F0 flag.

## Survey references
- Acoustic Genderspace Viewer: select a point, see its stats and play it.
- Genderfluent: getting-started checklist and calendar.
- Euphonia: per-take dashboard.
- Duolingo and Headspace: one clear "today" action, no guilt mechanics.
- Strava and Apple Health: trend bands, and a trend sentence only when the change is real.
- Tuners and Yousician: target-zone meters, for the later exercises.
- Our World in Data and Gapminder: filter chips and timeline trails.
- Every Noise at Once: click to play.
- Observable: zoomable scatterplot with Delaunay find plus zoom.

## Design process (owner, 2026-12-12)
Every design step uses Anthropic's design plugin skills, the reference for design work: https://github.com/anthropics/knowledge-work-plugins/tree/main/design (skills in `design/skills/`):
- **Before reporting**, the implementer runs `design-system` (audit of tokens and components), `accessibility-review` and `ux-copy` over its changes.
- **Before a step counts as done**, the lead runs `design-critique` on the step's screenshots, at 390 and 1280 px, light and dark.
