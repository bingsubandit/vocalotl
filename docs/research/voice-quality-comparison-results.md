# Voice-quality comparison: results

Registration: `docs/research/prereg-voice-quality-comparison.md` (with Amendment 1). Dev speakers of Common Voice folds 0-3 only; aggregates only (no speaker id, clip id or per-speaker value). Code: `bench/voice_quality_compare.py`.

## Explore phase (20% of dev speakers; may be re-run; not the scored result)

Dev speakers of Common Voice folds 0-3 only. Limits: {"min_weight_frames": 150, "min_cpps_frames": 1000}. Seed 20261217. Aggregates only.

Speakers with output: 518 (F 122, M 396); this phase: F 24, M 79.

#### H1*-H2*

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 1 of 65 | 66 / 28 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.70 [0.43, 0.87] | 0.55 [0.32, 0.74] |
| between-speaker SD / within-speaker SD (dB) | 3.26 / 2.14 | 4.52 / 4.07 |
| SDC (dB) [95% bootstrap] | 6.34 [3.56, 8.70] | 8.29 [6.44, 9.91] |
| mean change, later minus earlier (dB) | -0.84 | 0.25 |
| speaker 10th-90th percentile range (dB); SDC / range | 8.08; 0.78 | 12.67; 0.65 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 7, -0.04, 10.39 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.64, 6.47 | 59, 0.77, 8.02 |
| ICC after adjusting for session F0 | 0.57 | 0.55 |
| share of cross-session change explained by change of F0 | 0.07 | 0.09 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.55 < 0.7; ICC lower bound 0.32 < 0.6 |

**H1*-H2*: FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 24 / 900 | -0.20 | [-0.87, 0.47] | met |
| librispeech | M | 66 / 971 | -0.24 | [-0.57, 0.05] | met |
| librispeech | both | | | | may enter comparisons |
| vctk | F | 24 / 60 | -0.72 | [-1.54, 0.00] | not met |
| vctk | M | 66 / 45 | -0.53 | [-0.88, -0.09] | not met |
| vctk | both | | | | not for comparisons |

#### H2*-H4*

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 1 of 65 | 66 / 28 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.41 [-0.07, 0.67] | 0.43 [0.17, 0.62] |
| between-speaker SD / within-speaker SD (dB) | 1.23 / 1.47 | 1.49 / 1.73 |
| SDC (dB) [95% bootstrap] | 3.64 [2.65, 4.49] | 4.71 [3.92, 5.40] |
| mean change, later minus earlier (dB) | 0.04 | -0.23 |
| speaker 10th-90th percentile range (dB); SDC / range | 3.01; 1.21 | 4.03; 1.17 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 7, 0.49, 4.83 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.54, 3.71 | 59, 0.48, 4.73 |
| ICC after adjusting for session F0 | 0.41 | 0.43 |
| share of cross-session change explained by change of F0 | 0.04 | 0.03 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.43 < 0.7; ICC lower bound 0.17 < 0.6; SDC/range 1.17 > 0.7 |

**H2*-H4*: FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 24 / 900 | 0.95 | [0.30, 1.51] | not met |
| librispeech | M | 66 / 971 | 0.07 | [-0.34, 0.36] | met |
| librispeech | both | | | | not for comparisons |
| vctk | F | 24 / 60 | 1.31 | [0.58, 2.12] | not met |
| vctk | M | 66 / 45 | -0.23 | [-1.06, 0.40] | not met |
| vctk | both | | | | not for comparisons |

#### H1*-A3*

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 1 of 65 | 66 / 28 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.69 [0.47, 0.84] | 0.59 [0.41, 0.74] |
| between-speaker SD / within-speaker SD (dB) | 6.41 / 4.34 | 6.28 / 5.18 |
| SDC (dB) [95% bootstrap] | 12.48 [7.50, 16.33] | 13.51 [11.06, 15.72] |
| mean change, later minus earlier (dB) | -0.15 | 0.38 |
| speaker 10th-90th percentile range (dB); SDC / range | 17.94; 0.70 | 17.55; 0.77 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 7, 0.77, 12.15 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.67, 12.67 | 59, 0.63, 13.72 |
| ICC after adjusting for session F0 | 0.65 | 0.60 |
| share of cross-session change explained by change of F0 | 0.00 | 0.01 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.59 < 0.7; ICC lower bound 0.41 < 0.6; SDC/range 0.77 > 0.7 |

**H1*-A3*: FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 24 / 900 | 0.38 | [-0.14, 1.46] | not met |
| librispeech | M | 66 / 971 | -0.06 | [-0.39, 0.55] | met |
| librispeech | both | | | | not for comparisons |
| vctk | F | 24 / 60 | 0.24 | [-0.31, 1.43] | not met |
| vctk | M | 66 / 45 | -0.29 | [-0.70, 0.25] | met |
| vctk | both | | | | not for comparisons |

#### CPPS (vowels)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 24 / 0 of 65 | 78 / 0 of 237 |
| within-sex ICC(1,1) [95% bootstrap] | 0.42 [0.02, 0.70] | 0.67 [0.51, 0.79] |
| between-speaker SD / within-speaker SD (dB) | 0.78 / 0.91 | 1.43 / 1.00 |
| SDC (dB) [95% bootstrap] | 2.67 [1.61, 3.55] | 2.76 [2.15, 3.36] |
| mean change, later minus earlier (dB) | 0.15 | -0.03 |
| speaker 10th-90th percentile range (dB); SDC / range | 2.65; 1.01 | 4.12; 0.67 |
| pairs with a device change: n, ICC, SDC | 1, n/a, n/a | 8, 0.85, 2.60 |
| pairs with the same native rate: n, ICC, SDC | 23, 0.35, 2.60 | 70, 0.65, 2.79 |
| ICC after adjusting for session F0 | 0.27 | 0.69 |
| share of cross-session change explained by change of F0 | 0.38 | 0.06 |
| verdict | not scorable: fewer than 60 speakers with 2 usable sessions | fail: ICC 0.67 < 0.7; ICC lower bound 0.51 < 0.6 |

**CPPS (vowels): FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 24 / 900 | -2.77 | [-3.56, -2.11] | not met |
| librispeech | M | 78 / 971 | -1.27 | [-1.64, -1.01] | not met |
| librispeech | both | | | | not for comparisons |
| vctk | F | 24 / 60 | -5.14 | [-6.27, -4.20] | not met |
| vctk | M | 78 / 45 | -2.50 | [-3.23, -1.96] | not met |
| vctk | both | | | | not for comparisons |

#### Verdicts

- H1*-H2*: **fail** (F not scorable, M fail)
- H2*-H4*: **fail** (F not scorable, M fail)
- H1*-A3*: **fail** (F not scorable, M fail)
- CPPS (vowels): **fail** (F not scorable, M fail)
