# Self-critique: perception estimate (M3c) and live practice (M4c)

Design round 6, 2026-12-17. Phase 1 (design only, no app code). Owner review index: `m3c-m4c-review-1.md`.

Sources: `docs/plan.md` (M3c, M4c, "Voice quality: weight, falsetto, roughness", "Targets and progress"), `bench/PREREGISTRATION_M3_DRAFT.md` Amendment 2 item 7 (band cut-points), `bench/m3/results/locked/` (evidence numbers), `design-system.md` (principles, section 9 copy rules), `tokens.css`, the approved mockups and the goals and storage reviews. Method: the design-critique and accessibility-review checklists of the `design` plugin, applied by hand to my own renders (the plugin skills are checklists, not tools that open files), plus axe-core 4 on every page and state.

New files: `mockups/perception-result.html` (the Result page with the estimate in all states), `perception-why.html` (cues, limits, evidence), `perception-settings.html`, `perception-bands.html` (wording spec for the owner), `practice.html`, `practice-live.html`, `drill.html` (three drills, three steps each); `mockups/assets/perception.css|js`, `practice.css|js`, `practice-icons.js` (28 more Lucide icons). `render.cjs` lists the pages and states. No new tokens. No illustrations: the only pictures are icons, the five-step scale, diverging bars and the pitch trace, all drawn from data.

## Decisions in the drawings

- **Qualitative only.** The estimate is a title (the band), a one-line description and a five-step ordinal scale. There is no number, no marker inside a band and no interval. Band colour is the accent, never rose or cobalt (principle 5). The cut-points 0.10 / 0.35 / 0.65 / 0.90 appear only on the owner-facing wording page.
- **Wording describes how a recording may be heard.** "May be heard as male-sounding", "May lean male-sounding", "Could be heard either way", "May lean female-sounding", "May be heard as female-sounding". The middle band says plainly that a mixed estimate does not mean an androgynous sound (plan: a posterior near 0.5 is not evidence of an androgynous percept). Alternative B (masculine / feminine) is on `perception-bands`.
- **Fixed text** from the plan on every estimate, and the "Still being tested" note while the model rests on labelled reference voices. The note comes from the model version, not from the user, and cannot be dismissed.
- **Less certain** replaces the band (no estimate drawn), says it is about the model's limits, and lists which cues are unusual. Information, not a warning: neutral icon, no warning colour.
- **No estimate** (too short, too noisy) lists what was checked, which check failed, one fix and New recording. The recording stays saved. The 2 s figure is the model's own rule for pitch cues (`bench/m3/features.py`, F3); the other thresholds are not fixed yet.
- **Which cues moved it.** Seven cues of the frozen core (pitch, upper pitch, pitch movement, resonance, vowel brightness, brightness of "s", vowel spread) as diverging bars with direction (arrow and words) and a three-step size. Cues the app does not show elsewhere say "no number yet". The card shows the top three; the detail page all of them.
- **Evidence page.** Model version and fingerprint (`FROZEN.json` sha256 4883abd3), what the 1,254 held-out voices did by band as counts (3 of 834, 3 of 25, 3 of 17, 10 of 16, 350 of 362 labelled female), each test with status and a link to its results file, and what has not been run. Every number was read from `bench/m3/results/locked/test1_locked_fold.txt`, `test2_ears.txt`, `test3_saa.txt`. The weak middle bands and the weak within-label listener agreement (LibriTTS-P: 0.83 overall, 0.11 within female-labelled, 0.41 within male-labelled) are stated, not hidden.
- **Optional and hideable for good.** First time: an invitation card in place of the estimate (Show / Not now / Never show). Card menu and Settings switch hide it everywhere; nothing else changes; a confirm dialog says so. Works with no goal; says it never changes goals or progress.
- **Live pitch.** Current Hz with note, a voiced-input indicator (dot plus words, not colour alone), a position chip ("In your range"), a 10-second trace with the user's range, aim Raise / Lower / Keep / Explore as in goals. Unsure readings are open dots and never counted; a suspected octave jump is flagged at the edge and not counted; gaps are left empty. Silent state tells what to do.
- **Drills.** Pitch; Resonance with pitch held steady (heed, who'd, hod, had, each neutral, small, large, one word per attempt, tokens more than 1 semitone off are set aside: the plan's range exercise); Both in speech (first sentence of the passage). Each: Listen (examples and cue), Try (live pitch, short attempt), Replay (your attempt, what happened, compare by ear), Next step. A drill never writes to Progress.
- **Live resonance is shown as a clearly labelled later item** (dashed tile on Practice, in the drills, in live pitch), not omitted. Reason: the drills ask for resonance changes, so a person would otherwise wonder why no resonance meter exists, and the plan gates it on a pre-registered check that has not been run. The drills do not measure resonance at all; they give pitch feedback (the steadiness requirement is measurable) and an example to compare by ear. Omitting it is the alternative (owner question 11).

## Pass 1: design critique (first renders)

| Finding | Severity | Change made |
|---|---|---|
| Cue effect words wrapped mid-word ("female-/sounding") | yellow | Effect column widened to 236 px; on phone the words move under the bar |
| Phone: card heading, "Model's estimate" badge and menu squeezed the title to three lines | yellow | Badge hidden below 640 px (the fixed text says it); title on one line |
| Phone: cue name and effect fought for one row ("Upper / pitch") | yellow | Phone rows stack: name and value, bar, effect |
| Evidence page: the test list was drawn twice on desktop (the phone cards were forced visible by an inline style) | red | Inline display removed; cards only below 640 px |
| Evidence page: band table row labels were smaller than the numbers | green | Row header set to 14 px |
| Wording page: "femasculine" in alternative B (replace order) | red | Female replaced first |
| Wording page: "every title starts with may" was false for the middle band | green | "says may or could" |
| Less certain: a dashed empty scale read as a broken chart | yellow | Scale removed in that state |
| Opt-in copy "rough, wordy estimate" is odd wording | yellow | "a rough estimate in words, not numbers" |
| Live trace: range label sat on the line and on the current-reading dot | yellow | Label at the left, above the band |
| Live trace: unsure readings drawn as tiny dashed circles looked like noise | yellow | 9 px open circles with a solid outline; legend matches |
| Live trace: octave label cut off at the right edge on phone | yellow | Label flips to the left and shortens on phone |
| Hide dialog used a dark "danger" fill for a non-destructive action | green | Primary button; no danger styling |
| Hierarchy | ok | Result: answer first, then scale, then cues, then the test note. One filled button at most (Record in the navigation; Start attempt / Start listening in focus mode) |

## Pass 2: accessibility review (WCAG 2.1 AA)

Automated: axe-core 4 (wcag2a, wcag2aa, wcag21aa, best-practice) over every page and state, light and dark where drawn, 1440 and 390: 73 scans. First run: `region` on the practice and drill pages (the bottom dock was outside a landmark). Fixed (the dock is a labelled `section`). Final run: 0 violations in all 73.

| Check | Result |
|---|---|
| Contrast | Only existing tokens. Accent step on accent-soft 4.7:1 light, link step 6.9:1 dark (note, chips). Muted text on surface-2 6.0:1. Voiced pill ok on ok-soft 5.5:1. Warn text on warn-soft 5.0:1. The scale's inactive steps use `--border-strong` outline (3.6:1); the active step is accent fill (5.4:1) |
| Colour alone | Never. Band = filled step plus bold label plus chevron plus the title text. Cue direction = side, arrow and words. Voiced = dot plus "Voice heard / No voice heard". Position = icon plus words. Unsure reading = open dot, in the legend and the text. Replay token problem = warn icon plus "set aside" |
| Keyboard | Menu items, dialog buttons, aim radio groups (one tab stop, arrows move), range thumbs `role=slider` with `aria-valuetext` ("180 Hz") and number fields beside them, drill steps `aria-current=step`. Dialog focus trap and Escape to be built |
| Targets | Buttons, chips and radios 36 px fine pointer, 44 px under `pointer: coarse`; thumbs 20 px with a 44 px hit area; play rings 44 px |
| Screen readers | Scale is an ordered list, `aria-label` "Estimate, band 4 of 5: May lean female-sounding"; band title in a `role=status` region; charts `role=img` with a sentence; cue rows are list items with the effect as text; the trace is not a live region (see below) |
| Motion | None added. The live trace would follow the input per frame without easing, as the level meter does |

## Not fixed (and why)

- **The live readout must not chatter to screen readers.** Mockups cannot show timing. Build spec: the reading is `aria-live="off"`; the voiced indicator and position chip change politely at most once per second; the final result of an attempt is announced once.
- **The trace has only a one-sentence text alternative.** The numbers during a take change faster than text can follow; the replay screen gives the counted time in range, unsure readings and tokens as text. Owner may want a table view of an attempt.
- **Phone stepper shows numbers only** (existing focus-mode behaviour).
- **Sample numbers are illustrative** (188 Hz, 7.4 s in range, 7.9 st). Placeholder rules, not measured: the 3 s "no voice heard" delay and the "about 10 seconds" attempt length. The 2 s voiced-speech minimum and the 1-semitone drill rule come from the model code and the plan.
- **Cue effect sizes ("a lot / some / a little") need a rule** derived on dev data before build: how the leave-one-cue-out change in log odds maps to the three steps. Not designed here.
- **Resonance 0.84 with 193 Hz in the less-certain example is invented** to show a typicality failure; the real list comes from per-cue typicality in `bench/m3`.
- Dark mode was drawn for the Result states, live pitch and one drill; the other states use the same tokens.

---

## Round 2 (2026-12-17): wording B, quantified cues, in-app evidence, no live resonance

Supersedes the earlier text where they differ: wording is masculine/feminine (no alternative A); the evidence page has no outbound links and lives at `perception-evidence`; the seven cues carry values, ranges and pull (no "no number yet"); live resonance is not drawn anywhere (the "later" tiles are gone); the resonance drill has two words (heed, who'd). Changed files: `perception-why`, `perception-bands`, `practice`, `practice-live`, `drill`, `assets/perception.js|css`, `assets/practice.css`, `render.cjs`; new `perception-evidence`.

### Pass 1: design critique (round 2 renders)

| Finding | Severity | Change made |
|---|---|---|
| Cue rows on the Result card read "0.99" for resonance while the cue page says 99 % | yellow | Card rows now use the same formatter as the cue page; the cue page says "0.99 there, 99 % here" and the mismatch with the tile is flagged to the owner |
| Upper pitch said 252 Hz on the card but the tile says "highest 10% above 263 Hz" | yellow | Both 263 Hz |
| "Likely range" appears as a bar and again as text | green | Kept on purpose: the bar is a picture for sighted users, the text is what screen readers read; low cost |
| Evidence tables would not fit a phone | yellow | Tables become labelled stacked rows below 640 px (no sideways scrolling) |
| Old evidence page said the listening-study re-runs were "not run yet" | red | Corrected from `test4_perception.txt`: reported as direction-only results |
| An inference I wrote about EARS middle-band voices went beyond the table | red | Removed; the sentence now states only the counts (10 of 103 in the middle bands, all labelled female) |
| Hierarchy | ok | Why page: cues first, limits, evidence summary with one button, hide. Evidence page: reading guide first, then tables from the strongest evidence to the weakest. One filled button at most |

### Pass 2: accessibility review (WCAG 2.1 AA)

Automated: axe-core 4 (wcag2a, wcag2aa, wcag21aa, best-practice) over every perception, practice and drill page and state, light and dark where drawn, 1440 and 390: after a second pass (noise bands and the not-measured state; one `definition-list` violation found and fixed) 82 scans, 0 violations.

| Check | Result |
|---|---|
| Contrast | Only existing tokens. The Experimental badge is accent on accent-soft (4.7:1 light). The likely-range bar and mark are decoration with the values as text beside them (and in the `aria-label`) |
| Colour alone | Never. The range bar has its numbers as labels; pull and effect are words with an arrow; Experimental is a word and an icon |
| Tables | Real tables with column headers and row headers (`scope`); the phone layout keeps the header text with each value ("Voices: 834") |
| Screen readers | Each cue is a list item labelled by its heading; the bar is `role=img` with the range and value as a sentence |
| Targets, keyboard, motion | Unchanged from round 1 (no new controls except one link button) |

### Not fixed (and why)
- **Noise bands and Experimental badges** now come from the scored repeatability test (all five cues failed). The Experimental label's wording is mine and can change.
- **"Not measured" state** is drawn for vowel spread only (`?m=1`); the same layout would serve "s" brightness.
- **Likely ranges come from the fitted model**, not raw data histograms. If the owner wants observed ranges, they need a new pass over the cue tables.
- **Sample values** (for example 5.2 kHz, +0.06) are illustrative.
- **The dedicated "effect size" rule** (a lot / some / a little) is still to be derived on dev data before build, as in round 1.
