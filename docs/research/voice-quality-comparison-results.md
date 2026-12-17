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

## Confirm phase (80% of dev speakers; scored once)

Run once after Amendment 1 with code commit 2ab7772 and the limits of `bench/voice_quality_limits.json`; same inputs as explore (19 dev session files of the re-run with dsp commit fd837ef). Speakers: F 98, M 317 in this phase.


#### H1*-H2*

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 89 / 17 of 300 | 251 / 171 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.51 [0.38, 0.64] | 0.65 [0.54, 0.75] |
| between-speaker SD / within-speaker SD (dB) | 2.30 / 2.23 | 5.28 / 3.86 |
| SDC (dB) [95% bootstrap] | 6.23 [4.73, 7.72] | 10.90 [9.14, 12.67] |
| mean change, later minus earlier (dB) | -0.03 | -0.33 |
| speaker 10th-90th percentile range (dB); SDC / range | 6.78; 0.92 | 13.70; 0.80 |
| pairs with a device change: n, ICC, SDC | 9, 0.53, 5.34 | 36, 0.37, 12.25 |
| pairs with the same native rate: n, ICC, SDC | 80, 0.51, 6.29 | 215, 0.67, 10.68 |
| ICC after adjusting for session F0 | 0.51 | 0.64 |
| share of cross-session change explained by change of F0 | 0.02 | 0.12 |
| verdict | fail: ICC 0.51 < 0.7; ICC lower bound 0.38 < 0.6; SDC/range 0.92 > 0.7 | fail: ICC 0.65 < 0.7; ICC lower bound 0.54 < 0.6; SDC/range 0.80 > 0.7 |

**H1*-H2*: FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 89 / 900 | 0.17 | [-0.09, 0.43] | met |
| librispeech | M | 251 / 971 | -0.14 | [-0.28, -0.04] | met |
| librispeech | both | | | | may enter comparisons |
| vctk | F | 89 / 60 | -0.52 | [-0.87, -0.14] | not met |
| vctk | M | 251 / 45 | -0.44 | [-0.63, -0.16] | met |
| vctk | both | | | | not for comparisons |

#### H2*-H4*

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 89 / 17 of 300 | 251 / 171 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.44 [0.25, 0.57] | 0.35 [0.24, 0.46] |
| between-speaker SD / within-speaker SD (dB) | 1.56 / 1.76 | 1.46 / 2.01 |
| SDC (dB) [95% bootstrap] | 4.88 [3.95, 5.65] | 5.11 [4.54, 5.65] |
| mean change, later minus earlier (dB) | -0.65 | -0.15 |
| speaker 10th-90th percentile range (dB); SDC / range | 4.23; 1.15 | 4.83; 1.06 |
| pairs with a device change: n, ICC, SDC | 9, 0.42, 6.47 | 36, 0.22, 6.03 |
| pairs with the same native rate: n, ICC, SDC | 80, 0.41, 4.69 | 215, 0.43, 4.96 |
| ICC after adjusting for session F0 | 0.39 | 0.35 |
| share of cross-session change explained by change of F0 | 0.02 | 0.02 |
| verdict | fail: ICC 0.44 < 0.7; ICC lower bound 0.25 < 0.6; SDC/range 1.15 > 0.7 | fail: ICC 0.35 < 0.7; ICC lower bound 0.24 < 0.6; SDC/range 1.06 > 0.7 |

**H2*-H4*: FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 89 / 900 | 0.69 | [0.40, 0.96] | not met |
| librispeech | M | 251 / 971 | 0.03 | [-0.19, 0.23] | met |
| librispeech | both | | | | not for comparisons |
| vctk | F | 89 / 60 | 0.94 | [0.53, 1.32] | not met |
| vctk | M | 251 / 45 | -0.23 | [-1.29, 0.34] | not met |
| vctk | both | | | | not for comparisons |

#### H1*-A3*

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 89 / 17 of 300 | 251 / 171 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.51 [0.34, 0.64] | 0.66 [0.57, 0.73] |
| between-speaker SD / within-speaker SD (dB) | 4.48 / 4.42 | 6.69 / 4.81 |
| SDC (dB) [95% bootstrap] | 12.13 [9.91, 13.89] | 12.85 [11.29, 14.57] |
| mean change, later minus earlier (dB) | -0.52 | -0.09 |
| speaker 10th-90th percentile range (dB); SDC / range | 13.49; 0.90 | 17.81; 0.72 |
| pairs with a device change: n, ICC, SDC | 9, 0.22, 16.55 | 36, 0.59, 12.97 |
| pairs with the same native rate: n, ICC, SDC | 80, 0.57, 11.43 | 215, 0.69, 12.86 |
| ICC after adjusting for session F0 | 0.51 | 0.66 |
| share of cross-session change explained by change of F0 | 0.07 | 0.00 |
| verdict | fail: ICC 0.51 < 0.7; ICC lower bound 0.34 < 0.6; SDC/range 0.90 > 0.7 | fail: ICC 0.66 < 0.7; ICC lower bound 0.57 < 0.6; SDC/range 0.72 > 0.7 |

**H1*-A3*: FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 89 / 900 | 0.99 | [0.63, 1.32] | not met |
| librispeech | M | 251 / 971 | 0.10 | [-0.08, 0.27] | met |
| librispeech | both | | | | not for comparisons |
| vctk | F | 89 / 60 | 0.93 | [0.32, 1.44] | not met |
| vctk | M | 251 / 45 | -0.08 | [-0.68, 0.16] | met |
| vctk | both | | | | not for comparisons |

#### CPPS (vowels)

| | F | M |
|---|---|---|
| speakers with 2+ usable sessions / complete sessions suppressed | 96 / 0 of 300 | 309 / 1 of 1032 |
| within-sex ICC(1,1) [95% bootstrap] | 0.66 [0.52, 0.78] | 0.65 [0.57, 0.72] |
| between-speaker SD / within-speaker SD (dB) | 1.11 / 0.81 | 1.33 / 0.97 |
| SDC (dB) [95% bootstrap] | 2.18 [1.68, 2.64] | 2.74 [2.44, 3.08] |
| mean change, later minus earlier (dB) | 0.06 | 0.06 |
| speaker 10th-90th percentile range (dB); SDC / range | 3.27; 0.67 | 3.79; 0.72 |
| pairs with a device change: n, ICC, SDC | 9, 0.29, 3.04 | 42, 0.49, 3.23 |
| pairs with the same native rate: n, ICC, SDC | 87, 0.70, 2.07 | 267, 0.66, 2.66 |
| ICC after adjusting for session F0 | 0.63 | 0.65 |
| share of cross-session change explained by change of F0 | 0.00 | 0.04 |
| verdict | fail: ICC 0.66 < 0.7; ICC lower bound 0.52 < 0.6 | fail: ICC 0.65 < 0.7; ICC lower bound 0.57 < 0.6; SDC/range 0.72 > 0.7 |

**CPPS (vowels): FAIL** (both sexes must meet the criterion)

Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):

| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |
|---|---|---|---|---|---|
| librispeech | F | 96 / 900 | -1.86 | [-2.15, -1.47] | not met |
| librispeech | M | 309 / 971 | -1.53 | [-1.73, -1.36] | not met |
| librispeech | both | | | | not for comparisons |
| vctk | F | 96 / 60 | -3.51 | [-4.13, -3.05] | not met |
| vctk | M | 309 / 45 | -2.89 | [-3.37, -2.09] | not met |
| vctk | both | | | | not for comparisons |

#### Verdicts

- H1*-H2*: **fail** (F fail, M fail)
- H2*-H4*: **fail** (F fail, M fail)
- H1*-A3*: **fail** (F fail, M fail)
- CPPS (vowels): **fail** (F fail, M fail)

### Predictions next to outcomes (Amendment 1, final predictions; then the original priors where they differ)

| Prediction | Outcome | Met |
|---|---|---|
| no measure meets the criterion in both sexes | none does (all four fail in both sexes) | yes |
| M ICC within 0.15 of explore | H1\*-H2\* 0.65 (explore 0.55), H2\*-H4\* 0.35 (0.43), H1\*-A3\* 0.66 (0.59), CPPS 0.65 (0.67) | yes |
| CPPS in M closest to 0.70, 0.55-0.75 | 0.65 in range, but H1\*-A3\* (0.66) and H1\*-H2\* (0.65) are as close | range yes, "closest" no |
| H1\*-H2\*, H1\*-A3\* ICC 0.45-0.70 (M) | 0.65, 0.66 | yes |
| H2\*-H4\* ICC 0.30-0.55 (M) | 0.35 | yes |
| SDC H1\*-H2\* 5-10 dB | F 6.2, M 10.9 | F yes, M no |
| SDC H2\*-H4\* 3.5-5.5 dB | F 4.9, M 5.1 | yes |
| SDC H1\*-A3\* 11-15 dB | F 12.1, M 12.9 | yes |
| SDC CPPS 2.3-3.3 dB | F 2.2, M 2.7 | M yes, F no (slightly below) |
| SDC/range above 0.70 for H2\*-H4\* (both sexes) and H1\*-A3\* (M) | 1.15 and 1.06; 0.72 | yes |
| device-change pairs fewer than 60, so "not tested" | 9 F and 36 M pairs (CPPS 9 and 42) | yes: not tested |
| CPPS lower in Common Voice than both references, not within 0.5 SD | LibriSpeech -1.9 (F) and -1.5 (M) SD, VCTK -3.5 and -2.9 SD | yes |
| H1\*-H2\* LibriSpeech shift within the rule in both sexes | F 0.17, M -0.14 SD | yes |
| original prior: ICC 0.2-0.6 (H1\*-H2\*), 0.2-0.6 (H2\*-H4\*), 0.3-0.7 (H1\*-A3\*), 0.3-0.7 (CPPS) | H1\*-H2\* F 0.51, M 0.65 (M above); the others inside | all but H1\*-H2\* M |
| original prior: suppressed under 10% (CPPS), under 25% (each weight measure) | CPPS 0 of 300 F and 1 of 1032 M sessions; weight 17 of 300 F (5.7%), 171 of 1032 M (16.6%) | yes |
| original prior: device-change ICC lower by at least 0.1 (descriptive) | lower in 6 of 8 sex-by-measure cells (H1\*-H2\* F and H2\*-H4\* F are not lower); n 9 to 42 pairs | partly; not tested |
| original prior: CPPS shift 1-3 dB lower; harmonic measures shifted 1-3 dB | CPPS about -2.0 to -2.1 dB (LibriSpeech), about -3.8 to -3.9 dB (VCTK, outside); H1\*-H2\* about 0.4 dB or less (smaller) | CPPS LibriSpeech yes, VCTK no, harmonic no |

### Decision

All four measures **fail** the registered criterion (in both sexes: ICC point estimate below 0.70, and, for every measure, the lower interval end or SDC/range also outside). None is on the map, in comparisons with other voices, or in a comparison against a reference corpus. Each stays as **change against the user's own same-device baseline** (plan M1b), with its stored usable counts and suppression, and no interpreted or actionable wording.

What the result does and does not say:
- The closest are CPPS (ICC 0.66 F, 0.65 M, lower ends 0.52 and 0.57) and H1\*-A3\*/H1\*-H2\* in M (0.66, 0.65). Nothing is re-tuned; any variant (another correction, another CPPS setting, pairs of one device only) would be a new measure and a new registration. For CPPS the same-native-rate pairs reach 0.70 in F and 0.66 in M, but that subset was not the registered criterion.
- The device-change check could not be run (fewer than 60 pairs in every cell); the pairs that exist show lower ICC for CPPS (0.29 F, 0.49 M), consistent with device sensitivity but not tested.
- CPPS in Common Voice sits about 2 dB (LibriSpeech) and about 4 dB (VCTK) below the reference corpora, in units of between-speaker SD 1.5 to 3.5: reference corpora cannot be used as a scale for it even if the speaker criterion had passed. H1\*-H2\* shows no shift against LibriSpeech.
- Limits: Common Voice sessions are not days, devices are unknown (native sample rate is only a proxy), sentences differ between sessions, and 12 clips are pooled with artificial gaps; these inflate within-speaker variation relative to the app (one passage, one device). The dev speakers were used for nothing else with these measures.
