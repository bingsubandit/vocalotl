# Results: does the reading text shift the measures? (2026-12-18)

Scored once, as pre-registered in `prereg-passage-shift.md` (commit ed43a46, before any subset was measured). Scripts and steps: `bench/passages/README.md`. Data: VCTK 0.92 mic1, dev folds only (no test-fold, EARS or SAA speaker). Pipeline: `vocalotl-cues` at ed43a46 (`--scale-method 2`), 3,362 utterances of 105 speakers, 3,220 ok (142 failed lines, almost all "no vowel token long enough"), 247 min of audio.

Each speaker read the app's Rainbow text (`rainbow_app`, median 34 s) and three other texts in the same session: the next Rainbow paragraphs (`rainbow_rest`, 37 s), "Please call Stella" (25 s) and newspaper sentences (`news`, 45 s). d = other text minus Rainbow, per speaker.

## Primary: progress claims across texts

Simulated false-claim rate of comparing two sessions of different texts when nothing changed (criterion: at most 5% for both pitch and resonance; same-text reference 2.5% and 3.1%).

| text vs Rainbow | n | pitch shift, st [95% CI] | pitch rate | resonance shift, % [95% CI] | resonance rate [95% CI] | comparable |
|---|---|---|---|---|---|---|
| rainbow_rest | 97 | -0.22 [-0.29, -0.15] | 2.9% | -2.2 [-2.5, -1.8] | **9.4%** [7.8, 11.2] | no |
| stella | 94 | +0.28 [+0.19, +0.37] | 3.2% | -0.9 [-1.2, -0.5] | **6.2%** [5.3, 7.4] | no |
| news | 97 | +0.34 [+0.24, +0.44] | 3.5% | -0.4 [-0.8, -0.1] | **5.9%** [5.0, 7.1] | no |

(Resonance shift = 100 × mean d of ln scale; SD of d 1.8 points for all three.)

- **Pitch passes** for every text: shifts of a third of a semitone, far under the 3.8 st threshold; no speaker exceeded it.
- **Resonance fails** for every text. No single speaker's difference exceeded 7.6% (0 to 1%), but added to cross-session noise the text difference raises false claims above 5%. Rainbow's own continuation is the worst: its vowels read 2.2% lower.
- Exploratory, not registered, same data: removing each text's mean offset leaves 5.5-5.8%. A per-passage offset alone does not get resonance under 5%.
- The rate is conservative: d also holds within-session sampling noise, which the cross-session SEM already counts. A same-text control would separate the two; VCTK has none (EARS repeats Rainbow but is locked).

## Secondary: reference comparison and the 7 M3 cues

Mean d and SD of d in units of the within-sex SD of the cue on `rainbow_app` (negligible under 0.2, small 0.2-0.5, large 0.5 or more).

| cue | rainbow_rest mean / SD | stella mean / SD | news mean / SD |
|---|---|---|---|
| f0_med | -0.10 / 0.15 | +0.13 / 0.20 | +0.15 / 0.23 |
| f0_p90 | -0.05 / 0.28 | +0.09 / 0.30 | +0.17 / 0.32 |
| f0_sd | -0.07 / 0.76 | +0.07 / 1.04 | +0.22 / 1.00 |
| ln_s | **-0.48** / 0.39 | -0.19 / 0.40 | -0.10 / 0.41 |
| f2n | -0.29 / 0.77 | -0.04 / 0.70 | +0.05 / 0.70 |
| ln_speak (/s/ peak) | +0.28 / 0.58 | +0.39 / 0.66 | +0.35 / 0.64 |
| vdisp | +0.14 / 1.19 | **+0.67** / 1.01 | **-0.55** / 1.27 |

Registered rule: every text has a cue with SD of d of 0.5 or more, so the recommendation is a **passage-specific reference, or comparison within the same passage only**. The pitch cues are the stable ones (SD 0.15-0.32). The SDs of f0_sd, f2n and vdisp near 1 also reflect how noisy these cues are on 25-45 s of speech (vdisp could not be computed for 29 of 105 speakers): they are noisy within one text too, which this design cannot separate.

The /s/ peak reads 0.3-0.4 SD higher in every other text than in Rainbow (Rainbow has 9 /s/ tokens; the others more), and resonance is lower. So the M3 estimate would drift with the text unless the model or its reference sees the same text.

## Expectations against outcome

Pitch within 1 st and under 5%: as expected. Resonance shift under 3%: as expected, but the rate failed for all three, including `rainbow_rest`, which I expected to pass. f2n and vdisp shift most: vdisp yes (large for stella and news), f2n only small. The /s/ peak was expected negligible and is small to medium.

## Recommendation

1. **Progress compares only sessions of the same passage.** Add the passage to the comparison key next to the microphone (`change.ts` `setupOf`, shown as "Not compared · Different text"). Not shipped: proposed with the mockups (`docs/design/passages-review-1.md`). Pitch alone would pass, but one rule for both measures is simpler and the claims are made together.
2. **No per-passage offsets** for now: they do not bring resonance under the criterion (exploratory) and would need their own registered test.
3. **Map and M3** stay as they are for Rainbow. For a new passage, show the reference comparison and the perception estimate only with a note that the text differs from the one the evidence was gathered on, or hide them for that passage until a passage-specific check exists. Ask the owner (review question 3).
4. To revisit: record the same speakers reading two passages in each of two sessions (the pilot can do this), which separates text from session noise.

## Aligner on new text (real recordings)

Each speaker's sentences joined into one take (0.3 s gaps), robust decoder, app definitions (words found at least 80%, garbage at most 25%):

| text | aligned to | n | words found, median (min) | garbage, median (max) | pass the gate |
|---|---|---|---|---|---|
| Rainbow (app text) | its own graph | 104 | 99.0% (90.8) | 0.1% (2.8) | 104 |
| Rainbow continuation (new text) | own | 105 | 98.0% (88.0) | 0.4% (3.3) | 105 |
| Stella (new text) | own | 105 | 98.6% (89.9) | 0.4% (4.6) | 105 |
| each of the three | a wrong passage | 314 | 40-48% (min 10%) | 37-45% (max 53%) | 0 |

No retraining was needed. A wrong passage never passes the existing gate, so a mismatch between the chosen and the read text is caught.
