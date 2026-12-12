# Diagnostic ladder (dev speakers only, 2026-12-12; code `bench/diag/`, raw output `bench/diag/*.txt`)
24 dev speakers (4 per tract-length bin), 2 tokens per vowel, DAP order 10 unless stated. Nothing was run on test data. Norms refitted per rung on these units.
Reference `s_true` = Huber aggregate of the log(F/F_ref) of the truth formants (see R0 for why); the scored `s_true` of RESULTS.md is the plain mean.

## R0: truth formants into the scale model (60 dev speakers)
- With the plain-mean `s_true` of the scored benchmark: slope 0.78, corr 0.88, RMSE 0.048. Split-half reliability of that `s_true` over vowels is 0.70 (Spearman-Brown). It is
  noisy because a plain mean over F1..F3 x 10 vowels is dominated by outlier formants (speaker-vowel articulation deviations, close-vowel F3).
- With the Huber `s_true`: R0 slope 0.999, corr 1.000, RMSE 0.002. Huber `s_true` vs log tract length: corr -0.994, slope -0.84 (formants scale as L^-0.84, area fixed). Truth, labelling and norms are fine; the definition of `s_true` was the problem.
- Spread of `s_true` within a bin: sd 0.04 to 0.07 (plain mean); sd across all dev speakers 0.10 (Huber 0.09). The plain-mean noise (sd 0.05) attenuates every slope in RESULTS.md by about x0.75 and adds about 0.05 to every RMSE.
  Consequence: the RESULTS.md slopes (0.0 to 0.7) are understated, the ranking is affected too.
- Non-uniform scaling (log kp/ko) explains almost nothing of `s_true` (coef -0.15, R2 0.727 vs 0.722 with log L only).

## Ladder (slope of log s_hat on Huber `s_true`; RMSE; n units = speakers x bands; DAP 10; slope with plain-mean `s_true` in `bench/diag/ladder_dap10.txt`)
| rung | fixed 5000 | M0 fit | A | n |
|---|---|---|---|---|
| R1 steady vowels, flat 110 Hz, modal, clean | 0.73 / 0.045 | 0.99 / 0.019 | 0.90 / 0.014 | 24 |
| R2 + F0 bands (flat) | 0.63 / 0.054 | 1.00 / 0.025 | 0.89 / 0.020 | 120 |
| R3 + F0 contour, voice quality, pressure, aspiration | 0.59 / 0.068 | 1.00 / 0.019 | 0.72 / 0.084 | 120 |
| R4a + consonant contexts, velum | 0.50 / 0.069 | 0.93 / 0.029 | 0.67 / 0.089 | 120 |
| R4 + channel (full generator) | 0.35 / 0.075 | 0.86 / 0.040 | 0.45 / 0.120 | 120 |
Per F0 band slope (bands 100-150 .. 300-350), R2 to R4: fixed 5000 falls from 0.76/0.78/0.58/0.65/0.39 (R2) to 0.34/0.37/0.44/0.31/0.31 (R4); M0 fit 0.97..1.09 (R2), 0.88/0.95/0.79/0.84/0.86 (R4);
A at R3 0.91/0.92/0.61/0.89/0.28, at R4 0.09/0.80/0.55/0.44/0.37.
Bias by tract-length bin 0..5 (R4): fixed 5000 -0.08 -0.04 -0.03 -0.01 +0.05 +0.11 (the fixed ceiling over-reads long tracts); M0 fit -0.02 0.00 -0.01 +0.01 +0.01 +0.02.

## Where the slope collapses and why
- Fixed 5000 is compressed already at R1 (0.73) and keeps decaying to 0.35: its bias grows with tract length (+0.11 in the longest bin), the predicted consistent bias of a fixed ceiling.
- M0 fit holds about 1.0 up to R3, drops to 0.93 with coarticulation and velum (R4a) and 0.86 with the channel (R4).
- A collapses at R3 (0.89 -> 0.72; 0.28 in the 300-350 Hz band) and again at R4 (0.45): its ceiling depends on s_hat, which F0 contour and voice quality (spurious or missing low poles) move; with several fixed points the iteration lands on the wrong one.
- Mechanism: the low F1/F2 of close vowels is lost. Share of tokens whose median frame is off the truth by more than 20% (DAP 10, 5000 Hz), F1 / F2: R1 short tracts open vowels 0.03/0.00, close 0.20/0.07, long-tract close 0.29/0.23;
  R4 open 0.30/0.01 (short), 0.31/0.10 (long); close 0.58/0.28 (short), 0.70/0.53 (long). Close vowels alone (i u o U) at R4: slope against s_true is negative for every method (-0.6 fixed 5000, -0.47 M0 fit, -0.26 A) with a bias
  that runs from -0.2/-0.36 (short) to +0.2 (long): close vowels carry no usable scale information at this order and F0. Open vowels alone (a E @ I O): fixed 5000 0.76, M0 fit 0.98, A 0.53, RMSE 0.045 / 0.020 / 0.111.

## Estimator variants (Huber `s_true`, slope / RMSE at R3 and R4; dev only)
| variant | R3 fixed 5000 | R3 M0 fit | R3 A | R4 fixed 5000 | R4 M0 fit | R4 A |
|---|---|---|---|---|---|---|
| DAP 10 (baseline) | 0.59 | 1.00 | 0.72 | 0.35 | 0.86 / 0.040 | 0.45 |
| DAP 12 | 0.18 | 0.72 | 0.02 | 0.01 | 0.77 / 0.076 | 0.07 |
| DAP 14 | 0.08 | 0.66 | 0.26 | 0.01 | 0.47 / 0.127 | -0.09 |
| LP 10 (autocorrelation) | 0.58 | 0.95 | 0.74 | 0.34 | 0.82 / 0.045 | 0.34 |
| LP 12 | 0.07 | 0.56 | 0.05 | -0.09 | 0.60 / 0.107 | 0.03 |
| LP 14 | 0.05 | 0.79 | 0.25 | 0.02 | 0.49 / 0.110 | -0.07 |
| DAP 10, poles with B/F <= 0.2 | 0.29 | 0.62 | 0.62 | 0.21 | 0.40 / 0.083 | 0.23 |
| DAP 10, poles with B/F <= 0.5 | 0.16 | 0.48 | -0.24 | -0.07 | 0.29 / 0.134 | -0.64 |
Higher orders and bandwidth-threshold pole picking all do worse (higher order spends poles on non-formant structure and loses the merged F1/F2 of close vowels). The best dev variant at the collapse rung R4 is DAP order 10 with the M0 "fit" ceiling (slope 0.86, RMSE 0.040). Exclusion of frames with F1 or F2 missing is built into the bandwidth variants (no substitution) and did not help. Per-vowel exclusion of close vowels was not tried as an estimator, only evaluated as a subset (above): open vowels alone give M0 fit 0.98.

## Findings and recommendations
1. Generator: no defect found. The ladder is smooth; the nuisances degrade estimators in the expected order. Keep it.
2. Truth/scoring: replace the plain-mean `s_true` by the Huber aggregate (same robust estimator as the scale model; validated by corr -0.994 with log tract length). This alone raises M0 fit from 0.69 to about 0.9 and removes about 0.05 of RMSE from every method. It is a scoring-definition change, so the test must be scored on NEW seeds (below).
3. Estimator: M0 fit with DAP order 10 is the only variant that tracks scale across the full generator (R4 0.86). A, in this form, is unstable (several fixed points) and should not be ported. Close vowels (i u o U e) lose F1/F2 and carry negative scale information: down-weight or drop them (open vowels alone: slope 0.98) before spending more effort on the ceiling rule; check this on dev with real alignments.
4. Reconcile with real voices: the real consistency checks (male/female 0.84-0.88, warp recovery) are compatible with a scale estimate that follows tract length when open vowels dominate; they cannot see the compression the synthetic ladder shows for fixed 5000.

## New seeds (drawn and committed now, not computed on)
`bench/real/test_list_v2.json`, seed 20261213: 10 VCTK speakers (only 23 unused VCTK speakers with mic2 remained, 5 F + 5 M drawn) and 30 LibriSpeech test-other speakers; synthetic test seed v2 = 7129009 (120 speakers, same design). Neither is to be touched until the estimator and scoring definition are frozen.
