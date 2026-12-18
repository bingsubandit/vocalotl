> Mockups updated to match the build on 2026-12-18.

# Owner review 1: perception estimate (M3c) and live practice (M4c)

Phase 1 mockups, 2026-12-17. No app code. Critique and accessibility pass: `m3c-m4c-self-critique.md`. Sources in `mockups/`; add `?theme=dark` to any page, and the state in the second column below. Nothing in this round is published outside the repository.

## Screens

| # | Screen | States (query) | PNGs (`png/`) |
|---|---|---|---|
| 1 | Result with the estimate (`perception-result`) | five bands `b=1..5` (default 4); `s=less`; `s=short`; `s=noisy`; `s=invite`; `s=hidden`; `s=hide-dialog`; `menu=1` | [band 4](png/perception-result-1440-full.png), [phone](png/perception-result-390-full.png), [band 1](png/perception-result-b1-1440-full.png), [band 3](png/perception-result-b3-1440-full.png), [band 5](png/perception-result-b5-1440-full.png), [less certain](png/perception-result-less-1440.png), [dark](png/perception-result-less-dark-1440.png), [too short](png/perception-result-short-1440.png), [too noisy](png/perception-result-noisy-1440.png), [first time](png/perception-result-invite-1440.png), [hidden](png/perception-result-hidden-1440.png), [hide dialog](png/perception-result-hide-dialog-1440.png) |
| 2 | Cues, limits and evidence summary (`perception-why`; round 2: quantified cues) | default; `s=less` | [1440](png/perception-why-1440-full.png), [phone](png/perception-why-390-full.png), [dark](png/perception-why-dark-1440-full.png), [less certain](png/perception-why-less-1440-full.png) |
| 2b | Evidence tables, in the app (`perception-evidence`, round 2) | | [1440](png/perception-evidence-1440-full.png), [phone](png/perception-evidence-390-full.png), [dark](png/perception-evidence-dark-1440-full.png); cues without Experimental badges: [why, no badges](png/perception-why-noexp-1440-full.png) |
| 3 | Settings (`perception-settings`) | on; `s=off` | [on](png/perception-settings-1440.png), [off](png/perception-settings-off-1440.png) |
| 4 | Band wording for you (`perception-bands`) | | [1440](png/perception-bands-1440-full.png) |
| 5 | Practice (`practice`) | | [1440](png/practice-1440.png), [phone](png/practice-390-full.png) |
| 6 | Live pitch (`practice-live`) | default; `s=ready`; `s=uncertain`; `s=silent`; `s=explore`; `aim=raise` | [live](png/practice-live-1440-full.png), [ready](png/practice-live-ready-1440-full.png), [unsure](png/practice-live-uncertain-1440-full.png), [silent](png/practice-live-silent-1440-full.png), [explore](png/practice-live-explore-1440-full.png), [raise](png/practice-live-raise-1440-full.png), [phone](png/practice-live-390-full.png), [dark](png/practice-live-dark-1440-full.png) |
| 7 | Drills (`drill?d=pitch|resonance|both&s=listen|try|replay`) | nine combinations | `png/drill-<drill>-<step>-1440` and `-390-full` (for example [resonance replay](png/drill-resonance-replay-1440-full.png), [both, listen](png/drill-both-listen-1440-full.png), [pitch, try](png/drill-pitch-try-1440.png)) |

## What was fixed by earlier decisions

- Bands: P(F) cut-points 0.10, 0.35, 0.65, 0.90 (`bench/PREREGISTRATION_M3_DRAFT.md`, Amendment 2 item 7). Shown only on screen 4.
- Plan text used as written: the "model's estimate" sentence, the "still being tested" sentence, no percentages, no androgyny threshold, optional and hideable for good, works without a goal, never overrides a stated preference.
- Evidence numbers on screen 2 are read from the scored reports in `bench/m3/results/locked/`.

## Open questions (none answered here)

**Perception estimate**
1. **Wording of the bands.** A: "male-sounding / female-sounding" (drawn). B: "masculine / feminine" (screen 4). Or other words? Also: are "May lean…" and "Could be heard either way" right for bands 2 to 4?
2. **First-time behaviour.** Drawn: the estimate is off until the person chooses, via an invitation card on their first result (Show / Not now / Never show). Alternative: on from the start with the hide option, or off with the switch only in Settings.
3. **After hiding.** Drawn: the Result page shows nothing in its place; only Settings says it is off. Alternative: a one-line reminder on Result.
4. **Where the evidence lives.** Drawn: the evidence page links to the results files on GitHub (opens another site only on a click). Alternative: a static page in the app with the same tables, so the app never links out.
5. **Voice-quality cues.** The EARS test met the pre-registered rule for adopting the voice-quality package (H1\*–H2\*, CPPS; `test2_ears.txt`). The cue list drawn shows the seven core cues only. Does the shipped model version include the voice-quality cues? If yes, they need rows and names.

   *Lead note (2026-12-17):* the shipped model uses the 7 core cues only; H1\*–H2\* and CPPS are not inputs (`bench/m3/DECISIONS.md` A5). No rows or names are needed for them.
6. **Cues without a number.** Vowel brightness, brightness of "s" and vowel spread appear only as bars with "no number yet", because the app shows no value for them anywhere else. Keep, or leave those cues out of the list until they have a measure on screen?
7. **Less certain** lists which cues are unusual. Keep that detail, or show only the sentence?
8. **The middle-band caution** and the evidence table (counts per band, including that only 58 of 1,254 held-out voices fell in the three middle bands). Is that level of candour right for this audience?
9. **PTMV group results.** The test was run; its report is private (dataset terms ask for no conclusions about the speakers). The evidence page says only that group totals exist. Should an aggregate ever be published, and where?
10. **Short or noisy recordings.** Drawn: the estimate explains and offers New recording; pitch and resonance tiles are not drawn in those two states. What the tiles do for such recordings belongs to the measurement work (M1b). Confirm the split.

**Live practice**
11. **Live resonance.** Drawn as a clearly labelled "later" item (Practice, each drill, live pitch). Alternative: leave it out until it exists. Your call.
12. **Drills and history.** Drawn: drill attempts are never saved to Progress, and their recording stays in memory only until you leave. Alternative: keep a small local drill log, or allow saving an attempt like a take.
13. **Where the practice range comes from.** Drawn: set in the screen, for this practice only; a goal with Raise and no end point gives an open-ended "Aim above" line. Alternative: always read the goal's target, with no separate range.
14. **Resonance drill content.** Uses the plan's words (heed, who'd, hod, had) in neutral, small and large versions, one word per attempt, with a 1-semitone pitch rule. Is "small" and "large" the right language for people? Should the first release have fewer words?
15. **Examples.** The pitch drill plays a generated steady tone and a comparison voice; the resonance drill plays two comparison voices at one pitch with different resonance. Comparison clips come only from the licensed LibriSpeech and VCTK sets. OK, or should a drill ship without audio examples first?
16. **Practice tab.** When this ships, the "Soon" label is removed (drawn that way on screens 5 to 7). Confirm.
17. **Time and length labels** ("About 3 minutes", "about 10 seconds", "no voice for 3 seconds") are placeholders for you to adjust.

## Owner feedback

Not received yet. When it arrives it is quoted here verbatim, followed by a revision round and a second critique and accessibility pass, as `AGENTS.md` requires. No app code until approval.

### Round 1 answers (owner, 2026-12-17, verbatim)
> Use masculine feminine. Yes invitation first. What's the point of using the app if we hide everything? Yes page inside app. What are the core cues? And yes we should actually show those cues and quantify them. Yes keep list. Yes keep honesty. Yes don't publish. Yes keep split. Yes leave out live resonance until you actually add it. What is a drill attempt?

Reading (lead):
- Q1: wording B, masculine / feminine.
- Q2: invitation on the first result.
- Q3: open. The owner's question suggests hiding should not leave the result page empty; the lead clarified that hiding removes only the estimate (pitch, resonance and the other measures stay) and asked again.
- Q4: evidence on a static page inside the app, no outbound links.
- Q6: show the cues behind the estimate and quantify them (values with units and ranges), not bars marked "no number yet".
- Q7, Q8, Q9, Q10: as drawn (keep the list, keep the candour, do not publish PTMV aggregates, keep the split).
- Q11: leave live resonance out until it exists.
- Q12: open; the lead explained what a drill attempt is and asked again.
- Q13-Q17: not yet answered.

### Round 1 answers, part 2 (owner, 2026-12-17, verbatim)
> Approved, go with your recommendations

Given in reply to the lead's recommendations for Q12-Q17 (and covering the lead's recommendation on Q3):
- Q3: after hiding, the Result page shows nothing in the estimate's place; only Settings says it is off (hiding removes only the estimate; every other measure stays).
- Q12: drill attempts are never saved; audio stays in memory until the drill is left.
- Q13: the practice range is set on the practice screen; a goal with Raise and no end point gives an open "Aim above" line.
- Q14: keep "small" and "large" with a one-line explanation; the first release uses two words, "heed" and "who'd".
- Q15: keep the audio examples (generated tone; comparison voices only from licensed LibriSpeech and VCTK clips).
- Q16: the Practice tab's "Soon" label is removed when practice ships.
- Q17: time and length labels stay as placeholders, adjusted after the pilot.
All seventeen questions are now answered. Live practice (M4c) is approved for build with these answers and without live resonance. The perception estimate (M3c) is built after the round 2 revision (wording B, in-app evidence page, quantified cues) is shown to the owner.

## Round 2 (2026-12-17): perception estimate and live practice revised

Sources in `mockups/`; critique and accessibility pass in `m3c-m4c-self-critique.md` (round 2 section). PNGs re-rendered in `png/`. Still no app code and nothing published outside the repository.

### What changed
1. **Wording B everywhere**: "May be heard as masculine / May lean masculine / Could be heard either way / May lean feminine / May be heard as feminine". Scale labels, cue-effect words and the scale ends use masculine/feminine too. The middle-band note (a mixed estimate is not evidence of an androgynous sound) stays. Alternative A is removed, including from `perception-bands`, now a single-column spec. "Labelled female / labelled male" in the evidence tables stays: those are dataset labels, not the estimate's words.
2. **Invitation first**: unchanged (`perception-result?s=invite`).
3. **Evidence page inside the app**: new `perception-evidence` with the locked results' tables as plain numbers and no outbound links (the GitHub links and the "read what was registered" button are gone from `perception-why`, which now links only to the in-app page): per-band counts of the 1,254 held-out voices; the 10-step calibration table; AUC and calibration error by corpus; EARS (AUC, calibration error against the 0.10 limit, per-band counts); Speech Accent Archive (by first language and by median pitch, where it is weakest); LibriTTS-P agreement with listeners (0.83 overall, 0.11 within female-labelled, 0.41 within male-labelled); the re-runs of published listening studies; the voice-quality measures (tested, not used by this model version); PTMV as "group totals exist, not published"; and what is not done (a new-listener study). Source file names appear as plain text. Correction: the old page said the listening-study re-runs were "not run yet"; `test4_perception.txt` shows they were scored, so the page now reports them (direction only, no pass or fail).
4. **Cues quantified** (`perception-why`): each of the seven core cues has its plain explanation, its value in the sample recording, its likely range (a bar with this recording marked), the direction of pull, and its effect in this recording: pitch median (Hz), upper pitch range p90 (Hz), pitch variation (st), resonance (%), vowel brightness (normalised F2), "s" brightness (kHz), vowel spread. Each cue also shows its noise band from the repeatability test (`docs/research/cue-repeatability-results.md`): pitch 3.8 st and resonance 7.6 % (no badge); upper pitch ±6.8 st, pitch variation ±2.6 st, vowel brightness ±0.11 (about 11 %), "s" brightness ×/÷ 1.24 (about 1,200 Hz) and vowel spread ±0.14, each with the **Experimental** badge because all five failed the registered criterion (`?exp=none` draws the page without badges). The badge also shows in the Result card's cue rows. New state **cue not measured in this recording** (`perception-why?m=1`, `perception-result?m=1`): vowel spread shows "Not measured in this recording" with a one-line reason, the estimate still shows, and the Result card says so in one line.
5. **Live resonance removed** from Practice (the "Later" tile), live pitch (the "later" tile) and every drill step (the tile, "Not measured" fact and "nothing measures it live" wording). The drills still ask for a resonance change and let you compare by ear.
6. **Applied from the owner's part-2 answers**: Q3 as drawn; Q12 as drawn (attempts never saved); Q13 as drawn; Q14 the resonance drill uses only "heed" and "who'd", with one line explaining small and large; Q15 and Q17 as drawn; Q16 the "Soon" label is removed when Practice ships (drawn that way).

### How the numbers on `perception-why` were made
- Likely ranges are the middle 90 % of the reference voices **as the frozen model describes them** (`bench/m3/m3_model.json`: one Gaussian per class, male and female weighted equally), converted to the unit shown. They are not raw histograms.
- Pull direction is the sign of the class difference: higher pitch, upper pitch, resonance, vowel brightness, "s" brightness and (weakly) vowel spread lean feminine. Pitch variation has no steady direction on its own (the two classes overlap and differ mainly in spread).
- Values in the example recording are illustrative, matching the Result tiles (193 Hz, highest 10% above 263 Hz, resonance 0.99 = 99 %). The old card said 252 Hz for upper pitch; it now says 263 Hz to agree with the tile.

### Still open
- **Question 3 (hiding)**: answered by the owner as drawn; nothing open.
- **Question 12 (drill attempts)**: answered by the owner as drawn; nothing open.
- **Questions 13 to 17**: answered; nothing open.

For the owner in this round: look at the revised perception screens (`perception-result`, `perception-why`, `perception-evidence`, `perception-bands`). Two things in them are my choices and not decisions: resonance written as a percentage on `perception-why` while the Result tile still reads 0.99; and the evidence tables showing model scores for the reference voices (not for a person's recording).

### Round 2 owner answer (owner, 2026-12-18, verbatim)
> Yes

Given in reply to the round 2 revision and the two choices flagged at its end. Reading (lead):
- The round-2 perception screens (`perception-result`, `perception-why`, `perception-evidence`, `perception-bands`, `perception-settings`) are approved for build as drawn.
- Resonance is shown as a percentage of the reference (for example "99 %" instead of "0.99 scale") everywhere, including the Result tile. Stored data stays unchanged.
- Model scores appear only for reference voices on the evidence page, never for the user's own recording.

### M3c build notes (2026-12-18)
Built to the round-2 mockups with these deviations, all from the owner's later rule "Don't use too many words. Use visual cues." (`guidelines.md`) or from the data:
- Result card: headline of 2 to 4 words ("May sound masculine", "May lean masculine", "Could be either", "May lean feminine", "May sound feminine"); the subtitle sentence, the "Still being tested" box and the "never changes your goal" line are cut to one small line ("An estimate of how it may sound. Not your gender.") and an Experimental tag; cue rows are icon, name, value, pull bar and arrow with the words in the accessible name; missing cues are one line.
- Invitation: one line ("Optional model estimate. Off any time.") and the buttons Show / Not now / Never.
- Cues page: each cue is name, value, range bar with marker, Experimental tag and pull arrow; the explanation, noise band, range and effect words are behind "Details". The limit sentence and the "still being tested" sentence appear once, at the top; the noise-band and Experimental meanings are said once above the list. Limits are short bullets.
- Evidence page: tables with small share bars; prose cut to table titles and source file names.
- Too short / too noisy: the pitch and resonance tiles stay drawn (the mockup hid them; that belongs to M1b).
- Less certain: lists up to two cues that are unusual for both classes (|z| > 2); the "pitch with resonance" combination row is not built.
- Settings: switch and a link to the cues page; the separate "Shown on results" row is dropped.
- Resonance now reads as a percentage everywhere (tiles, compare, history, progress, map, inspector, near voices, targets as percent); stored data is unchanged.
- Cue effect words use the leave-one-out log-likelihood ratio: under 0.5 little or none, under 2 a little, under 5 some, else a lot.
- Result card line changed (lead decision): "An estimate of how it may sound. Not your gender." It keeps the plan's limit (docs/plan.md M3c: it can't determine your gender) visible next to the result in one short line; the longer sentence stays on the cues page.
