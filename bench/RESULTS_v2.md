# Results v2 (scored once, 2026-12-12, after PREREGISTRATION_v2.md commit e713b62; raw numbers in `test_results_v2.json`, log `test_scoring_v2.log`)

Data: synthetic seed 7129009 (bench-gen run 48918629357, 120 speakers x 5 F0 bands, all ten vowels); real list v2 (bench-real run 48918631590): 30 LibriSpeech test-other (MAIN arm,
median 181 tokens per speaker) and 10 VCTK (small arm, median 64 tokens). Parameters frozen on dev (`m1v2_frozen_params.json`). Primary = all vowels + m0avg, runner-up = all vowels + m0fit.
95% speaker-bootstrap CIs in brackets. Slope ideal 1; reference = median-of-ratios s_true unless stated.

## Synthetic test v2

| method                                                                                                                                      | slope            | RMSE                | coverage raw     | coverage inflated (k)   | retest ICC | slope Huber / length ref | RMSE Huber / length ref |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- | ------------------- | ---------------- | ----------------------- | ---------- | ------------------------ | ----------------------- |
| PRIMARY all, m0avg                                                                                                                          | 0.92 [0.88,0.96] | 0.037 [0.034,0.040] | 0.69 [0.64,0.74] | 0.94 [0.91,0.96] (1.95) | 0.94       | 0.91 / 0.94              | 0.038 / 0.035           |
| RUNNER-UP all, m0fit                                                                                                                        | 0.91 [0.87,0.96] | 0.038 [0.035,0.041] | 0.72 [0.67,0.76] | 0.94 [0.91,0.96] (1.95) | 0.91       | 0.91 / 0.93              | 0.039 / 0.037           |
| (c) weights, m0avg                                                                                                                          | 0.96 [0.93,0.99] | 0.029 [0.027,0.030] | 0.81 [0.78,0.85] | 0.95 [0.93,0.97] (1.70) | 0.94       | 0.96 / 0.98              | 0.029 / 0.027           |
| (b) drop close, m0avg                                                                                                                       | 0.98 [0.96,1.00] | 0.019 [0.018,0.021] | 0.71 [0.67,0.75] | 0.93 [0.91,0.95] (2.05) | 0.98       | 0.98 / 1.00              | 0.020 / 0.018           |
| (d) F3 for close, m0avg                                                                                                                     | 0.96 [0.93,0.99] | 0.022 [0.021,0.023] | 0.71 [0.67,0.75] | 0.95 [0.93,0.97] (2.25) | 0.98       | 0.95 / 0.98              | 0.023 / 0.020           |
| fixed 5500                                                                                                                                  | 0.11 [0.04,0.19] | 0.098 [0.088,0.109] | 0.25 [0.20,0.31] | 0.94 [0.91,0.96] (4.2)  | 0.87       | 0.11 / 0.11              | 0.099 / 0.098           |
| fixed 5000                                                                                                                                  | 0.37 [0.31,0.43] | 0.076 [0.067,0.084] | 0.37 [0.32,0.43] | 0.95 [0.93,0.97] (3.0)  | 0.88       | 0.36 / 0.37              | 0.077 / 0.075           |
| Escudero                                                                                                                                    | 0.36 [0.26,0.46] | 0.123 [0.111,0.135] | 0.69 [0.64,0.73] | 0.93 [0.90,0.95] (1.9)  | 0.38       | 0.35 / 0.37              | 0.12 / 0.12             |
| Conclusions do not depend on the reference (slopes within 0.03). F0 slope (ideal 0): primary 0.038, (c) 0.009, (b) 0.021, fixed 5500 0.019. |

## Real test v2 (consistency; within-sex ICC of sentence halves, split-half disagreement, SDC)

SDC = 1.96 sqrt(2) SEM, SEM = sd(sA - sB)/2, one reading = the whole recording (Libri median 181 tokens, VCTK 64; Rainbow Passage 104), two readings = SDC/sqrt 2.

| method                                                                                                                                                              | Libri ICC        | Libri halves | Libri SDC 1 reading [CI] / 2 readings | VCTK ICC          | VCTK SDC 1 / 2 |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- | ------------ | ------------------------------------- | ----------------- | -------------- |
| PRIMARY m0avg                                                                                                                                                       | 0.96 [0.90,0.98] | 1.46%        | 3.01% [2.23,3.66] / 2.12%             | 0.79 [0.34,0.94]  | 2.98% / 2.10%  |
| RUNNER-UP m0fit                                                                                                                                                     | 0.96 [0.89,0.98] | 1.73%        | 3.23% [2.49,3.83] / 2.27%             | 0.74 [0.24,0.89]  | 3.77% / 2.65%  |
| (c) weights m0avg                                                                                                                                                   | 0.95 [0.89,0.98] | 1.34%        | 3.33% [2.34,4.09] / 2.34%             | 0.58 [0.13,0.75]  | 3.90% / 2.74%  |
| (b) drop m0avg                                                                                                                                                      | 0.94 [0.86,0.97] | 1.77%        | 3.92% [2.76,4.90] / 2.76%             | 0.70 [0.22,0.84]  | 3.80% / 2.67%  |
| (d) F3 m0avg                                                                                                                                                        | 0.95 [0.88,0.97] | 1.72%        | 3.46% [2.49,4.28] / 2.43%             | 0.72 [0.22,0.87]  | 3.45% / 2.43%  |
| fixed 5500                                                                                                                                                          | 0.94 [0.86,0.97] | 1.51%        | 3.57% [2.45,4.50] / 2.51%             | 0.82 [0.36,0.93]  | 2.56% / 1.80%  |
| fixed 5000                                                                                                                                                          | 0.92 [0.83,0.96] | 2.00%        | 4.17% / 2.93%                         | 0.77 [0.04,0.92]  | 2.92% / 2.05%  |
| Escudero                                                                                                                                                            | 0.85 [0.60,0.96] | 1.25%        | 5.97% / 4.19%                         | 0.66 [-0.02,0.93] | 4.55% / 3.20%  |
| The VCTK arm (10 speakers) has CIs too wide to separate any methods. Absolute SDC of the primary: about 3.0% for one reading and 2.1% for two readings (both arms). |

## WORLD checks (real v2 voices, first 12 sentences; ratio of s_hat to original [CI]; ideal = alpha for warps, 1 for F0 shifts; LibriSpeech arm)

| method                                                                                                                           | warp 0.90           | 0.95                | 1.05                | 1.10                | F0 x0.70 | F0 x1.40 |
| -------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ------------------- | ------------------- | ------------------- | -------- | -------- |
| PRIMARY                                                                                                                          | 0.913 [0.904,0.921] | 0.961 [0.956,0.966] | 1.049 [1.044,1.053] | 1.099 [1.093,1.103] | 1.008    | 0.999    |
| RUNNER-UP                                                                                                                        | 0.913               | 0.960               | 1.050               | 1.098               | 1.009    | 1.002    |
| (c)                                                                                                                              | 0.915               | 0.964               | 1.052               | 1.097               | 1.006    | 1.001    |
| (b)                                                                                                                              | 0.910               | 0.964               | 1.048               | 1.100               | 1.004    | 1.002    |
| fixed 5500                                                                                                                       | 0.955 [0.937,0.976] | 0.979               | 1.023               | 1.043               | 1.004    | 1.001    |
| fixed 5000                                                                                                                       | 0.958               | 0.986               | 1.017               | 1.032               | 1.002    | 1.002    |
| Escudero                                                                                                                         | 0.919               | 0.968               | 1.049               | 1.081               | 1.005    | 0.994    |
| VCTK arm: same pattern (primary 0.908 / 0.962 / 1.045 / 1.093; fixed 5500 0.938 / 0.975 / 1.038 / 1.072); full list in the JSON. |

## Pre-registered expectations (PREREGISTRATION_v2.md) against the outcome

1. Held: primary slope 0.92 (0.80 to 0.95), RMSE 0.037 (0.030 to 0.050), runner-up within 0.005; fixed 5500 slope 0.11 and RMSE 0.098; Escudero ICC 0.38; references agree. NOT held: the ranking
   "m0avg <= m0fit < Escudero < fixed": Escudero (RMSE 0.123) is worse than both fixed ceilings (0.076, 0.098).
2. Held: raw coverage 0.69, inflated 0.94 (CI [0.91,0.96] includes 0.95). The inflation transfers; the (b) and Escudero rows are 0.93.
3. Held: Libri within-sex ICC 0.96, indistinguishable from fixed 5500 (0.94); halves 1.46% (< 2%).
4. Held: Libri SDC 3.01% (2.3 to 3.5), two readings 2.12% (0.70 of one).
5. Held: primary and runner-up within 1.4% of alpha for every warp (worst 0.913 for 0.90), fixed 5500 compressed (0.955); F0 shifts within 1.0% (all methods within 1.8%).
6. Not measured: the effective number of ceilings was not recorded in the scoring script, so the collapse expectation is untested on v2 (dev: median 1.02 to 1.10).

## Reading

- The selection rule picked all vowels + averaged ceiling. It is 2.7x to 4.2x more accurate than any fixed ceiling and Escudero, and as repeatable as fixed 5500 (Libri ICC 0.96 vs 0.94, SDC 3.0% vs 3.6%).
- On the test, dropping close vowels (b) is the most accurate (RMSE 0.019, slope 0.98, half the primary's error), as on dev, and it is less repeatable (Libri SDC 3.92% vs 3.01%, CI overlapping); these are the two quantities the prereg traded.
  Weighted (c) lies between (RMSE 0.029) and has the best raw coverage (0.81). Which trade the app wants is the lead's decision; the preregistered choice stays primary.
- Real consistency carries no sign of the dev-fit optimism: Libri ICC 0.94 to 0.96 for all m0 variants.

## Deviations and limits

Real norms and the weight model are dev fits (M0 spike speakers, synthetic dev). The synthetic SDC row in the JSON uses synthetic halves of one unit. VCTK v2 has 10 speakers. Truth is closed-glottis. Effective ceilings not recorded (expectation 6).
