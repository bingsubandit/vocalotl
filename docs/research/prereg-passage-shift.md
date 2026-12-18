# Pre-registration: does the reading text shift the measures? (passages track, 2026-12-18)

Written and committed before any measure of the subsets below was computed. Purpose: decide whether a session read from another passage can be compared with a Rainbow session (progress claims, `app/src/lib/change.ts`), and whether the reference comparison and the M3 cues need per-passage handling.

## Data (development only)

- **VCTK 0.92, mic1, dev folds 0-4 of `data/splits/m3_speakers.json`** (the 4 VCTK test-fold speakers are not used; p315 has no text). Same speaker, same studio, same session, different texts.
- Not used: EARS and the Speech Accent Archive (whole locked M3 test sets), PTMV (private, descriptive only), Common Voice and LibriSpeech (no Rainbow reading).
- Texts per speaker (VCTK reads them sentence by sentence; utterance numbers are the same for every speaker):
  - `rainbow_app`: 006-011, exactly the app's `rainbow.txt` (98 words). The baseline.
  - `stella`: 001-005, "Please call Stella" (69 words, about 20 s: shorter than a check-in).
  - `rainbow_rest`: 012-018, the next Rainbow paragraphs (100 words): other words, same style.
  - `news`: newspaper sentences from 025 upward, in order, until at least 98 words (different sentences for each speaker).
- A speaker enters a pair only if both texts have at least 80% of their words in available utterances and both pooled lines are ok.

## Measurement

`vocalotl-cues` (the app's aligner and dsp, `--scale-method 2`, fuse), one pooled line per speaker and text (utterances joined as the pipeline does for speaker lines). Cues: pitch `f0g_median_st_re100`; resonance `ln scale`; the 7 M3 cues as `bench/m3/features.py` builds them (f0_med, f0_p90, f0_sd, ln_s, f2n, ln_speak, vdisp).

Per speaker and text X: d = X - rainbow_app.

## Primary criterion: progress claims across passages

The app calls a change reliable when it exceeds the cross-session SDC: pitch 3.8 st, resonance 7.6% (ln 1.076). Cross-session noise on dev was SEM = SDC_dev / (1.96 sqrt 2): pitch 3.32 / 2.772 = 1.20 st, fuse ln(1.0688) / 2.772 = 0.0240.

Simulated false-claim rate of a cross-passage comparison with no real change: mean over speakers of P(|e + d_i| > T), e ~ N(0, sqrt(2) SEM). Same-passage reference value (d = 0): pitch 2.5%, fuse 3.1%.

**Comparable** for progress claims (text X against Rainbow): the rate is at most 5% for both pitch and resonance. This is conservative: d_i also holds within-session sampling noise. Reported with a 95% bootstrap interval over speakers (2000 resamples, seed 1); the decision uses the point value.

## Secondary: reference comparison and the M3 cues

Per cue: mean d with a 95% bootstrap interval, SD of d, and both divided by the within-sex SD of the cue on `rainbow_app` (pooled F and M).
- |mean d| < 0.2 SD: negligible; 0.2 to 0.5: small; at least 0.5: large.
- Recommendation per text: all 7 negligible: shared reference. A non-negligible mean but SD of d under 0.5: a per-passage offset (one constant per cue). SD of d at least 0.5 for any cue: a passage-specific reference, or compare within the same passage only.

## Expectations (before scoring)

- Pitch: Stella and news within 1 st of Rainbow on average; false-claim rate under 5%.
- Resonance: vowel mix differs, but fuse normalises per vowel, so mean shift under 3%; the rate could pass for `rainbow_rest` and fail for `stella` (short).
- `f2n` and `vdisp` depend on which vowels occur: expected to shift most (small to large). `ln_speak` (the /s/ peak): Stella has many /s/, expected negligible.

## Limits

VCTK is read sentence by sentence in a studio, not a continuous passage on a phone; Stella is about a third of a check-in's length; the comparison is within one session. A pass here supports cross-passage claims on comparable recordings; it does not replace a check on app recordings.
