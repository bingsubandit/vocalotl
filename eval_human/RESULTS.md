# Results: human-label evaluation (one scoring run, 2026-12-12)

GitHub Actions run 48948644880 (commit ca2a8d7, `eval-human.yml`), the only scoring run. Frozen files verified by the workflow (`FROZEN.json` check passed); `align.bin` sha256 2ce855b2...c660a. Pre-registration: `PREREGISTRATION.md` (committed before the run). Per-utterance counts: `results/results.json` (no audio, no labels).
Read with the caveats of the pre-registration: 16 TIMIT speakers (8 F; intervals are speaker-cluster bootstraps, 10,000 resamples), MFA version possibly differs from the one behind the training labels, LibriSpeech dev/test were in MFA's training data, WORLD conditions are synthetic. MFA TextGrid times sit on a 2.5 ms-offset grid (medians of 7.5 and 10 ms are grid values). "strict" = deployed CMUdict word graph, strict; "oracle_h" / "oracle_m" = strict decode of the human / MFA phone string.

## Pre-registered predictions against results (point, range -> result as printed)
| item | prediction | result |
|---|---|---|
| PRIMARY slot midpoint-in, clean TIMIT, strict, vs human | 96.5 (94.0-98.8) | **94.3 [93.4, 95.3]**, below 95 (decision rule 1) |
| slot coverage | 98 (96-100) | 1974/2005 = 98.5 |
| label agreement in slots | 79 (72-85) | 78.5 [76.8, 80.3] |
| label-matched midpoint-in | 98 (96-99.6) | 95.5 [94.6, 96.5] (below range) |
| internal boundaries covered | 77 (70-83) | 78.7 |
| median / <=10 / <=20 / <=40 ms | 10 / 45 / 74 / 93 | 10.2 / 49.7 / 79.3 / 96.6 (<=40 above range) |
| P90 ms | 55 (38-90) | 29.0 (below range) |
| oracle_h slot midpoint-in / <=20 | 96 (92-98.5) / 72 (62-80) | 95.2 / 80.8 (<=20 above range) |
| robust within 2 points of strict | yes | yes (79.5 vs 79.3; 94.4 vs 94.3) |
| MFA vs human <=20 / <=40 / slot mid-in | 78 (70-86) / 94 / 97.5 | 87.0 (above range) / 97.1 / 95.7 (below range) |
| vocalotl minus MFA, <=20 / slot mid-in | -4 (-12..+2) / -1 (-4..+1) | -7.7 [-9.4, -6.2] / -1.4 [-2.6, -0.2] |
| vocalotl vs MFA <=20 (clean TIMIT) | 85 (78-91) | 87.4 |
| optimism <=20 / slot mid-in | +9 (+3..+15) / +1 (-1..+3) | +8.2 [6.4, 10.1] / +2.5 [1.4, 3.7] |
| F0 bands slot mid-in 0-150 / 150-200 / 200+ | 97 / 96 / 96 | 94.4 / 95.2 / 92.7 [91.7, 93.5] |
| phone chain <=20 / slot mid-in | 62 / 93.5 | 70.3 / 91.2 |
| +4 st <=20 / slot mid-in | 2 pts lower / 96 | 0.7 pts lower (78.6) / 94.1 |
| +8 st <=20 / slot mid-in | 5 pts lower / 94 | no drop (78.8) / 93.9; MFA at +8: 96.1 (pred 95) |
| Hillenbrand slot midpoint-in men / women / children | 99 / 99 / 98 | 100.0 / 100.0 / 100.0 (boys, girls) |
| Hillenbrand edge median / <=20 / <=40 / purity | 22 ms / 48 / 76 / 82 | 6.5 ms / 92.1 / 98.5 / 96.2 (the nucleus matches the phone edges far better than predicted) |
| Hillenbrand phone chain slot mid-in | 3 pts lower | 0.4 pts lower (99.6) |

## Decision rules applied
1. Primary 94.3 < 95: **rule 1 applies** (vowel-interval work on non-locked data only; not started by this agent, for the lead). Weakest vowels (clean, strict): ih 90.7, ah 92.2, er 93.7 (reduced vowels sit in the slots).
2. n/a. 3. Optimism <=20 ms lower bound 6.4 > 5: the README's 87.4% is to be flagged as optimistic for hand boundaries. 4. Not met (clean primary is below 95 already; Hillenbrand women and children 100.0). 5. Not met (vocalotl minus MFA on slot midpoint-in: [-2.6, -0.2], upper bound above -1).

## Printed output (as printed by the run)

align.bin sha256 2ce855b232778297be4b10c4c7e95812e1e3b1690440eeef47505f74364c660a
strict params: alpha=0.5 d=4; robust params: alpha=0.5 d=4 skip=16 rep=12 garb=2.0 enter=12
TIMIT: 160 utterances, 1394 words, 0 not in CMUdict (left out of the score)

### TIMIT sample (TIMIT phone labels mapped to the 39 classes)
MFA TextGrids read: clean 160/160, phone 155/160, p4 160/160, p8 160/160

#### timit, condition clean

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3663/4653 (78.7%) | 10.2 [10.0, 10.9] | 29.0 [27.4, 30.0] | 49.7 [47.3, 52.2] | 79.3 [77.3, 81.0] | 96.6 [96.0, 97.2] | 1974/2005 | 94.3 [93.4, 95.3] | 78.5 [76.8, 80.3] | 1557 | 95.5 [94.6, 96.5] | 84.5 [83.5, 85.6] |
| strict | mfa | 160 | 4713/4961 (95.0%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 22.5] | 58.4 [56.4, 60.3] | 87.4 [85.8, 88.9] | 96.9 [95.8, 97.7] | 2026/2027 | 96.8 [95.7, 97.8] | 94.5 [93.7, 95.1] | 1914 | 97.1 [95.8, 98.1] | 88.4 [87.3, 89.4] |
| robust | human | 160 | 3644/4653 (78.3%) | 10.1 [10.0, 10.7] | 28.6 [27.0, 30.0] | 50.0 [47.6, 52.3] | 79.5 [77.7, 81.2] | 96.6 [96.0, 97.2] | 1961/2005 | 94.4 [93.5, 95.4] | 78.7 [77.1, 80.4] | 1551 | 95.6 [94.7, 96.6] | 84.5 [83.4, 85.5] |
| robust | mfa | 160 | 4666/4961 (94.1%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 22.5] | 58.6 [56.7, 60.4] | 87.7 [86.2, 89.1] | 97.0 [96.0, 97.7] | 2010/2027 | 97.0 [96.0, 97.8] | 94.4 [93.7, 95.1] | 1898 | 97.2 [96.1, 98.1] | 88.3 [87.2, 89.3] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 10.0 [10.0, 10.2] | 27.5 [26.3, 29.1] | 51.5 [49.7, 53.3] | 80.8 [79.3, 82.3] | 96.6 [96.0, 97.2] | 2005/2005 | 95.2 [94.4, 95.9] | 100.0 [100.0, 100.0] | 2005 | 95.2 [94.4, 95.9] | 84.7 [83.6, 85.8] |
| oracle_h | mfa | 160 | 3434/4961 (69.2%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 22.5] | 59.2 [57.3, 61.0] | 88.1 [86.6, 89.4] | 97.4 [96.7, 98.1] | 1951/2027 | 96.8 [95.7, 97.6] | 76.6 [74.8, 78.3] | 1501 | 98.1 [97.0, 99.1] | 87.6 [86.5, 88.7] |
| oracle_m | human | 160 | 3559/4653 (76.5%) | 10.0 [10.0, 10.6] | 28.4 [26.8, 30.0] | 50.2 [48.0, 52.6] | 79.7 [78.0, 81.3] | 96.5 [95.9, 97.2] | 1951/2005 | 94.2 [93.2, 95.2] | 76.6 [74.8, 78.3] | 1501 | 95.5 [94.4, 96.6] | 83.9 [82.4, 85.3] |
| oracle_m | mfa | 160 | 4961/4961 (100.0%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 58.0 [56.2, 59.7] | 86.9 [85.3, 88.4] | 96.7 [95.6, 97.5] | 2027/2027 | 96.7 [95.6, 97.7] | 100.0 [100.0, 100.0] | 2027 | 96.7 [95.6, 97.7] | 87.5 [86.0, 88.9] |
| mfa | human | 160 | 3559/4592 (77.5%) | 7.5 [7.4, 7.5] | 22.6 [22.5, 24.6] | 63.9 [61.4, 66.2] | 87.0 [85.7, 88.1] | 97.1 [96.2, 97.8] | 1951/1982 | 95.7 [94.5, 96.9] | 76.6 [74.8, 78.3] | 1501 | 96.2 [95.1, 97.3] | 86.9 [85.3, 88.1] |

paired strict vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.7 pts [-9.4, -6.2]; bd_le40 -0.5 pts [-1.5, 0.6]; slot_mid_in -1.4 pts [-2.6, -0.2]; vow_mid_in -0.7 pts [-1.7, 0.2]; bd_med_ms +2.7 ms [2.5, 3.4]
paired robust vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.4 pts [-9.0, -6.0]; bd_le40 -0.5 pts [-1.4, 0.6]; slot_mid_in -1.3 pts [-2.4, -0.2]; vow_mid_in -0.6 pts [-1.6, 0.3]; bd_med_ms +2.6 ms [2.5, 3.2]
paired oracle_m vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.2 pts [-8.6, -6.0]; bd_le40 -0.6 pts [-1.5, 0.5]; slot_mid_in -1.5 pts [-2.7, -0.5]; vow_mid_in -0.7 pts [-1.7, 0.3]; bd_med_ms +2.5 ms [2.5, 3.1]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +8.2 pts [6.4, 10.1]; bd_le40 +0.3 pts [-1.0, 1.4]; slot_mid_in +2.5 pts [1.4, 3.7]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +8.1 pts [6.5, 10.0]; bd_le40 +0.4 pts [-0.9, 1.4]; slot_mid_in +2.6 pts [1.4, 3.7]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.2 pts [5.6, 9.0]; bd_le40 +0.2 pts [-1.0, 1.1]; slot_mid_in +2.6 pts [1.3, 3.9]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 79.9 [77.6, 82.0], slot mid-in 94.3 [92.8, 95.9] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 78.6 [75.5, 81.1], slot mid-in 94.4 [93.4, 95.4] (981 slots)
- f0 0-150 Hz: 8 speakers, 80 utts, <=20 ms 78.6 [75.6, 81.1], slot mid-in 94.4 [93.4, 95.4] (981 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 80.1 [77.3, 83.0], slot mid-in 95.2 [93.2, 97.3] (610 slots)
- f0 200+ Hz: 3 speakers, 30 utts, <=20 ms 79.5 [75.2, 82.8], slot mid-in 92.7 [91.7, 93.5] (383 slots)
- by vowel (n, mid-in %, purity %): aa 89 96.6 86.7; ae 142 97.2 92.9; ah 166 92.2 81.6; ao 92 96.7 81.2; aw 21 100.0 94.5; ay 91 98.9 91.9; eh 73 95.9 89.0; er 111 93.7 79.0; ey 81 100.0 91.9; ih 246 90.7 78.1; iy 235 96.6 83.3; ow 82 96.3 90.0; oy 29 100.0 80.3; uh 7 85.7 86.9; uw 92 98.9 86.4
- by boundary class (n, median ms, <=20 %, <=40 %): F-F 33 14.0 72.7 100.0; F-L 45 19.1 66.7 91.1; F-N 23 12.5 78.3 91.3; F-S 125 6.9 89.6 97.6; F-V 352 10.0 88.1 99.1; L-F 31 11.2 80.6 96.8; L-L 31 14.1 67.7 100.0; L-N 11 10.0 81.8 100.0; L-S 64 6.7 87.5 96.9; L-V 415 13.1 68.2 93.7; N-F 70 10.0 77.1 98.6; N-L 32 16.0 62.5 100.0; N-N 6 21.2 50.0 100.0; N-S 116 10.9 77.6 96.6; N-V 175 10.0 79.4 99.4; S-F 118 14.3 67.8 90.7; S-L 173 17.2 61.3 97.1; S-N 31 11.3 71.0 96.8; S-S 46 33.4 30.4 65.2; S-V 400 10.0 88.8 99.2; V-F 366 7.5 90.4 99.5; V-L 268 13.2 70.5 90.7; V-N 267 10.6 80.1 98.5; V-S 405 9.0 90.4 99.5; V-V 60 18.5 53.3 85.0
- by speaker (<=20 ms %, vowel mid-in %): dr1-fvmh0 75.2 93.5; dr1-mcpm0 69.9 92.1; dr2-faem0 80.7 94.0; dr2-marc0 77.7 93.0; dr3-falk0 83.8 98.4; dr3-madc0 82.2 96.9; dr4-falr0 82.8 93.0; dr4-maeb0 81.1 96.0; dr5-ftlg0 77.0 97.6; dr5-mbgt0 79.0 93.8; dr6-fapb0 75.7 93.4; dr6-mbma1 74.1 95.3; dr7-fblv0 83.4 92.6; dr7-madd0 83.1 94.3; dr8-fbcg1 80.4 91.7; dr8-mbcg0 80.5 93.5
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 74.1, <=40 ms 92.4, median 11.5 ms over 8916 edges
- edges next to silence or gaps (not in the boundary columns): 654 scored, <=20 ms 24.2, <=40 ms 48.5, median 42.2 ms
- /s/ purity 90.5 over 235 tokens

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 86.5 [84.5, 88.3], slot mid-in 95.2 [93.5, 96.9] (984 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 87.4 [86.1, 88.8], slot mid-in 96.2 [94.8, 97.7] (967 slots)
- f0 0-150 Hz: 8 speakers, 80 utts, <=20 ms 87.4 [86.1, 88.9], slot mid-in 96.2 [94.8, 97.7] (967 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 85.2 [83.0, 87.5], slot mid-in 94.7 [92.9, 96.6] (601 slots)
- f0 200+ Hz: 3 speakers, 30 utts, <=20 ms 88.7 [87.7, 89.7], slot mid-in 96.1 [92.4, 99.2] (383 slots)
- by vowel (n, mid-in %, purity %): aa 99 91.9 85.3; ae 140 99.3 94.0; ah 164 96.3 85.0; ao 43 90.7 77.8; aw 21 100.0 96.2; ay 89 98.9 93.4; eh 72 97.2 89.6; er 111 97.3 84.7; ey 79 98.7 91.4; ih 244 91.4 80.5; iy 232 98.3 86.5; ow 82 98.8 90.9; oy 29 96.6 83.4; uh 8 87.5 81.8; uw 88 96.6 89.4
- by boundary class (n, median ms, <=20 %, <=40 %): F-F 33 12.1 75.8 100.0; F-L 43 10.0 93.0 100.0; F-N 23 9.0 91.3 95.7; F-S 122 5.7 85.2 91.8; F-V 345 4.2 96.8 99.7; L-F 30 7.0 100.0 100.0; L-L 31 14.7 71.0 93.5; L-N 12 4.1 100.0 100.0; L-S 62 5.2 98.4 98.4; L-V 404 11.4 76.7 95.0; N-F 70 7.3 87.1 100.0; N-L 32 9.2 75.0 93.8; N-N 5 14.2 80.0 100.0; N-S 115 8.2 87.8 98.3; N-V 170 7.5 94.7 98.8; S-F 117 10.6 76.9 94.9; S-L 171 10.0 92.4 98.8; S-N 31 7.5 93.5 100.0; S-S 45 23.1 28.9 97.8; S-V 393 4.7 96.7 98.0; V-F 356 7.6 87.9 98.9; V-L 246 14.3 63.4 87.4; V-N 262 7.0 95.0 98.9; V-S 390 6.3 93.1 98.7; V-V 51 12.8 66.7 94.1
- by speaker (<=20 ms %, vowel mid-in %): dr1-fvmh0 87.7 99.2; dr1-mcpm0 85.3 94.5; dr2-faem0 86.1 94.0; dr2-marc0 86.0 93.9; dr3-falk0 87.5 95.8; dr3-madc0 86.4 95.2; dr4-falr0 89.7 96.9; dr4-maeb0 85.6 97.6; dr5-ftlg0 81.8 97.6; dr5-mbgt0 91.2 97.6; dr6-fapb0 82.6 91.6; dr6-mbma1 86.4 100.0; dr7-fblv0 88.2 94.1; dr7-madd0 89.2 93.5; dr8-fbcg1 88.8 92.4; dr8-mbcg0 88.8 96.7
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 82.5, <=40 ms 94.9, median 7.5 ms over 8740 edges
- edges next to silence or gaps (not in the boundary columns): 634 scored, <=20 ms 37.2, <=40 ms 74.9, median 26.7 ms
- /s/ purity 90.9 over 232 tokens

#### timit, condition phone

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3652/4653 (78.5%) | 12.5 [11.9, 13.1] | 36.4 [34.9, 40.0] | 43.9 [42.3, 45.5] | 70.3 [68.0, 72.5] | 92.1 [90.6, 93.5] | 1973/2005 | 91.2 [89.4, 92.7] | 78.2 [76.2, 80.2] | 1550 | 93.7 [92.4, 94.9] | 80.8 [78.6, 82.7] |
| strict | mfa | 160 | 4704/4961 (94.8%) | 12.5 [7.5, 12.5] | 32.5 [27.5, 37.5] | 49.6 [47.2, 52.0] | 77.4 [75.0, 79.7] | 92.7 [91.0, 94.3] | 2024/2027 | 93.6 [91.8, 95.1] | 94.3 [93.2, 95.2] | 1908 | 93.9 [92.1, 95.4] | 83.2 [81.0, 85.2] |
| robust | human | 160 | 3580/4653 (76.9%) | 12.5 [11.9, 13.1] | 36.4 [34.7, 40.0] | 43.9 [42.2, 45.6] | 70.3 [67.8, 72.6] | 92.0 [90.3, 93.5] | 1933/2005 | 91.1 [89.4, 92.6] | 78.5 [76.4, 80.6] | 1524 | 93.2 [91.8, 94.6] | 80.2 [77.7, 82.4] |
| robust | mfa | 160 | 4593/4961 (92.6%) | 12.5 [7.5, 12.5] | 32.5 [27.5, 37.5] | 49.9 [47.5, 52.3] | 77.6 [75.3, 79.8] | 92.6 [90.8, 94.2] | 1983/2027 | 93.4 [91.6, 95.0] | 94.3 [93.2, 95.2] | 1869 | 93.7 [92.0, 95.3] | 82.7 [80.3, 84.8] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 12.1 [11.6, 12.5] | 36.0 [34.2, 39.4] | 44.8 [43.4, 46.2] | 72.0 [69.9, 74.0] | 92.3 [90.9, 93.6] | 2005/2005 | 92.4 [91.1, 93.7] | 100.0 [100.0, 100.0] | 2005 | 92.4 [91.1, 93.7] | 81.1 [79.1, 82.8] |
| oracle_h | mfa | 160 | 3434/4961 (69.2%) | 12.5 [7.5, 12.5] | 32.5 [32.5, 37.5] | 49.7 [48.1, 51.4] | 77.5 [75.3, 79.4] | 92.6 [91.1, 94.0] | 1951/2027 | 93.7 [92.0, 95.1] | 76.6 [74.8, 78.4] | 1501 | 95.7 [94.1, 97.0] | 82.4 [80.4, 84.2] |
| oracle_m | human | 160 | 3559/4653 (76.5%) | 12.5 [11.9, 12.9] | 36.8 [35.0, 40.0] | 44.0 [42.4, 45.6] | 70.7 [68.6, 72.8] | 91.9 [90.4, 93.3] | 1951/2005 | 91.0 [89.4, 92.5] | 76.6 [74.8, 78.4] | 1501 | 93.4 [91.9, 94.8] | 80.2 [77.6, 82.4] |
| oracle_m | mfa | 160 | 4961/4961 (100.0%) | 12.5 [7.5, 12.5] | 32.5 [32.5, 37.5] | 49.0 [46.8, 51.0] | 76.8 [74.3, 79.0] | 92.1 [90.3, 93.7] | 2027/2027 | 93.3 [91.4, 94.9] | 100.0 [100.0, 100.0] | 2027 | 93.3 [91.4, 94.9] | 82.5 [79.9, 84.8] |
| mfa | human | 155 | 3396/4418 (76.9%) | 11.2 [10.2, 12.5] | 54.6 [47.5, 62.4] | 47.0 [44.4, 49.6] | 71.7 [68.8, 74.6] | 86.2 [84.2, 88.3] | 1879/1909 | 86.9 [84.4, 89.4] | 76.0 [74.3, 77.7] | 1436 | 89.6 [87.4, 91.8] | 78.1 [75.4, 80.6] |

paired strict vs human minus mfa vs human (155 utts, A - B): bd_le20 -1.0 pts [-3.3, 1.3]; bd_le40 +6.1 pts [4.5, 7.7]; slot_mid_in +4.1 pts [2.1, 6.0]; vow_mid_in +4.0 pts [2.1, 5.8]; bd_med_ms +1.1 ms [0.0, 1.8]
paired robust vs human minus mfa vs human (155 utts, A - B): bd_le20 -1.0 pts [-3.2, 1.3]; bd_le40 +6.0 pts [4.4, 7.6]; slot_mid_in +4.0 pts [2.3, 5.7]; vow_mid_in +3.5 pts [2.0, 5.0]; bd_med_ms +1.1 ms [0.0, 1.8]
paired oracle_m vs human minus mfa vs human (155 utts, A - B): bd_le20 -0.6 pts [-2.7, 1.6]; bd_le40 +5.9 pts [4.4, 7.4]; slot_mid_in +3.9 pts [1.8, 6.0]; vow_mid_in +3.8 pts [1.7, 5.7]; bd_med_ms +1.1 ms [-0.0, 1.8]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.2 pts [5.5, 8.8]; bd_le40 +0.6 pts [-0.7, 1.8]; slot_mid_in +2.4 pts [1.4, 3.4]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.3 pts [5.7, 9.0]; bd_le40 +0.6 pts [-0.7, 1.7]; slot_mid_in +2.3 pts [1.3, 3.3]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +6.1 pts [4.5, 7.7]; bd_le40 +0.2 pts [-1.1, 1.2]; slot_mid_in +2.4 pts [1.2, 3.7]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 70.7 [67.7, 73.6], slot mid-in 91.8 [90.3, 93.5] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 69.9 [66.3, 73.1], slot mid-in 90.5 [87.3, 92.9] (980 slots)
- f0 0-150 Hz: 8 speakers, 80 utts, <=20 ms 69.9 [66.4, 73.1], slot mid-in 90.5 [87.3, 92.9] (980 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 71.2 [67.1, 75.0], slot mid-in 92.6 [90.5, 94.8] (610 slots)
- f0 200+ Hz: 3 speakers, 30 utts, <=20 ms 69.7 [65.2, 72.1], slot mid-in 90.6 [88.6, 92.4] (383 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 77 utts, <=20 ms 70.2 [66.2, 74.3], slot mid-in 87.0 [84.1, 90.0] (940 slots)
- sex M: 8 speakers, 78 utts, <=20 ms 73.2 [69.5, 77.0], slot mid-in 86.8 [82.6, 90.7] (939 slots)
- f0 0-150 Hz: 8 speakers, 78 utts, <=20 ms 73.2 [69.5, 77.0], slot mid-in 86.8 [82.7, 90.8] (939 slots)
- f0 150-200 Hz: 5 speakers, 49 utts, <=20 ms 68.9 [64.9, 72.3], slot mid-in 87.2 [83.3, 90.3] (587 slots)
- f0 200+ Hz: 3 speakers, 28 utts, <=20 ms 72.6 [63.5, 81.6], slot mid-in 86.7 [82.6, 93.9] (353 slots)

#### timit, condition p4

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3659/4653 (78.6%) | 10.0 [10.0, 10.6] | 29.4 [27.7, 30.0] | 50.6 [48.2, 52.8] | 78.6 [76.8, 80.4] | 96.3 [95.7, 96.9] | 1974/2005 | 94.1 [93.2, 95.1] | 78.4 [76.5, 80.3] | 1554 | 95.0 [94.3, 95.9] | 83.9 [82.7, 85.1] |
| strict | mfa | 160 | 4716/4961 (95.1%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 58.4 [56.3, 60.4] | 86.8 [85.2, 88.2] | 96.8 [95.8, 97.7] | 2025/2027 | 96.7 [95.6, 97.7] | 94.5 [93.6, 95.3] | 1914 | 97.1 [96.1, 98.1] | 87.2 [86.1, 88.2] |
| robust | human | 160 | 3648/4653 (78.4%) | 10.0 [10.0, 10.6] | 29.3 [27.6, 30.0] | 50.7 [48.5, 52.9] | 78.8 [77.1, 80.4] | 96.3 [95.7, 96.9] | 1963/2005 | 94.2 [93.3, 95.1] | 78.7 [77.0, 80.5] | 1552 | 95.2 [94.4, 96.1] | 83.8 [82.6, 84.9] |
| robust | mfa | 160 | 4682/4961 (94.4%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 22.5] | 58.7 [56.7, 60.6] | 86.9 [85.4, 88.2] | 96.9 [95.9, 97.7] | 2013/2027 | 96.7 [95.5, 97.7] | 94.5 [93.7, 95.3] | 1903 | 97.1 [96.1, 98.0] | 87.1 [85.9, 88.1] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 10.0 [10.0, 10.0] | 28.1 [26.9, 29.5] | 52.4 [50.9, 53.9] | 80.4 [78.9, 81.7] | 96.4 [95.8, 97.1] | 2005/2005 | 94.9 [94.0, 95.8] | 100.0 [100.0, 100.0] | 2005 | 94.9 [94.0, 95.8] | 84.1 [82.9, 85.2] |
| oracle_h | mfa | 160 | 3434/4961 (69.2%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 58.8 [57.0, 60.5] | 87.1 [85.5, 88.6] | 97.4 [96.7, 98.1] | 1951/2027 | 96.9 [95.8, 97.9] | 76.6 [74.8, 78.3] | 1501 | 98.1 [96.9, 99.1] | 86.5 [85.4, 87.5] |
| oracle_m | human | 160 | 3559/4653 (76.5%) | 10.0 [10.0, 10.4] | 29.0 [27.5, 30.0] | 51.2 [49.0, 53.4] | 79.2 [77.5, 80.7] | 96.3 [95.7, 97.0] | 1951/2005 | 94.0 [93.0, 95.0] | 76.6 [74.8, 78.3] | 1501 | 94.9 [94.1, 95.8] | 83.4 [81.9, 84.8] |
| oracle_m | mfa | 160 | 4961/4961 (100.0%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 58.1 [56.3, 59.9] | 86.3 [84.8, 87.7] | 96.6 [95.6, 97.5] | 2027/2027 | 96.8 [95.7, 97.7] | 100.0 [100.0, 100.0] | 2027 | 96.8 [95.7, 97.7] | 86.6 [85.3, 87.9] |
| mfa | human | 160 | 3552/4592 (77.4%) | 7.5 [7.5, 7.5] | 22.7 [22.5, 24.8] | 63.5 [61.2, 65.9] | 86.7 [85.3, 88.0] | 97.0 [96.2, 97.7] | 1951/1982 | 95.2 [94.0, 96.3] | 76.4 [74.6, 78.2] | 1498 | 95.8 [94.6, 96.9] | 85.9 [84.4, 87.1] |

paired strict vs human minus mfa vs human (160 utts, A - B): bd_le20 -8.1 pts [-9.7, -6.5]; bd_le40 -0.7 pts [-1.7, 0.4]; slot_mid_in -1.1 pts [-2.2, 0.1]; vow_mid_in -0.7 pts [-1.6, 0.2]; bd_med_ms +2.5 ms [2.5, 3.1]
paired robust vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.9 pts [-9.4, -6.4]; bd_le40 -0.7 pts [-1.7, 0.4]; slot_mid_in -1.0 pts [-2.1, 0.1]; vow_mid_in -0.6 pts [-1.5, 0.4]; bd_med_ms +2.5 ms [2.5, 3.1]
paired oracle_m vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.5 pts [-8.9, -6.2]; bd_le40 -0.7 pts [-1.6, 0.4]; slot_mid_in -1.2 pts [-2.3, 0.0]; vow_mid_in -0.9 pts [-2.0, 0.3]; bd_med_ms +2.5 ms [2.5, 2.9]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +8.2 pts [6.6, 9.9]; bd_le40 +0.5 pts [-0.7, 1.5]; slot_mid_in +2.6 pts [1.5, 3.7]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +8.1 pts [6.5, 9.8]; bd_le40 +0.6 pts [-0.7, 1.6]; slot_mid_in +2.5 pts [1.3, 3.6]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.1 pts [5.5, 8.9]; bd_le40 +0.2 pts [-0.9, 1.2]; slot_mid_in +2.8 pts [1.5, 4.1]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 79.5 [77.2, 81.7], slot mid-in 93.9 [92.5, 95.3] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 77.7 [74.9, 80.2], slot mid-in 94.4 [93.1, 95.5] (981 slots)
- f0 0-150 Hz: 4 speakers, 40 utts, <=20 ms 79.0 [77.5, 80.6], slot mid-in 95.8 [94.8, 96.6] (502 slots)
- f0 150-200 Hz: 4 speakers, 40 utts, <=20 ms 76.4 [71.3, 81.6], slot mid-in 92.9 [91.7, 94.0] (479 slots)
- f0 200+ Hz: 8 speakers, 80 utts, <=20 ms 79.5 [77.2, 81.7], slot mid-in 93.9 [92.5, 95.3] (993 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 86.5 [84.1, 88.7], slot mid-in 94.7 [93.1, 96.2] (984 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 86.9 [85.6, 88.2], slot mid-in 95.7 [94.1, 97.3] (967 slots)
- f0 0-150 Hz: 4 speakers, 40 utts, <=20 ms 86.6 [85.2, 88.0], slot mid-in 96.8 [95.0, 99.0] (493 slots)
- f0 150-200 Hz: 4 speakers, 40 utts, <=20 ms 87.2 [84.8, 89.3], slot mid-in 94.5 [92.5, 96.8] (474 slots)
- f0 200+ Hz: 8 speakers, 80 utts, <=20 ms 86.5 [84.1, 88.7], slot mid-in 94.7 [93.0, 96.1] (984 slots)

#### timit, condition p8

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3667/4653 (78.8%) | 10.2 [10.0, 10.8] | 28.9 [27.6, 30.0] | 49.8 [47.6, 52.1] | 78.8 [77.2, 80.3] | 96.4 [95.7, 97.1] | 1974/2005 | 93.9 [92.7, 95.0] | 78.5 [76.6, 80.3] | 1556 | 95.1 [94.2, 96.1] | 83.6 [82.5, 84.8] |
| strict | mfa | 160 | 4706/4961 (94.9%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 57.9 [56.2, 59.6] | 86.2 [84.7, 87.6] | 96.8 [95.7, 97.7] | 2025/2027 | 96.7 [95.6, 97.6] | 94.4 [93.7, 95.0] | 1911 | 97.1 [96.0, 98.0] | 86.9 [85.9, 87.9] |
| robust | human | 160 | 3651/4653 (78.5%) | 10.1 [10.0, 10.8] | 28.6 [27.5, 30.0] | 49.9 [47.7, 52.2] | 79.0 [77.4, 80.5] | 96.5 [95.8, 97.2] | 1963/2005 | 93.9 [92.8, 95.1] | 78.7 [76.9, 80.4] | 1551 | 95.2 [94.3, 96.2] | 83.6 [82.5, 84.7] |
| robust | mfa | 160 | 4671/4961 (94.2%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 58.2 [56.6, 59.9] | 86.4 [85.0, 87.7] | 96.9 [95.8, 97.8] | 2013/2027 | 96.6 [95.6, 97.6] | 94.3 [93.7, 95.0] | 1899 | 97.0 [96.0, 97.9] | 86.9 [85.9, 87.8] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 10.0 [10.0, 10.0] | 28.2 [26.9, 29.6] | 51.7 [50.1, 53.3] | 80.4 [79.0, 81.7] | 96.5 [95.8, 97.3] | 2005/2005 | 94.9 [94.1, 95.7] | 100.0 [100.0, 100.0] | 2005 | 94.9 [94.1, 95.7] | 83.8 [82.7, 84.8] |
| oracle_h | mfa | 160 | 3434/4961 (69.2%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 58.3 [56.8, 59.9] | 86.2 [84.7, 87.7] | 97.3 [96.5, 98.0] | 1951/2027 | 96.5 [95.5, 97.3] | 76.6 [74.9, 78.3] | 1501 | 97.8 [96.6, 98.9] | 86.1 [85.1, 87.1] |
| oracle_m | human | 160 | 3559/4653 (76.5%) | 10.0 [10.0, 10.6] | 28.5 [27.5, 30.0] | 50.6 [48.5, 52.8] | 79.3 [77.8, 80.7] | 96.3 [95.5, 97.1] | 1951/2005 | 93.8 [92.6, 94.9] | 76.6 [74.9, 78.3] | 1501 | 95.1 [94.0, 96.1] | 83.2 [82.0, 84.6] |
| oracle_m | mfa | 160 | 4961/4961 (100.0%) | 7.5 [7.5, 7.5] | 22.5 [22.5, 27.5] | 57.7 [56.3, 59.2] | 85.9 [84.3, 87.3] | 96.6 [95.5, 97.5] | 2027/2027 | 96.8 [95.8, 97.7] | 100.0 [100.0, 100.0] | 2027 | 96.8 [95.8, 97.7] | 86.4 [85.2, 87.7] |
| mfa | human | 160 | 3551/4592 (77.3%) | 7.5 [7.5, 7.5] | 22.7 [22.5, 24.5] | 63.0 [60.6, 65.3] | 86.7 [85.5, 87.9] | 97.3 [96.8, 97.8] | 1951/1982 | 96.1 [95.1, 97.1] | 76.3 [74.4, 78.1] | 1496 | 96.9 [96.0, 97.7] | 86.3 [85.4, 87.1] |

paired strict vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.9 pts [-9.5, -6.4]; bd_le40 -0.9 pts [-1.7, -0.1]; slot_mid_in -2.2 pts [-3.2, -1.2]; vow_mid_in -1.7 pts [-2.7, -0.8]; bd_med_ms +2.7 ms [2.5, 3.3]
paired robust vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.7 pts [-9.3, -6.2]; bd_le40 -0.8 pts [-1.6, -0.0]; slot_mid_in -2.2 pts [-3.2, -1.1]; vow_mid_in -1.6 pts [-2.5, -0.8]; bd_med_ms +2.6 ms [2.5, 3.3]
paired oracle_m vs human minus mfa vs human (160 utts, A - B): bd_le20 -7.4 pts [-8.7, -6.2]; bd_le40 -1.0 pts [-1.7, -0.2]; slot_mid_in -2.3 pts [-3.4, -1.2]; vow_mid_in -1.8 pts [-2.8, -0.8]; bd_med_ms +2.5 ms [2.5, 3.1]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.4 pts [6.0, 8.9]; bd_le40 +0.4 pts [-1.1, 1.5]; slot_mid_in +2.8 pts [1.6, 4.0]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.4 pts [6.1, 8.9]; bd_le40 +0.4 pts [-1.1, 1.6]; slot_mid_in +2.7 pts [1.4, 3.9]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +6.6 pts [5.1, 8.2]; bd_le40 +0.3 pts [-1.0, 1.4]; slot_mid_in +3.0 pts [1.7, 4.3]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 79.0 [77.0, 80.9], slot mid-in 93.7 [92.1, 95.4] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 78.7 [76.0, 80.8], slot mid-in 94.1 [92.4, 95.6] (981 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 80.6 [78.6, 82.0], slot mid-in 95.2 [93.8, 96.5] (625 slots)
- f0 200+ Hz: 11 speakers, 110 utts, <=20 ms 78.0 [75.9, 79.9], slot mid-in 93.3 [91.9, 94.7] (1349 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 86.4 [84.4, 88.2], slot mid-in 96.2 [95.2, 97.3] (984 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 87.1 [85.8, 88.6], slot mid-in 96.0 [94.3, 97.6] (967 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 86.7 [85.5, 88.0], slot mid-in 96.6 [94.7, 98.7] (616 slots)
- f0 200+ Hz: 11 speakers, 110 utts, <=20 ms 86.7 [85.0, 88.3], slot mid-in 95.9 [94.8, 96.9] (1335 slots)

### Hillenbrand et al. 1995 /hVd/ (hand-measured vowel start and end; strict graph "hh V d")
MFA TextGrids read: clean 1668/1668, phone 1668/1668

#### hillenbrand, condition clean

| system | ref | utts | vowel edges (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 1668 | 3336/3336 (100.0%) | 6.5 [6.5, 7.5] | 18.5 [17.5, 19.5] | 66.6 [64.9, 68.3] | 92.1 [91.1, 93.0] | 98.5 [98.1, 99.0] | 1668/1668 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 1668 | 100.0 [100.0, 100.0] | 96.2 [95.9, 96.4] |
| strict | mfa | 1668 | 3336/3336 (100.0%) | 17.5 [17.5, 17.5] | 32.5 [32.5, 37.5] | 34.2 [31.9, 36.6] | 65.9 [63.3, 68.3] | 93.2 [92.1, 94.2] | 1668/1668 | 99.9 [99.7, 100.0] | 100.0 [100.0, 100.0] | 1668 | 99.9 [99.7, 100.0] | 96.7 [96.4, 97.0] |
| mfa | human | 1668 | 3336/3336 (100.0%) | 10.0 [9.0, 10.0] | 20.0 [19.0, 20.0] | 54.3 [52.5, 56.2] | 91.6 [90.4, 92.7] | 99.5 [99.3, 99.7] | 1668/1668 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 1668 | 100.0 [100.0, 100.0] | 94.9 [94.7, 95.1] |

paired strict vs human minus mfa vs human (1668 utts, A - B): edge_le20 +0.5 pts [-1.0, 1.9]; edge_le40 -1.0 pts [-1.4, -0.5]; slot_mid_in +0.0 pts [0.0, 0.0]; vow_mid_in +0.0 pts [0.0, 0.0]; edge_med_ms -3.5 ms [-3.5, -1.5]
paired optimism of strict = (vs MFA clean) minus (vs human) (1668 utts, A - B): edge_le20 -26.2 pts [-29.0, -23.5]; edge_le40 -5.4 pts [-6.4, -4.3]; slot_mid_in -0.1 pts [-0.3, 0.0]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 91.7 [89.7, 93.7], slot mid-in 100.0 [100.0, 100.0] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 88.8 [85.1, 92.3], slot mid-in 100.0 [100.0, 100.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 92.9 [91.3, 94.4], slot mid-in 100.0 [100.0, 100.0] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 92.9 [91.4, 94.3], slot mid-in 100.0 [100.0, 100.0] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 92.6 [91.0, 94.1], slot mid-in 100.0 [100.0, 100.0] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 94.0 [92.1, 95.9], slot mid-in 100.0 [100.0, 100.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 91.5 [90.1, 92.7], slot mid-in 100.0 [100.0, 100.0] (1012 slots)
- by vowel (n, mid-in %, purity %): aa 139 100.0 96.5; ae 139 100.0 96.0; ah 139 100.0 98.0; ao 139 100.0 95.9; eh 139 100.0 97.7; er 139 100.0 97.3; ey 139 100.0 94.7; ih 139 100.0 96.7; iy 139 100.0 94.2; ow 139 100.0 95.3; uh 139 100.0 97.3; uw 139 100.0 96.2
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 92.1, <=40 ms 98.5, median 6.5 ms over 3336 edges
- edges next to silence or gaps (not in the boundary columns): 3336 scored, <=20 ms 92.1, <=40 ms 98.5, median 6.5 ms
- /s/ purity n/a over 0 tokens

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 94.9 [92.9, 96.8], slot mid-in 100.0 [100.0, 100.0] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 91.7 [89.3, 93.9], slot mid-in 100.0 [100.0, 100.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 93.8 [92.1, 95.4], slot mid-in 100.0 [100.0, 100.0] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 87.7 [85.2, 89.9], slot mid-in 100.0 [100.0, 100.0] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 94.4 [92.6, 96.1], slot mid-in 100.0 [100.0, 100.0] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 89.4 [85.6, 92.8], slot mid-in 100.0 [100.0, 100.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 90.9 [89.3, 92.3], slot mid-in 100.0 [100.0, 100.0] (1012 slots)
- by vowel (n, mid-in %, purity %): aa 139 100.0 96.0; ae 139 100.0 95.3; ah 139 100.0 96.2; ao 139 100.0 96.5; eh 139 100.0 96.1; er 139 100.0 95.1; ey 139 100.0 94.8; ih 139 100.0 93.2; iy 139 100.0 93.8; ow 139 100.0 94.9; uh 139 100.0 93.4; uw 139 100.0 93.6
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 91.6, <=40 ms 99.5, median 10.0 ms over 3336 edges
- edges next to silence or gaps (not in the boundary columns): 3336 scored, <=20 ms 91.6, <=40 ms 99.5, median 10.0 ms
- /s/ purity n/a over 0 tokens

#### hillenbrand, condition phone

| system | ref | utts | vowel edges (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 1668 | 3336/3336 (100.0%) | 10.1 [9.5, 10.5] | 57.5 [49.5, 66.0] | 50.0 [48.0, 52.0] | 74.7 [72.9, 76.4] | 86.5 [85.2, 87.8] | 1668/1668 | 99.6 [99.3, 99.9] | 100.0 [100.0, 100.0] | 1668 | 99.6 [99.3, 99.9] | 95.5 [95.1, 95.8] |
| strict | mfa | 1668 | 3336/3336 (100.0%) | 17.5 [17.5, 22.5] | 62.5 [57.5, 67.5] | 22.3 [20.7, 23.9] | 51.1 [48.7, 53.6] | 77.9 [75.8, 80.0] | 1668/1668 | 99.6 [99.3, 99.9] | 100.0 [100.0, 100.0] | 1668 | 99.6 [99.3, 99.9] | 96.1 [95.8, 96.5] |
| mfa | human | 1668 | 3336/3336 (100.0%) | 20.0 [19.0, 22.0] | 192.0 [179.0, 208.0] | 26.9 [25.1, 28.7] | 50.4 [48.2, 52.5] | 63.5 [61.5, 65.6] | 1668/1668 | 92.1 [90.6, 93.5] | 100.0 [100.0, 100.0] | 1668 | 92.1 [90.6, 93.5] | 86.8 [85.9, 87.6] |

paired strict vs human minus mfa vs human (1668 utts, A - B): edge_le20 +24.3 pts [22.2, 26.3]; edge_le40 +23.0 pts [20.9, 25.0]; slot_mid_in +7.6 pts [6.2, 9.0]; vow_mid_in +7.6 pts [6.2, 9.0]; edge_med_ms -9.9 ms [-11.5, -8.5]
paired optimism of strict = (vs MFA clean) minus (vs human) (1668 utts, A - B): edge_le20 -23.6 pts [-26.4, -20.8]; edge_le40 -8.6 pts [-10.7, -6.4]; slot_mid_in +0.0 pts [-0.2, 0.2]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 74.5 [71.8, 77.5], slot mid-in 99.1 [98.1, 100.0] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 68.6 [63.2, 73.5], slot mid-in 100.0 [100.0, 100.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 80.5 [77.7, 83.2], slot mid-in 100.0 [100.0, 100.0] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 71.7 [68.8, 74.4], slot mid-in 99.5 [98.8, 100.0] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 80.7 [77.7, 83.7], slot mid-in 100.0 [100.0, 100.0] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 72.2 [67.4, 76.8], slot mid-in 100.0 [100.0, 100.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 72.6 [70.5, 74.6], slot mid-in 99.4 [98.9, 99.8] (1012 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 49.5 [44.4, 54.6], slot mid-in 87.7 [84.0, 91.0] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 46.3 [40.4, 52.2], slot mid-in 88.2 [83.3, 93.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 55.0 [51.4, 58.6], slot mid-in 95.9 [93.9, 97.6] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 48.1 [44.8, 51.5], slot mid-in 92.5 [90.3, 94.6] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 53.2 [49.2, 57.3], slot mid-in 96.1 [93.9, 98.1] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 52.8 [46.8, 58.9], slot mid-in 94.5 [91.7, 97.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 48.6 [45.9, 51.4], slot mid-in 89.8 [87.8, 91.8] (1012 slots)
