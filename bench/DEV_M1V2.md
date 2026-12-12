# M1 v2: dev comparison of close-vowel treatments (2026-12-12; DEV data only, nothing computed on test seeds v2)

Code: `m1v2.py` (estimators, weight model), `m1v2_truth.py` (s_true references), `m1v2_data.py`, `run_m1v2_dev.py` (synthetic 5-fold CV by
speaker: norms and the weight model fitted on the training folds, held-out folds scored), `run_m1v2_real.py`, `m1v2_report.py`,
`m1v2_dev_tables.py` (prints the tables below). Data: the dev speakers of bench-gen run 48897664661 (+ truth run 48908362881), real dev
= bench-real run 48898000873 (M0 spike speakers, 72) plus the M1 real test list v1 (60; dev now), orig tokens only.
Frozen files untouched (FROZEN.json check still matches).

## s_true reference (lead decision 1)

Split-half reliability over vowels (500 random 5/5 vowel splits, Spearman-Brown, 60 dev speakers, truth only):
median-of-ratios 0.990 [0.982, 0.994] (>= 0.95: PRIMARY), Huber 0.964 [0.935, 0.983], plain mean 0.763 [0.688, 0.833].
Length reference: -a log L scaled so that the ideal slope is 1, a = -0.836 (OLS of the Huber s_true on log L, dev truth).

## Variants (all DAP order 10, ceilings 4500..6500 step 250)

(a) all vowels; (b) close vowels (i u o U e; real IY UW UH) weight 0; (c) inverse-variance weights: per formant a Gamma-GLM of the token mean
squared error of log F against the dev truth on log median bandwidth, log spread of the track, missing share and log(norm formant / F0), weight =
1 / predicted MSE (linear predictor clipped to the training range), Huber on standardised residuals; (d) close vowels keep F3 only.
Rainbow Passage (crates/align/data/rainbow.txt, 98 words, CMUdict first pronunciation): 104 tokens of the ten vowels, 91 open (AA AE AH AO EH ER IH), 13 close:
(b) leaves 88% of the tokens, about as many as a dev speaker's whole recording (median 104 tokens), before the 80 ms duration filter.

## Results

Synthetic: the 'median' block is the primary reference. Real: within-sex ICC [95% speaker-bootstrap CI] of the two sentence halves, and median split-half disagreement.

```
== synthetic dev, 5-fold CV by speaker, reference median
all   fixed5500  slope 0.07 [-0.03,0.20] rmse 0.100 [0.084,0.117] coverage 0.23 sd 0.052 f0slope 0.015 icc 0.85
all   m0fit      slope 0.89 [0.84,0.94] rmse 0.036 [0.033,0.038] coverage 0.74 sd 0.030 f0slope 0.043 icc 0.93
all   escudero   slope 0.37 [0.24,0.53] rmse 0.111 [0.087,0.128] coverage 0.69 sd 0.094 f0slope 0.025 icc 0.29
drop  fixed5500  slope 0.23 [0.06,0.42] rmse 0.099 [0.074,0.121] coverage 0.19 sd 0.060 f0slope 0.029 icc 0.88
drop  m0fit      slope 0.95 [0.92,0.98] rmse 0.020 [0.018,0.022] coverage 0.68 sd 0.018 f0slope 0.021 icc 0.98
drop  escudero   slope 0.78 [0.61,0.90] rmse 0.065 [0.028,0.097] coverage 0.60 sd 0.063 f0slope 0.030 icc 0.56
wt    fixed5500  slope 0.20 [0.12,0.31] rmse 0.087 [0.073,0.102] coverage 0.26 sd 0.046 f0slope 0.020 icc 0.84
wt    m0fit      slope 0.90 [0.86,0.94] rmse 0.033 [0.030,0.037] coverage 0.87 sd 0.032 f0slope 0.017 icc 0.91
wt    escudero   slope 0.48 [0.36,0.59] rmse 0.097 [0.080,0.110] coverage 0.68 sd 0.083 f0slope 0.050 icc 0.40
f3    fixed5500  slope 0.18 [0.06,0.33] rmse 0.093 [0.074,0.110] coverage 0.17 sd 0.049 f0slope 0.016 icc 0.89
f3    m0fit      slope 0.92 [0.88,0.95] rmse 0.023 [0.021,0.025] coverage 0.73 sd 0.021 f0slope 0.021 icc 0.97
f3    escudero   slope 0.80 [0.69,0.91] rmse 0.050 [0.026,0.073] coverage 0.66 sd 0.046 f0slope 0.019 icc 0.63
all   fixed5000  slope 0.38 [0.29,0.48] rmse 0.074 [0.061,0.087] coverage 0.33 sd 0.043 f0slope 0.036 icc 0.91
== synthetic dev, 5-fold CV by speaker, reference huber
all   fixed5500  slope 0.07 rmse 0.100 coverage 0.26 sd 0.052 f0slope 0.015 icc 0.85
all   m0fit      slope 0.89 rmse 0.036 coverage 0.74 sd 0.032 f0slope 0.043 icc 0.93
all   escudero   slope 0.36 rmse 0.111 coverage 0.69 sd 0.095 f0slope 0.025 icc 0.29
drop  fixed5500  slope 0.23 rmse 0.098 coverage 0.18 sd 0.060 f0slope 0.029 icc 0.88
drop  m0fit      slope 0.96 rmse 0.021 coverage 0.69 sd 0.019 f0slope 0.021 icc 0.98
drop  escudero   slope 0.78 rmse 0.066 coverage 0.59 sd 0.064 f0slope 0.030 icc 0.56
wt    fixed5500  slope 0.20 rmse 0.087 coverage 0.26 sd 0.046 f0slope 0.020 icc 0.84
wt    m0fit      slope 0.90 rmse 0.034 coverage 0.87 sd 0.032 f0slope 0.017 icc 0.91
wt    escudero   slope 0.47 rmse 0.098 coverage 0.66 sd 0.085 f0slope 0.050 icc 0.40
f3    fixed5500  slope 0.18 rmse 0.092 coverage 0.16 sd 0.049 f0slope 0.016 icc 0.89
f3    m0fit      slope 0.92 rmse 0.024 coverage 0.73 sd 0.022 f0slope 0.021 icc 0.97
f3    escudero   slope 0.80 rmse 0.051 coverage 0.68 sd 0.048 f0slope 0.019 icc 0.63
all   fixed5000  slope 0.38 rmse 0.074 coverage 0.32 sd 0.044 f0slope 0.036 icc 0.91
== synthetic dev, 5-fold CV by speaker, reference logL
all   fixed5500  slope 0.08 rmse 0.099 coverage 0.22 sd 0.051 f0slope 0.015 icc 0.85
all   m0fit      slope 0.90 rmse 0.034 coverage 0.78 sd 0.029 f0slope 0.043 icc 0.93
all   escudero   slope 0.38 rmse 0.110 coverage 0.70 sd 0.094 f0slope 0.025 icc 0.29
drop  fixed5500  slope 0.23 rmse 0.098 coverage 0.19 sd 0.060 f0slope 0.029 icc 0.88
drop  m0fit      slope 0.97 rmse 0.019 coverage 0.73 sd 0.016 f0slope 0.021 icc 0.98
drop  escudero   slope 0.80 rmse 0.065 coverage 0.63 sd 0.062 f0slope 0.030 icc 0.56
wt    fixed5500  slope 0.21 rmse 0.086 coverage 0.23 sd 0.046 f0slope 0.020 icc 0.84
wt    m0fit      slope 0.91 rmse 0.033 coverage 0.90 sd 0.032 f0slope 0.017 icc 0.91
wt    escudero   slope 0.49 rmse 0.096 coverage 0.70 sd 0.082 f0slope 0.050 icc 0.40
f3    fixed5500  slope 0.19 rmse 0.091 coverage 0.17 sd 0.048 f0slope 0.016 icc 0.89
f3    m0fit      slope 0.94 rmse 0.021 coverage 0.79 sd 0.019 f0slope 0.021 icc 0.97
f3    escudero   slope 0.82 rmse 0.049 coverage 0.70 sd 0.045 f0slope 0.019 icc 0.63
all   fixed5000  slope 0.39 rmse 0.073 coverage 0.32 sd 0.042 f0slope 0.036 icc 0.91
== real dev (72 M0 spike + 60 M1-list speakers), within-sex ICC [CI], split-half disagreement (%)
all   fixed5500  vctk 0.76 [0.62,0.84] 1.98% | libri 0.96 [0.89,0.98] 0.86% | 
all   m0fit      vctk 0.80 [0.71,0.87] 2.06% | libri 0.90 [0.82,0.94] 1.26% | 
all   escudero   vctk 0.72 [0.57,0.81] 1.96% | libri 0.91 [0.83,0.95] 0.95% | 
all   fixed5000  vctk 0.69 [0.51,0.81] 1.93% | libri 0.91 [0.82,0.95] 1.03% | 
drop  fixed5500  vctk 0.68 [0.51,0.79] 2.26% | libri 0.94 [0.86,0.97] 1.41% | 
drop  m0fit      vctk 0.70 [0.57,0.80] 2.17% | libri 0.88 [0.78,0.93] 1.27% | 
drop  escudero   vctk 0.65 [0.38,0.80] 2.14% | libri 0.71 [0.39,0.93] 1.47% | 
wt    fixed5500  vctk 0.77 [0.62,0.86] 1.65% | libri 0.95 [0.88,0.97] 0.98% | 
wt    m0fit      vctk 0.77 [0.64,0.85] 2.03% | libri 0.90 [0.81,0.95] 1.03% | 
wt    escudero   vctk 0.75 [0.63,0.82] 2.05% | libri 0.80 [0.54,0.95] 0.79% | 
f3    fixed5500  vctk 0.71 [0.55,0.81] 2.03% | libri 0.95 [0.89,0.98] 1.08% | 
f3    m0fit      vctk 0.72 [0.56,0.83] 2.30% | libri 0.87 [0.76,0.92] 1.55% | 
f3    escudero   vctk 0.68 [0.39,0.83] 2.18% | libri 0.76 [0.45,0.95] 1.38% | 
== pooled within corpus x sex, difference to fixed5500/all (paired speaker bootstrap)
('all', 'fixed5500') 0.882 diff +0.000 [0.000,0.000]  halves choose different ceiling 0.00
('all', 'm0fit') 0.854 diff -0.027 [-0.095,0.057]  halves choose different ceiling 0.46
('all', 'escudero') 0.821 diff -0.061 [-0.142,0.018]  halves choose different ceiling 0.67
('all', 'fixed5000') 0.806 diff -0.076 [-0.148,0.002]  halves choose different ceiling 0.00
('drop', 'fixed5500') 0.837 diff -0.045 [-0.090,-0.010]  halves choose different ceiling 0.00
('drop', 'm0fit') 0.791 diff -0.090 [-0.188,0.004]  halves choose different ceiling 0.55
('drop', 'escudero') 0.681 diff -0.201 [-0.375,-0.038]  halves choose different ceiling 0.65
('wt', 'fixed5500') 0.878 diff -0.004 [-0.031,0.029]  halves choose different ceiling 0.00
('wt', 'm0fit') 0.838 diff -0.044 [-0.120,0.039]  halves choose different ceiling 0.56
('wt', 'escudero') 0.776 diff -0.106 [-0.229,0.004]  halves choose different ceiling 0.69
('f3', 'fixed5500') 0.859 diff -0.023 [-0.052,0.004]  halves choose different ceiling 0.00
('f3', 'm0fit') 0.801 diff -0.081 [-0.182,0.015]  halves choose different ceiling 0.53
('f3', 'escudero') 0.719 diff -0.163 [-0.335,-0.001]  halves choose different ceiling 0.66
```

Weight model (standardised covariates): `{'F1': {'intercept': -0.972, 'log bw': -0.503, 'log spread': 0.539, 'missing': 0.006, 'log(Fnorm/F0)': -0.374}, ...}` (all three formants in `dev_syn.pkl`, not stored).

## Reading and stop condition

- On synthetic dev, the M0 fit ceiling with (b) drop is best (slope 0.95, RMSE 0.020), (d) F3-only 0.92 / 0.023, (c) weights 0.90 / 0.033 with the best coverage (0.87), (a) 0.89 / 0.036. Fixed ceilings (0.07 to 0.38) and Escudero (0.37 to 0.80) do not track scale under any treatment. The three references agree.
- On real dev, no variant with synthetic slope >= 0.9 keeps the within-sex ICC of fixed 5500 (all vowels): pooled (corpus x sex) ICC 0.882 vs 0.838 (c, m0fit), 0.801 (d), 0.791 (b), 0.854 (a); the paired CIs of the differences include 0 for (a) and (c), and exclude it for none of the m0fit variants. About half the halves pick different ceilings (0.46 to 0.56), which accounts for the loss (median |ds| 0.010 same ceiling vs 0.025 different).
- By the lead's stop condition this is reported, not pre-registered.
