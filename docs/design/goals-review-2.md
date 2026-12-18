> Mockups updated to match the build on 2026-12-18.

# Owner review 2: goals (M4b), round 2

Revision of round 1 with the owner's answers (`goals-review-1.md`, quoted verbatim there). Same screens and PNG names as round 1. axe-core 4 (wcag2a, wcag2aa, wcag21aa, best-practice): no violations on every re-rendered page, light and dark, 1440 and 390.

## Changes
1. Starting-point hints kept (Q1, no change).
2. Map: gender labels are **on** by default (Q2). The label-free view is now the variant: `map-free-nolabels-*`, `map-free-list-nolabels-*`.
3. Raise and Lower stay without an end point (Q3, no change).
4. No migration (owner: no one has used the site). Removed the "My goal" profile, both banners, the Progress note and the `*-migrated-*` screens.
5. Sessions with a pitch rise of 2+ semitones count like any other (Q5). Removed the warning on Home, Session and Progress, the rule on the goal page, the hollow-point legend and the line on "A mix of both". Ships with the fuse method switch, which removes most of the pitch bias.
6. Explore shows numbers only (Q6): the change and its 95% range, no "within measurement noise".
7. Own-voice previews (hearing your voice with changed pitch or resonance) are dropped from the plan (`plan.md` M5). The goals screens never drew them.

## Still open from the round 1 self-critique
- "Start" label can touch a slider thumb (goal edit).
- Compare strips have no tick labels.
- Stars can hide under the selected voice on the map.
- Progress "Target" and "Start" labels overlap when close.
- The dashed area around "You" on goal-mix is missing from its legend.
These are layout fixes with no design choice in them; they are done at build time against these mockups, each with a screenshot check.

## Later, not in this round
When perceived gender is measured (M3), it becomes one more part of a goal, with its own Keep / Raise / Lower / Target, and the starting points can aim at it. Other new measures (for example weight) are added the same way. The goal model is a list of parts, so this needs new rows, not a new layout.

## Owner approval
2026-12-18, "Approved": the round 2 mockups are approved for build, trimmed to the fewer-words rule ("Don't use too many words. Use visual cues."): one short line where a paragraph was, values shown with bars, ranges and icons, explanations behind a disclosure.
