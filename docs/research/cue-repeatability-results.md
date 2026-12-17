# Cue repeatability: results

Registration: `docs/research/prereg-cue-repeatability.md` (with Amendment 1); parent test `docs/research/voice-quality-comparison-results.md`. Dev speakers of Common Voice folds 0-3 only (518 speakers, 122 F and 396 M, 2,068 session lines of the re-run with dsp commit fd837ef; every line with a cues block carries all five cues, one line with status not ok has none); aggregates only (no speaker id, clip id or per-speaker value). Code: `bench/cue_repeatability.py` with `bench/cue_repeatability_limits.json`; the statistics are those of `bench/voice_quality_compare.py`.

## Decision

All five cues **fail** the registered criterion (both sexes on confirm). Each is therefore shown as a number with an **Experimental** label and its noise band (the SDC), never as a progress claim and never used for a gender or progress verdict. Three cues pass in one sex only (not enough by the rule): F0 p90 and normalised F2 in F, /s/ peak in M.

SDC for the app, in display units (the larger of the two sexes, confirm; the band is a noise band, labelled so):

| Cue | Display unit | SDC F | SDC M | Band for the app (larger) | Verdict | Shown as |
|---|---|---|---|---|---|---|
| F0 p90 | st | 3.49 | 6.84 | 6.8 st | fail (F pass, M fail) | number, Experimental, noise band |
| F0 SD | st | 1.93 | 2.57 | 2.6 st | fail | number, Experimental, noise band |
| Normalised F2 | f2n (ln units) | 0.079 | 0.106 | 0.11 f2n | fail (F pass, M fail) | number, Experimental, noise band |
| /s/ peak | Hz | x/÷ 1.17 (about 1,000 Hz at 5,980 Hz) | x/÷ 1.24 (about 1,170 Hz at 4,890 Hz) | x/÷ 1.24, about 1,200 Hz | fail (F fail, M pass) | number, Experimental, noise band |
| Vowel spread | dispersion | 0.138 | 0.129 | 0.14 | fail | number, Experimental, noise band |

ICC and SDC / range, confirm (F | M): F0 p90 0.80 | 0.61 and 0.55 | 0.75; F0 SD 0.51 | 0.53 and 1.02 | 1.01; normalised F2 0.73 | 0.62 and 0.59 | 0.85; /s/ peak 0.57 | 0.73 and 0.77 | 0.63; vowel spread 0.28 | 0.34 and 1.17 | 1.17. For comparison, the cues of the parent test: CPPS 0.66 | 0.65.

Reading: the F0 spread cues and the vowel spread are mostly noise between sessions. Normalised F2 and F0 p90 are repeatable in F but not in M, where the within-speaker SD is larger (0.037 against 0.030 f2n; 2.65 against 1.26 st). The /s/ peak is the reverse (M passes, F's interval is wide: 0.27 to 0.79). Nothing is re-tuned; any variant (another band, per-vowel F2, another gate) would be a new cue and a new registration. The change explained by session F0 is 0.17 (F) and 0.27 (M) for F0 p90 only; for the others it is at most 0.10.

## Predictions next to outcomes (Amendment 1, final predictions)

| Prediction | Outcome | Met |
|---|---|---|
| at most one cue meets the criterion in both sexes (normalised F2 the only candidate) | none does; normalised F2 passes in F, fails in M (ICC 0.62, SDC/range 0.85) | yes (the candidate also failed) |
| F0 p90 fails (SDC/range above 0.70 in M) | fails: M ICC 0.61, SDC/range 0.75 | yes |
| F0 SD fails (F ICC below 0.5) | fails in both sexes; F ICC 0.51 | verdict yes, detail missed (0.51) |
| /s/ peak fails | fails in F (ICC 0.57, lower end 0.27), passes in M | yes (overall) |
| vowel spread fails (SDC/range above 0.9) | fails; SDC/range 1.17 in both sexes | yes |
| M ICC within 0.15 of explore, every cue | p90 0.61 (0.69), SD 0.53 (0.62), f2n 0.62 (0.68), /s/ 0.73 (0.60), vowel spread 0.34 (0.51) | no: vowel spread differs by 0.17 |
| SDC F0 p90 4-6.5 st | F 3.5, M 6.8 | no (both just outside) |
| SDC F0 SD 1.8-2.5 st | F 1.9, M 2.6 | F yes, M just above |
| SDC normalised F2 0.065-0.095 | F 0.079, M 0.106 | F yes, M no |
| SDC /s/ peak 0.19-0.28 ln Hz (about 1,100-1,500 Hz) | F 0.154 (about 1,000 Hz), M 0.215 (about 1,170 Hz) | M yes, F no |
| SDC vowel spread 0.10-0.13 | F 0.138, M 0.129 | M yes, F no |
| suppressed share below 10% for every cue and sex | 0 to 1% for the F0 cues, normalised F2 and /s/ peak; vowel spread 15 of 300 F (5.0%) and 143 of 1,032 M (13.9%) sessions | no: vowel spread in M |
| device-change pairs fewer than 60 per sex: not tested | 9 F and 37 to 42 M pairs | yes: not tested |
| original priors: F0 p90 ICC 0.70-0.90; F0 SD 0.30-0.60; f2n 0.45-0.75; /s/ 0.35-0.70; vowel spread 0.15-0.50 | p90 0.80 F, 0.61 M; SD 0.51, 0.53; f2n 0.73, 0.62; /s/ 0.57 F, 0.73 M; vowel 0.28, 0.34 | p90 F yes, M below; the others inside except /s/ M slightly above |
| original prior: only F0 p90 passes, at most two cues pass | no cue passes | partly: at most two yes; F0 p90 no |

## Limits
Common Voice sessions are not days, devices are unknown (the native sample rate is only a proxy; device-change pairs were not tested), sentences differ between sessions and the app uses one passage, so the within-speaker spread here is probably larger than in the app for the vowel-based cues (normalised F2, vowel spread); the F0 cues in the app are measured on one passage and one device. The noise bands above are therefore conservative for same-device repeat use, but they are the only registered numbers. The dev speakers were used for nothing else with these five cues.

## Explore phase (20% of dev speakers; may be re-run; not the scored result)

Dev speakers of Common Voice folds 0-3 only. Limits: {"min_f0_frames": 200, "min_s_tokens": 8, "min_vowel_categories": 5}. Seed 20261217. Aggregates only.

Speakers with output: 518 (F 122, M 396); this phase: F 24, M 79. Session lines lacking the cue key: {"F0 p90": 1, "F0 SD": 1, "Normalised F2": 1, "/s/ peak": 1, "Vowel spread": 1}.

#### F0 p90 (analysis scale: st)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 0 of 65 | 78 / 0 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.68 [0.38, 0.85] | 0.69 [0.50, 0.84] |
| between-speaker SD / within-speaker SD | 2.164 / 1.477 | 3.452 / 2.288 |
| SDC, analysis scale [95% bootstrap] | 4.262 [2.280, 5.966] | 6.035 [3.743, 8.233] |
| SDC in display units | 4.262 st | 6.035 st |
| mean change, later minus earlier | -0.841 | 0.474 |
| speaker 10th-90th percentile range; SDC / range | 5.361; 0.79 | 7.814; 0.77 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 8, 0.67, 8.264 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.58, 4.328 | 70, 0.74, 5.611 |
| ICC after adjusting for session F0 | 0.47 | 0.61 |
| share of cross-session change explained by change of F0 | 0.37 | 0.21 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.69 < 0.7; ICC lower bound 0.50 < 0.6; SDC/range 0.77 > 0.7 |

**F0 p90: FAIL** (both sexes must meet the criterion)

#### F0 SD (analysis scale: st)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 0 of 65 | 78 / 0 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.26 [0.05, 0.46] | 0.62 [0.45, 0.75] |
| between-speaker SD / within-speaker SD | 0.355 / 0.603 | 1.027 / 0.798 |
| SDC, analysis scale [95% bootstrap] | 1.801 [1.185, 2.310] | 2.218 [1.735, 2.631] |
| SDC in display units | 1.801 st | 2.218 st |
| mean change, later minus earlier | -0.279 | 0.033 |
| speaker 10th-90th percentile range; SDC / range | 1.197; 1.50 | 2.780; 0.80 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 8, 0.19, 2.729 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.15, 1.812 | 70, 0.67, 2.106 |
| ICC after adjusting for session F0 | 0.23 | 0.62 |
| share of cross-session change explained by change of F0 | 0.05 | 0.01 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.62 < 0.7; ICC lower bound 0.45 < 0.6; SDC/range 0.80 > 0.7 |

**F0 SD: FAIL** (both sexes must meet the criterion)

#### Normalised F2 (analysis scale: f2n)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 0 of 65 | 78 / 0 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.72 [0.51, 0.83] | 0.68 [0.58, 0.76] |
| between-speaker SD / within-speaker SD | 0.046 / 0.028 | 0.045 / 0.030 |
| SDC, analysis scale [95% bootstrap] | 0.080 [0.062, 0.093] | 0.075 [0.061, 0.088] |
| SDC in display units | 0.080 f2n | 0.075 f2n |
| mean change, later minus earlier | -0.011 | -0.005 |
| speaker 10th-90th percentile range; SDC / range | 0.113; 0.71 | 0.117; 0.64 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 8, 0.73, 0.098 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.69, 0.082 | 70, 0.75, 0.072 |
| ICC after adjusting for session F0 | 0.59 | 0.65 |
| share of cross-session change explained by change of F0 | 0.04 | 0.01 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.68 < 0.7; ICC lower bound 0.58 < 0.6 |

**Normalised F2: FAIL** (both sexes must meet the criterion)

#### /s/ peak (analysis scale: ln Hz)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 0 of 65 | 78 / 1 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.59 [0.28, 0.87] | 0.60 [0.41, 0.74] |
| between-speaker SD / within-speaker SD | 0.095 / 0.079 | 0.108 / 0.088 |
| SDC, analysis scale [95% bootstrap] | 0.217 [0.096, 0.282] | 0.247 [0.182, 0.303] |
| SDC in display units | x/÷ 1.24 (about 1455 Hz at 5992 Hz) | x/÷ 1.28 (about 1364 Hz at 4873 Hz) |
| mean change, later minus earlier | -0.051 | 0.003 |
| speaker 10th-90th percentile range; SDC / range | 0.279; 0.78 | 0.330; 0.75 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 7, 0.30, 0.287 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.56, 0.220 | 71, 0.58, 0.243 |
| ICC after adjusting for session F0 | 0.56 | 0.60 |
| share of cross-session change explained by change of F0 | 0.01 | 0.02 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.60 < 0.7; ICC lower bound 0.41 < 0.6; SDC/range 0.75 > 0.7 |

**/s/ peak: FAIL** (both sexes must meet the criterion)

#### Vowel spread (analysis scale: dispersion)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 2 of 65 | 70 / 13 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.45 [0.01, 0.76] | 0.51 [0.32, 0.62] |
| between-speaker SD / within-speaker SD | 0.034 / 0.037 | 0.043 / 0.043 |
| SDC, analysis scale [95% bootstrap] | 0.106 [0.067, 0.137] | 0.121 [0.097, 0.141] |
| SDC in display units | 0.106 dispersion | 0.121 dispersion |
| mean change, later minus earlier | -0.011 | 0.003 |
| speaker 10th-90th percentile range; SDC / range | 0.105; 1.01 | 0.120; 1.01 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 7, -0.06, 0.131 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.43, 0.104 | 63, 0.47, 0.121 |
| ICC after adjusting for session F0 | 0.44 | 0.50 |
| share of cross-session change explained by change of F0 | 0.04 | 0.00 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.51 < 0.7; ICC lower bound 0.32 < 0.6; SDC/range 1.01 > 0.7 |

**Vowel spread: FAIL** (both sexes must meet the criterion)

###### Verdicts

- F0 p90: **fail** (F not scorable, M fail); shown as a number with an Experimental label and its noise band
- F0 SD: **fail** (F not scorable, M fail); shown as a number with an Experimental label and its noise band
- Normalised F2: **fail** (F not scorable, M fail); shown as a number with an Experimental label and its noise band
- /s/ peak: **fail** (F not scorable, M fail); shown as a number with an Experimental label and its noise band
- Vowel spread: **fail** (F not scorable, M fail); shown as a number with an Experimental label and its noise band

## Confirm phase (80% of dev speakers; scored once)

Run once after Amendment 1 with the limits of `bench/cue_repeatability_limits.json`; same inputs as explore. Speakers: F 98, M 317 in this phase.

Dev speakers of Common Voice folds 0-3 only. Limits: {"min_f0_frames": 200, "min_s_tokens": 8, "min_vowel_categories": 5}. Seed 20261217. Aggregates only.

Speakers with output: 518 (F 122, M 396); this phase: F 98, M 317. Session lines lacking the cue key: {"F0 p90": 1, "F0 SD": 1, "Normalised F2": 1, "/s/ peak": 1, "Vowel spread": 1}.

#### F0 p90 (analysis scale: st)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 96 / 0 of 300 | 310 / 0 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.80 [0.69, 0.87] | 0.61 [0.49, 0.72] |
| between-speaker SD / within-speaker SD | 2.526 / 1.259 | 3.338 / 2.654 |
| SDC, analysis scale [95% bootstrap] | 3.488 [2.664, 4.302] | 6.840 [5.446, 8.241] |
| SDC in display units | 3.488 st | 6.840 st |
| mean change, later minus earlier | -0.224 | -0.270 |
| speaker 10th-90th percentile range; SDC / range | 6.296; 0.55 | 9.106; 0.75 |
| pairs with a device change: n, ICC, SDC | 9, 0.81, 2.550 | 42, 0.46, 11.619 |
| pairs with the same native rate: n, ICC, SDC | 87, 0.80, 3.545 | 268, 0.71, 5.770 |
| ICC after adjusting for session F0 | 0.48 | 0.41 |
| share of cross-session change explained by change of F0 | 0.17 | 0.27 |
| verdict | pass: criterion met | fail: ICC 0.61 < 0.7; ICC lower bound 0.49 < 0.6; SDC/range 0.75 > 0.7 |

**F0 p90: FAIL** (both sexes must meet the criterion)

#### F0 SD (analysis scale: st)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 96 / 0 of 300 | 310 / 0 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.51 [0.35, 0.62] | 0.53 [0.39, 0.66] |
| between-speaker SD / within-speaker SD | 0.674 / 0.662 | 1.020 / 0.956 |
| SDC, analysis scale [95% bootstrap] | 1.932 [1.418, 2.432] | 2.566 [2.173, 2.977] |
| SDC in display units | 1.932 st | 2.566 st |
| mean change, later minus earlier | 0.087 | -0.107 |
| speaker 10th-90th percentile range; SDC / range | 1.903; 1.02 | 2.537; 1.01 |
| pairs with a device change: n, ICC, SDC | 9, 0.82, 0.952 | 42, 0.48, 3.948 |
| pairs with the same native rate: n, ICC, SDC | 87, 0.48, 2.010 | 268, 0.58, 2.286 |
| ICC after adjusting for session F0 | 0.52 | 0.53 |
| share of cross-session change explained by change of F0 | 0.10 | 0.01 |
| verdict | fail: ICC 0.51 < 0.7; ICC lower bound 0.35 < 0.6; SDC/range 1.02 > 0.7 | fail: ICC 0.53 < 0.7; ICC lower bound 0.39 < 0.6; SDC/range 1.01 > 0.7 |

**F0 SD: FAIL** (both sexes must meet the criterion)

#### Normalised F2 (analysis scale: f2n)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 96 / 0 of 300 | 310 / 0 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.73 [0.60, 0.81] | 0.62 [0.52, 0.71] |
| between-speaker SD / within-speaker SD | 0.049 / 0.030 | 0.048 / 0.037 |
| SDC, analysis scale [95% bootstrap] | 0.079 [0.067, 0.092] | 0.106 [0.088, 0.126] |
| SDC in display units | 0.079 f2n | 0.106 f2n |
| mean change, later minus earlier | -0.004 | -0.004 |
| speaker 10th-90th percentile range; SDC / range | 0.133; 0.59 | 0.125; 0.85 |
| pairs with a device change: n, ICC, SDC | 9, 0.89, 0.067 | 42, 0.56, 0.100 |
| pairs with the same native rate: n, ICC, SDC | 87, 0.71, 0.081 | 268, 0.60, 0.106 |
| ICC after adjusting for session F0 | 0.62 | 0.60 |
| share of cross-session change explained by change of F0 | 0.00 | 0.02 |
| verdict | pass: criterion met | fail: ICC 0.62 < 0.7; ICC lower bound 0.52 < 0.6; SDC/range 0.85 > 0.7 |

**Normalised F2: FAIL** (both sexes must meet the criterion)

#### /s/ peak (analysis scale: ln Hz)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 96 / 1 of 300 | 308 / 6 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.57 [0.27, 0.79] | 0.73 [0.64, 0.79] |
| between-speaker SD / within-speaker SD | 0.090 / 0.078 | 0.127 / 0.078 |
| SDC, analysis scale [95% bootstrap] | 0.154 [0.126, 0.179] | 0.215 [0.188, 0.243] |
| SDC in display units | x/÷ 1.17 (about 997 Hz at 5979 Hz) | x/÷ 1.24 (about 1174 Hz at 4885 Hz) |
| mean change, later minus earlier | -0.001 | -0.008 |
| speaker 10th-90th percentile range; SDC / range | 0.201; 0.77 | 0.341; 0.63 |
| pairs with a device change: n, ICC, SDC | 9, 0.69, 0.126 | 42, 0.65, 0.237 |
| pairs with the same native rate: n, ICC, SDC | 87, 0.76, 0.157 | 266, 0.74, 0.211 |
| ICC after adjusting for session F0 | 0.54 | 0.72 |
| share of cross-session change explained by change of F0 | 0.02 | 0.02 |
| verdict | fail: ICC 0.57 < 0.7; ICC lower bound 0.27 < 0.6; SDC/range 0.77 > 0.7 | pass: criterion met |

**/s/ peak: FAIL** (both sexes must meet the criterion)

#### Vowel spread (analysis scale: dispersion)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 89 / 15 of 300 | 263 / 143 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.28 [0.10, 0.44] | 0.34 [0.24, 0.44] |
| between-speaker SD / within-speaker SD | 0.032 / 0.051 | 0.033 / 0.046 |
| SDC, analysis scale [95% bootstrap] | 0.138 [0.114, 0.160] | 0.129 [0.116, 0.141] |
| SDC in display units | 0.138 dispersion | 0.129 dispersion |
| mean change, later minus earlier | 0.002 | 0.002 |
| speaker 10th-90th percentile range; SDC / range | 0.118; 1.17 | 0.110; 1.17 |
| pairs with a device change: n, ICC, SDC | 9, 0.73, 0.111 | 37, 0.35, 0.142 |
| pairs with the same native rate: n, ICC, SDC | 80, 0.29, 0.141 | 226, 0.35, 0.127 |
| ICC after adjusting for session F0 | 0.27 | 0.34 |
| share of cross-session change explained by change of F0 | 0.00 | 0.02 |
| verdict | fail: ICC 0.28 < 0.7; ICC lower bound 0.10 < 0.6; SDC/range 1.17 > 0.7 | fail: ICC 0.34 < 0.7; ICC lower bound 0.24 < 0.6; SDC/range 1.17 > 0.7 |

**Vowel spread: FAIL** (both sexes must meet the criterion)

###### Verdicts

- F0 p90: **fail** (F pass, M fail); shown as a number with an Experimental label and its noise band
- F0 SD: **fail** (F fail, M fail); shown as a number with an Experimental label and its noise band
- Normalised F2: **fail** (F pass, M fail); shown as a number with an Experimental label and its noise band
- /s/ peak: **fail** (F fail, M pass); shown as a number with an Experimental label and its noise band
- Vowel spread: **fail** (F fail, M fail); shown as a number with an Experimental label and its noise band
