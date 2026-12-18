> Mockups updated to match the build on 2026-12-18.

# Owner review 1: goals, label-free map, comparing takes (M4b)

Phase 1 mockups, 2026-12-15. No app code. Critique and accessibility pass: `goals-self-critique.md`. Sources in `mockups/`; add `?theme=dark` to any page.

## Screens

| # | Screen | What it shows | PNGs (`png/`) |
|---|---|---|---|
| 1 | Choose a starting point | Five starting points named by what changes; no gender needed | [1440](png/goal-start-1440.png), [390](png/goal-start-390-full.png), [dark](png/goal-start-dark-1440.png) |
| 2 | Edit goal | Ignore / Keep / Raise / Lower / Target per part, start session, favourite voices, goal on the map | [1440](png/goal-edit-1440-full.png), [390](png/goal-edit-390-full.png), [dark](png/goal-edit-dark-390-full.png), [higher and brighter](png/goal-edit-higher-1440-full.png), [moved targets](png/goal-edit-migrated-1440-full.png), [keyboard focus](png/goal-edit-focus-1440-full.png) |
| 3 | A mix of both | Same pitch with different resonance, and the reverse; star voices to set the target | [1440](png/goal-mix-1440-full.png), [390](png/goal-mix-390-full.png), [dark](png/goal-mix-dark-1440-full.png) |
| 4 | Map without labels | Grey dots, descriptive axes, distance to you per axis with range, clip or no clip, labels as an option | [map](png/map-free-1440.png), [390](png/map-free-390.png), [dark](png/map-free-dark-1440.png), [list](png/map-free-list-1440.png), [list 390](png/map-free-list-390-full.png), [labels on](png/map-free-labels-1440.png), [list with labels](png/map-free-list-labels-1440.png) |
| 5a | Home with a goal | Latest on your own axis; goal card per part | [mix](png/home-goal-1440.png), [390](png/home-goal-390-full.png), [explore](png/home-goal-explore-1440.png), [explore 390](png/home-goal-explore-390-full.png), [higher and brighter](png/home-goal-higher-1440.png), [moved targets](png/home-goal-migrated-1440.png) |
| 5b | Session with a goal | Goal lines for this session, tiles on your own axis, label-free map, near voices | [mix](png/session-goal-1440-full.png), [390](png/session-goal-390-full.png), [explore](png/session-goal-explore-1440-full.png) |
| 5c | Progress with a goal | Goal summary, target bands, hollow points that don't count, goal per session | [mix](png/progress-goal-1440-full.png), [390](png/progress-goal-390-full.png), [explore](png/progress-goal-explore-1440-full.png), [dark](png/progress-goal-dark-1440-full.png) |
| 6 | Compare two takes | Both players, change per measure with its range, fairness note, goal position, both on the map; no verdict on gender | [1440](png/compare-1440-full.png), [390](png/compare-390-full.png), [dark](png/compare-dark-1440-full.png) |

## Open questions

1. **Hints under starting points.** Each card has a small line such as "Often chosen for a more feminine voice". Keep them, or drop every gender word? Keeping them helps people find their way in; dropping them makes the screen fully label-free.
2. **Gender labels on the map: off or on by default?** Drawn off (one grey dot per voice). On by default keeps today's look; off makes the label-free view the normal one and labels a choice.
3. **Raise and Lower without an end point.** They are measured only from the start session. Should they also take an optional "by about" amount (for example +2 semitones)? With an amount, Home can say how far along you are; without, it only shows the change.
4. **Moved targets.** Old Targets become a goal called "My goal" with a one-time banner on Home. Is that name fine, and should the banner show at all, or should the change be silent?
5. **Sessions where pitch rose 2+ semitones.** They are drawn but say "doesn't count toward resonance". Alternative: hide their resonance from the goal status entirely. Current choice keeps the numbers visible and explains them.
6. **Explore and measurement verdicts.** Explore still says "within measurement noise" for resonance (a statement about the measurement, not a score). Keep it, or show only numbers?

## Owner feedback, 2026-12-15 (verbatim)

> Goals look good. Let's remove the proposed "edit your voice" thing that's uncomfortable. But also, don't our goal designs change when we actually have gender measurement? I imagine that most people's goals are "sound like a woman/man/androgynous" and we don't have the measurements yet. Similarly, what about when we are representing additional axes like weight?
> 1) yes keep.
> 2) on by default.
> 3) no end point for now.
> 4) I'm confused what you need a banner for?
> 5) I thought we handle that separately already in our measurements? let's allow thos esessions.
> 6) let's show only numbers.

### Lead reading, for round 2

1. Keep the hints under starting points.
2. Gender labels on the map are on by default; the label-free view becomes the option.
3. Raise and Lower stay without an end point.
4. Banner: asked the owner (it tells people who already set Targets where those went). Lead proposal: no banner; the old Targets simply appear as "My goal".
5. Allow sessions with a pitch rise of 2+ semitones; drop "doesn't count toward resonance". Note: the F0 bias is removed by HSTW and reduced by fuse (synthetic, `plan.md` line 422), not by today's m0avg. Ship this with the method change.
6. Explore shows numbers only, no "within measurement noise".
- "Edit your voice": not found by that wording in the mockups; asked the owner which element.
- Gender measurement and more axes: see the answer in the session; round 2 makes the goal model a list of parts so new measures (perceived gender after M3, weight) slot in as new parts without a redesign.

> NO people have used the site so far so we don't need to worry about that

Round 2: no migration of old Targets at all. Drop the banner, the "My goal" name and the "moved targets" variants (goal-edit `p=migrated`, home-goal `p=migrated`).
