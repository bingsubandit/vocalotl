# Pre-registration v2 (M1 estimator choice; written 2026-12-12 before any v2 data was processed)

Nothing in this file was computed on the v2 test sets: no audio, truth, features or estimates exist for them at this commit.

## Fresh test data
- Synthetic: manifest `bench/vtlgen/manifest_v2.json` (seed 7129009, 120 JD3 speakers, 20 per tract-length bin, 5 F0 bands, 4 tokens per vowel and utterance),
  sha256 of the manifest `b4ff7f5d9a651bd9192e8860b227a2eb7ea646f1211ec1e7eb919443131e244f`, canonical hash in `bench/vtlgen/MANIFEST_V2.sha256`
  (4ed9acc7...3d93d). Generator, truth and features are the frozen ones (`FROZEN.json` check passes). All ten vowels are scored (no vowel-specific parameter exists in M1 v2).
- Real: `bench/real/test_list_v2.json` (seed 20261213): 30 LibriSpeech test-other speakers (MAIN real arm) and 10 VCTK speakers (5 F, 5 M; small arm, CIs are reported as they come out),
  MFA alignment, mic1, DAP order 10, WORLD variants on the first 12 sentences.
- Frozen dev fit: `bench/m1v2_frozen_params.json` sha256 `447f2ee22858f4c58b80a62337605de75a11da6556ea9dcf175f51b8e00eea5b` (norms per config on all 60 dev speakers and on the 72 M0 spike speakers, weight model, dev centring means,
  length coefficient a = -0.836, inflation factors). Dev tables: `bench/DEV_M1V2.md`. Scoring script: `bench/run_m1v2_test.py` (committed here, run once).

## Truth references (lead decision)
Primary s_true = median over formants and vowels of log(F_true / F_ref) (split-half reliability on dev truth 0.990 >= 0.95). Sensitivity: Huber (0.964) and a·log tract length.
All final results are reported under all three; if a conclusion depends on the choice this is said.

## Selection (made on dev only; this is the choice being registered)
Criterion 1 (lead, revised twice; the first version, "real within-sex ICC at least that of fixed 5500", was too strict: it would reject any adaptive ceiling because the argmin flips
between halves, and accuracy against known truth must come first, since a consistent but biased estimator cannot measure a user's resonance):
real-voice consistency is a non-inferiority requirement relative to the fixed-5500 all-vowel baseline, on the 132 real dev speakers:
 (i) the paired speaker-bootstrap 95% CI of (pooled within-corpus-and-sex ICC of the variant) - (that of fixed 5500) includes 0;
 (ii) the paired speaker-bootstrap 95% CI of SDC(variant) - SDC(fixed 5500) has an upper bound of at most +1.0 percentage point.
SDC = 1.96 sqrt(2) SEM with SEM = sd(sA - sB) / 2 from the two sentence halves (Spearman-Brown to the double-length, Rainbow-length reading), reported as exp(SDC) - 1.
Why (ii) is relative and not the absolute 2.5% first proposed (half the +5% mean 10-week training effect, docs/research/resonance-trainability.md): the absolute value is set by how much speech
one reading contains, not by the estimator; it fails for every method on dev, the baseline included (fixed 5500: 3.26%). Why 1.0 pp: the recording needed for a given detectable change scales as SDC^2,
so +1 pp at about 3.3% costs about 1.6 times the recording length. Among qualifiers: lowest synthetic dev RMSE (median reference, 5-fold CV by speaker), slope as tie-break.
Computed (dev; `bench/m1v2_sdc_ci.py`, `bench/DEV_M1V2.md`):
| variant | ICC diff CI includes 0 | dSDC pp [95% CI] | qualifies | dev RMSE / slope / coverage |
|---|---|---|---|---|
| (a) all, m0avg | yes | +0.02 [-0.58, 0.63] | yes | 0.034 / 0.89 / 0.72 |
| (a) all, m0fit | yes | +0.34 [-0.28, 0.95] | yes | 0.036 / 0.89 / 0.74 |
| (b) drop, m0avg | yes | +0.54 [-0.19, 1.31] | no | 0.019 / 0.95 / 0.65 |
| (d) F3-only, m0avg | yes | +0.62 [-0.17, 1.49] | no | 0.022 / 0.92 / 0.68 |
| (c) weights, m0avg | yes | +0.36 [-0.40, 1.13] | no | 0.031 / 0.90 / 0.85 |
| (b) drop, m0fit | yes | +1.27 [0.45, 2.13] | no | |
| fixed ceilings (any treatment), Escudero | fixed: yes, Escudero: no | | fixed qualify | RMSE 0.087 to 0.100 (slopes 0.07 to 0.23) |
**PRIMARY: (a) all vowels + M0 averaged ceiling (m0avg: weights proportional to exp(-(N/2) log sigma^2(c)) over the M0 grid, N = tokens, no tuned temperature).
RUNNER-UP: (a) all vowels + M0 fit argmin (m0fit).** The expected choice (b) m0avg fails (ii) by 0.31 pp at the upper bound. Secondary comparisons reported: (c) weights + m0avg (best interval
coverage, 0.85), (b) drop + m0avg, (d) F3-only + m0avg. Baselines: fixed 5500, fixed 5000, Escudero (all vowels). m0avg weights collapse onto one ceiling for most units (effective number of ceilings median 1.02 to 1.10); this is reported again on test.
Note for the reader: on dev the primary has the lowest RMSE among qualifiers but not overall; the close-vowel treatments (b), (d) are 40 to 45% more accurate and non-qualifying only on repeatability.

## Interval calibration
Token-bootstrap intervals (100 resamples, whole method re-run) undercover (dev CV coverage 0.65 to 0.74 for the m0 variants). One inflation factor per method (stored in the frozen file): interval
[s - k(s - lo), s + k(hi - s)], k the smallest value giving 0.95 dev CV coverage (median reference): primary 1.95, runner-up 1.95, (c) wt m0avg 1.70, (b) m0avg 2.05, (d) m0avg 2.25, fixed 5500 4.2.
Test v2 coverage is reported with and without it.

## Measured product quantity (not a pass/fail criterion)
Absolute SDC of the chosen method on test v2, for one Rainbow-length reading (the whole recording of a speaker, halves A/B) and projected for two readings (SDC/sqrt 2 in log s), per real arm.
Number of tokens per speaker is reported with it (Rainbow Passage: 104 ten-vowel tokens). Dev (pooled, primary): 3.28% for one reading (Libri 2.79%).

## Expectations (stated before scoring)
1. Synthetic test v2, primary: slope 0.80 to 0.95 (dev CV 0.89 [0.84, 0.93]), RMSE 0.030 to 0.050 (dev 0.034); runner-up the same within 0.005. Fixed 5500 slope below 0.4, RMSE above 0.08; Escudero
   ICC (retest) below 0.5. Ranking by RMSE: m0avg <= m0fit < Escudero < fixed. The three references agree to within 0.03 in slope.
2. Raw token-bootstrap coverage of the primary 0.60 to 0.80; inflated 0.90 to 0.97 (dev 0.95 by construction).
3. Real, LibriSpeech test-other (main): within-sex ICC of the primary 0.85 or higher, not distinguishable from fixed 5500 (CIs overlap); VCTK (10 speakers): wide CIs, no claim.
   Split-half median disagreement of the primary below 2%.
4. SDC of the primary for one reading, LibriSpeech test-other: 2.3 to 3.5%; for two readings about 0.71 of that. Test-other is noisier than the dev LibriSpeech, so the upper half of this range is more likely.
5. WORLD warps (real v2 voices, ratio of s_hat to the original, ideal = alpha): primary and runner-up within 2% of alpha for all four warps (dev-era M0 fit: 0.913, 0.964, 1.054, 1.104 for 0.90, 0.95, 1.05, 1.10);
   fixed 5500 compressed (0.93 to 0.97 for 0.90). F0 x0.70 and x1.40: ratio within 3% of 1 for every method.
6. The averaged ceiling collapses (effective ceilings below 1.1) for at least half of the test units.
