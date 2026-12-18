align.bin sha256 1c3cf67404b295a6d6493026e59e397091156cbd49f16d00020bbea023d6508e
strict params: alpha=0.5 d=4; robust params: alpha=0.5 d=4 skip=16 rep=12 garb=2.0 enter=12
TIMIT: 160 utterances, 1394 words, 0 not in CMUdict (left out of the score)

### TIMIT sample (TIMIT phone labels mapped to the 39 classes)
MFA TextGrids read: clean 160/160, phone 155/160, p4 160/160, p8 160/160

#### timit, condition clean

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3663/4653 (78.7%) | 8.4 [7.7, 9.3] | 25.0 [24.9, 27.4] | 60.2 [57.4, 62.9] | 84.6 [83.0, 86.1] | 96.9 [96.3, 97.4] | 1973/2005 | 95.4 [94.5, 96.3] | 78.4 [76.4, 80.5] | 1554 | 95.8 [94.9, 96.8] | 86.7 [85.6, 87.8] |
| strict | mfa | 160 | 4734/4963 (95.4%) | 2.5 [2.5, 7.5] | 17.5 [12.5, 17.5] | 73.3 [71.3, 75.3] | 92.5 [91.3, 93.6] | 97.9 [97.0, 98.6] | 2025/2027 | 97.8 [96.6, 98.8] | 95.1 [94.3, 95.8] | 1925 | 98.3 [97.3, 99.2] | 91.6 [90.7, 92.4] |
| robust | human | 160 | 3642/4653 (78.3%) | 8.3 [7.6, 9.2] | 25.0 [24.8, 27.0] | 60.5 [57.7, 63.1] | 84.8 [83.3, 86.3] | 97.0 [96.4, 97.5] | 1957/2005 | 95.5 [94.6, 96.3] | 78.7 [76.8, 80.7] | 1548 | 95.7 [94.8, 96.7] | 86.6 [85.4, 87.8] |
| robust | mfa | 160 | 4685/4963 (94.4%) | 2.5 [2.5, 2.5] | 17.5 [12.5, 17.5] | 73.8 [71.7, 75.7] | 92.8 [91.5, 93.8] | 97.9 [97.0, 98.6] | 2007/2027 | 98.0 [96.9, 98.9] | 95.2 [94.4, 95.8] | 1910 | 98.4 [97.4, 99.3] | 91.5 [90.6, 92.4] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 7.8 [7.5, 8.3] | 25.0 [23.3, 25.2] | 62.2 [60.0, 64.3] | 85.9 [84.5, 87.2] | 96.9 [96.4, 97.4] | 2005/2005 | 96.1 [95.5, 96.7] | 100.0 [100.0, 100.0] | 2005 | 96.1 [95.5, 96.7] | 86.9 [85.9, 87.9] |
| oracle_h | mfa | 160 | 3436/4963 (69.2%) | 2.5 [2.5, 2.5] | 17.5 [12.5, 17.5] | 75.3 [73.6, 77.0] | 93.2 [92.1, 94.1] | 98.3 [97.6, 98.8] | 1951/2027 | 97.3 [96.5, 98.1] | 76.6 [74.8, 78.4] | 1502 | 98.7 [97.7, 99.4] | 90.5 [89.7, 91.3] |
| oracle_m | human | 160 | 3561/4653 (76.5%) | 8.1 [7.5, 8.8] | 25.0 [23.9, 26.2] | 61.3 [58.6, 63.9] | 85.5 [84.0, 86.9] | 97.1 [96.6, 97.7] | 1951/2005 | 95.3 [94.5, 96.0] | 76.6 [74.8, 78.4] | 1502 | 96.1 [95.3, 96.9] | 86.2 [84.7, 87.6] |
| oracle_m | mfa | 160 | 4963/4963 (100.0%) | 2.5 [2.5, 7.5] | 17.5 [17.5, 17.5] | 72.9 [71.0, 74.7] | 92.2 [91.0, 93.3] | 97.7 [96.8, 98.4] | 2027/2027 | 98.0 [97.0, 98.9] | 100.0 [100.0, 100.0] | 2027 | 98.0 [97.0, 98.9] | 91.0 [89.6, 92.3] |
| mfa | human | 160 | 3561/4592 (77.5%) | 7.5 [7.4, 7.5] | 22.5 [22.4, 24.6] | 64.1 [61.6, 66.5] | 87.0 [85.7, 88.2] | 97.1 [96.2, 97.9] | 1951/1982 | 95.6 [94.4, 96.8] | 76.6 [74.8, 78.4] | 1502 | 96.1 [95.0, 97.2] | 86.8 [85.3, 88.0] |

paired strict vs human minus mfa vs human (160 utts, A - B): bd_le20 -2.4 pts [-3.7, -1.2]; bd_le40 -0.2 pts [-1.1, 0.6]; slot_mid_in -0.2 pts [-1.2, 0.9]; vow_mid_in -0.3 pts [-1.2, 0.7]; bd_med_ms +0.9 ms [0.3, 1.8]
paired robust vs human minus mfa vs human (160 utts, A - B): bd_le20 -2.2 pts [-3.3, -1.0]; bd_le40 -0.2 pts [-0.9, 0.7]; slot_mid_in -0.1 pts [-1.1, 0.8]; vow_mid_in -0.3 pts [-1.3, 0.6]; bd_med_ms +0.8 ms [0.2, 1.7]
paired oracle_m vs human minus mfa vs human (160 utts, A - B): bd_le20 -1.5 pts [-2.5, -0.4]; bd_le40 +0.0 pts [-0.7, 0.8]; slot_mid_in -0.3 pts [-1.2, 0.6]; vow_mid_in +0.0 pts [-0.9, 1.0]; bd_med_ms +0.6 ms [0.0, 1.3]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +8.0 pts [6.4, 9.6]; bd_le40 +1.0 pts [-0.0, 1.9]; slot_mid_in +2.3 pts [1.3, 3.3]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +8.0 pts [6.4, 9.7]; bd_le40 +0.9 pts [-0.1, 1.8]; slot_mid_in +2.5 pts [1.4, 3.5]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +6.7 pts [5.3, 8.3]; bd_le40 +0.6 pts [-0.4, 1.5]; slot_mid_in +2.7 pts [1.7, 3.7]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 85.6 [83.3, 87.7], slot mid-in 95.4 [94.2, 96.7] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 83.6 [81.6, 85.3], slot mid-in 95.5 [94.0, 96.8] (980 slots)
- f0 0-150 Hz: 8 speakers, 80 utts, <=20 ms 83.6 [81.6, 85.3], slot mid-in 95.5 [94.0, 96.8] (980 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 85.7 [82.7, 88.7], slot mid-in 95.9 [94.1, 97.7] (610 slots)
- f0 200+ Hz: 3 speakers, 30 utts, <=20 ms 85.2 [81.7, 87.6], slot mid-in 94.5 [93.2, 95.3] (383 slots)
- by vowel (n, mid-in %, purity %): aa 91 93.4 86.0; ae 142 98.6 92.8; ah 168 92.3 83.8; ao 88 94.3 83.3; aw 21 100.0 94.7; ay 91 98.9 93.5; eh 73 97.3 90.4; er 111 96.4 82.6; ey 81 100.0 91.7; ih 246 92.3 82.0; iy 235 96.2 85.8; ow 81 97.5 89.7; oy 29 100.0 86.1; uh 7 85.7 89.6; uw 90 98.9 90.2
- by boundary class (n, median ms, <=20 %, <=40 %): F-F 33 15.0 63.6 100.0; F-L 45 10.0 82.2 95.6; F-N 23 10.0 87.0 91.3; F-S 125 7.5 85.6 97.6; F-V 353 5.0 94.6 98.9; L-F 32 5.0 93.8 100.0; L-L 31 13.2 64.5 90.3; L-N 11 5.4 90.9 100.0; L-S 64 5.0 95.3 98.4; L-V 419 11.3 77.8 95.9; N-F 70 8.6 82.9 100.0; N-L 32 8.8 87.5 96.9; N-N 6 19.5 66.7 100.0; N-S 116 9.4 82.8 97.4; N-V 174 7.5 92.0 98.3; S-F 118 12.5 73.7 94.9; S-L 173 11.2 87.3 98.8; S-N 31 14.6 77.4 100.0; S-S 46 25.0 43.5 73.9; S-V 395 5.0 97.0 99.0; V-F 368 8.2 90.2 99.5; V-L 269 17.1 57.6 87.0; V-N 267 8.0 88.4 98.1; V-S 402 6.2 90.0 99.0; V-V 60 15.1 60.0 90.0
- by speaker (<=20 ms %, vowel mid-in %): dr1-fvmh0 81.7 95.1; dr1-mcpm0 78.4 91.2; dr2-faem0 86.3 93.2; dr2-marc0 80.1 93.9; dr3-falk0 89.3 99.2; dr3-madc0 83.9 96.9; dr4-falr0 87.6 95.3; dr4-maeb0 83.3 96.8; dr5-ftlg0 80.6 96.0; dr5-mbgt0 86.3 95.3; dr6-fapb0 83.4 95.9; dr6-mbma1 83.4 97.6; dr7-fblv0 89.4 95.0; dr7-madd0 86.4 94.3; dr8-fbcg1 86.5 93.2; dr8-mbcg0 86.3 97.6
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 80.1, <=40 ms 94.5, median 9.4 ms over 8916 edges
- edges next to silence or gaps (not in the boundary columns): 653 scored, <=20 ms 35.5, <=40 ms 72.6, median 28.1 ms
- /s/ purity 90.7 over 235 tokens

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 86.6 [84.5, 88.4], slot mid-in 95.2 [93.5, 96.9] (984 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 87.4 [86.0, 88.9], slot mid-in 96.0 [94.4, 97.6] (967 slots)
- f0 0-150 Hz: 8 speakers, 80 utts, <=20 ms 87.4 [86.0, 88.9], slot mid-in 96.0 [94.4, 97.6] (967 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 85.2 [82.7, 87.6], slot mid-in 94.7 [92.9, 96.6] (601 slots)
- f0 200+ Hz: 3 speakers, 30 utts, <=20 ms 88.9 [87.7, 89.7], slot mid-in 96.1 [92.4, 99.2] (383 slots)
- by vowel (n, mid-in %, purity %): aa 99 91.9 85.4; ae 140 99.3 94.0; ah 164 96.3 85.0; ao 43 90.7 78.0; aw 21 100.0 96.2; ay 89 98.9 93.5; eh 72 97.2 89.8; er 111 97.3 84.8; ey 79 98.7 91.5; ih 245 91.0 80.0; iy 232 97.8 86.4; ow 82 98.8 91.1; oy 29 96.6 83.4; uh 8 87.5 82.9; uw 88 96.6 89.3
- by boundary class (n, median ms, <=20 %, <=40 %): F-F 33 12.1 75.8 100.0; F-L 43 10.0 90.7 100.0; F-N 23 9.0 91.3 95.7; F-S 122 5.7 86.1 91.8; F-V 345 4.3 97.1 99.7; L-F 30 7.0 100.0 100.0; L-L 31 14.7 71.0 93.5; L-N 12 4.1 100.0 100.0; L-S 62 5.2 98.4 98.4; L-V 405 11.2 76.8 94.8; N-F 70 7.3 87.1 100.0; N-L 32 10.5 71.9 93.8; N-N 5 14.2 60.0 100.0; N-S 115 8.2 87.8 98.3; N-V 170 7.5 94.7 98.8; S-F 117 10.5 76.9 94.9; S-L 171 10.0 92.4 98.8; S-N 31 7.5 93.5 100.0; S-S 45 23.0 31.1 97.8; S-V 393 4.6 96.7 98.0; V-F 356 7.6 88.2 98.9; V-L 246 14.3 63.0 88.2; V-N 263 6.9 95.1 98.9; V-S 390 6.3 93.1 98.7; V-V 51 12.8 66.7 94.1
- by speaker (<=20 ms %, vowel mid-in %): dr1-fvmh0 87.7 99.2; dr1-mcpm0 84.7 92.7; dr2-faem0 86.5 94.0; dr2-marc0 86.0 93.9; dr3-falk0 87.0 95.8; dr3-madc0 86.9 95.2; dr4-falr0 89.7 96.9; dr4-maeb0 85.6 97.6; dr5-ftlg0 81.5 97.6; dr5-mbgt0 91.6 97.6; dr6-fapb0 82.6 91.6; dr6-mbma1 86.4 100.0; dr7-fblv0 88.6 94.1; dr7-madd0 89.6 93.5; dr8-fbcg1 89.3 92.4; dr8-mbcg0 87.4 96.7
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 82.5, <=40 ms 94.9, median 7.5 ms over 8742 edges
- edges next to silence or gaps (not in the boundary columns): 634 scored, <=20 ms 36.6, <=40 ms 74.6, median 26.9 ms
- /s/ purity 90.9 over 232 tokens

#### timit, condition phone

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3665/4653 (78.8%) | 10.0 [10.0, 10.6] | 35.0 [32.2, 37.5] | 50.7 [48.9, 52.5] | 74.7 [72.5, 76.7] | 92.6 [91.3, 93.8] | 1973/2005 | 92.7 [90.9, 94.2] | 78.4 [76.5, 80.4] | 1554 | 94.3 [93.1, 95.4] | 83.5 [81.6, 85.2] |
| strict | mfa | 160 | 4716/4963 (95.0%) | 7.5 [7.5, 7.5] | 27.5 [27.5, 32.5] | 57.6 [55.4, 59.9] | 82.0 [79.8, 84.3] | 93.9 [92.4, 95.3] | 2023/2027 | 94.3 [92.4, 95.9] | 94.5 [93.6, 95.4] | 1912 | 94.8 [93.0, 96.3] | 86.6 [84.7, 88.2] |
| robust | human | 160 | 3590/4653 (77.2%) | 10.0 [10.0, 10.6] | 35.0 [31.9, 37.5] | 50.8 [48.8, 52.7] | 74.8 [72.6, 76.9] | 92.6 [91.2, 94.0] | 1933/2005 | 92.3 [90.6, 93.9] | 78.7 [76.8, 80.7] | 1529 | 93.9 [92.6, 95.1] | 82.9 [80.9, 84.8] |
| robust | mfa | 160 | 4589/4963 (92.5%) | 7.5 [7.5, 7.5] | 27.5 [22.5, 32.5] | 58.2 [56.0, 60.4] | 82.4 [80.0, 84.7] | 93.7 [92.0, 95.3] | 1980/2027 | 94.2 [92.3, 95.9] | 94.5 [93.6, 95.3] | 1871 | 94.8 [92.9, 96.4] | 86.0 [83.9, 87.9] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 10.0 [10.0, 10.1] | 34.7 [31.7, 36.8] | 51.5 [49.8, 53.3] | 76.0 [74.5, 77.5] | 92.9 [91.7, 94.0] | 2005/2005 | 93.6 [92.3, 94.8] | 100.0 [100.0, 100.0] | 2005 | 93.6 [92.3, 94.8] | 83.7 [82.0, 85.1] |
| oracle_h | mfa | 160 | 3436/4963 (69.2%) | 7.5 [7.5, 7.5] | 27.5 [27.5, 32.5] | 58.4 [56.6, 60.4] | 82.3 [80.4, 84.4] | 94.1 [92.7, 95.4] | 1951/2027 | 95.1 [93.7, 96.3] | 76.6 [74.8, 78.5] | 1502 | 96.9 [95.7, 98.0] | 85.7 [84.0, 87.1] |
| oracle_m | human | 160 | 3561/4653 (76.5%) | 10.0 [10.0, 10.5] | 35.0 [32.2, 37.6] | 51.0 [49.1, 52.8] | 75.0 [72.9, 77.1] | 92.5 [91.0, 93.8] | 1951/2005 | 92.4 [90.9, 93.8] | 76.6 [74.8, 78.5] | 1502 | 94.3 [93.1, 95.4] | 83.0 [80.7, 85.0] |
| oracle_m | mfa | 160 | 4963/4963 (100.0%) | 7.5 [7.5, 7.5] | 32.5 [27.5, 32.5] | 57.3 [54.9, 59.8] | 81.5 [79.3, 83.8] | 93.5 [91.8, 95.0] | 2027/2027 | 94.5 [92.7, 96.0] | 100.0 [100.0, 100.0] | 2027 | 94.5 [92.7, 96.0] | 86.0 [83.6, 88.0] |
| mfa | human | 155 | 3396/4418 (76.9%) | 11.2 [10.3, 12.5] | 56.1 [48.3, 62.5] | 46.9 [44.5, 49.4] | 71.3 [68.4, 74.1] | 85.9 [83.8, 88.0] | 1879/1909 | 86.5 [84.0, 89.1] | 75.9 [74.1, 77.7] | 1434 | 88.8 [86.5, 91.0] | 77.7 [74.9, 80.3] |

paired strict vs human minus mfa vs human (155 utts, A - B): bd_le20 +3.9 pts [1.7, 6.2]; bd_le40 +6.9 pts [5.1, 8.6]; slot_mid_in +6.1 pts [4.3, 8.0]; vow_mid_in +5.5 pts [3.8, 7.2]; bd_med_ms -1.2 ms [-2.4, -0.3]
paired robust vs human minus mfa vs human (155 utts, A - B): bd_le20 +4.0 pts [1.7, 6.3]; bd_le40 +6.9 pts [5.2, 8.7]; slot_mid_in +5.7 pts [4.1, 7.5]; vow_mid_in +5.1 pts [3.7, 6.6]; bd_med_ms -1.2 ms [-2.4, -0.3]
paired oracle_m vs human minus mfa vs human (155 utts, A - B): bd_le20 +4.2 pts [2.2, 6.1]; bd_le40 +6.7 pts [5.1, 8.4]; slot_mid_in +5.9 pts [3.9, 7.8]; vow_mid_in +5.6 pts [3.8, 7.4]; bd_med_ms -1.2 ms [-2.3, -0.3]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.4 pts [5.7, 8.9]; bd_le40 +1.3 pts [-0.1, 2.5]; slot_mid_in +1.7 pts [0.3, 3.0]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.6 pts [6.0, 9.1]; bd_le40 +1.1 pts [-0.4, 2.2]; slot_mid_in +2.0 pts [0.6, 3.2]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +6.5 pts [5.1, 7.9]; bd_le40 +1.1 pts [-0.4, 2.3]; slot_mid_in +2.1 pts [0.8, 3.4]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 75.7 [73.5, 77.7], slot mid-in 92.5 [91.0, 94.2] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 73.6 [70.1, 77.3], slot mid-in 92.8 [89.7, 95.3] (980 slots)
- f0 0-150 Hz: 8 speakers, 80 utts, <=20 ms 73.6 [70.2, 77.3], slot mid-in 92.8 [89.7, 95.3] (980 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 76.4 [74.4, 78.5], slot mid-in 93.9 [92.6, 95.5] (610 slots)
- f0 200+ Hz: 3 speakers, 30 utts, <=20 ms 74.4 [69.5, 77.8], slot mid-in 90.3 [88.6, 92.2] (383 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 77 utts, <=20 ms 69.9 [65.9, 74.1], slot mid-in 86.3 [83.4, 89.3] (940 slots)
- sex M: 8 speakers, 78 utts, <=20 ms 72.6 [68.8, 76.5], slot mid-in 86.8 [82.6, 90.8] (939 slots)
- f0 0-150 Hz: 8 speakers, 78 utts, <=20 ms 72.6 [68.9, 76.6], slot mid-in 86.8 [82.7, 90.8] (939 slots)
- f0 150-200 Hz: 5 speakers, 49 utts, <=20 ms 68.7 [64.4, 72.4], slot mid-in 86.2 [82.4, 89.2] (587 slots)
- f0 200+ Hz: 3 speakers, 28 utts, <=20 ms 72.3 [63.5, 81.6], slot mid-in 86.4 [81.8, 93.9] (353 slots)

#### timit, condition p4

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3668/4653 (78.8%) | 8.1 [7.6, 8.9] | 26.1 [25.0, 27.5] | 60.3 [57.9, 62.8] | 84.4 [83.2, 85.5] | 96.3 [95.7, 97.0] | 1973/2005 | 95.1 [94.1, 96.0] | 78.5 [76.5, 80.6] | 1556 | 95.8 [94.8, 96.6] | 85.9 [84.7, 87.0] |
| strict | mfa | 160 | 4723/4963 (95.2%) | 7.5 [7.5, 7.5] | 17.5 [17.5, 17.5] | 72.6 [70.3, 74.8] | 91.7 [90.3, 92.9] | 97.7 [96.8, 98.4] | 2023/2027 | 97.8 [96.6, 98.8] | 94.8 [94.0, 95.6] | 1918 | 98.4 [97.3, 99.3] | 90.2 [89.3, 91.1] |
| robust | human | 160 | 3652/4653 (78.5%) | 8.1 [7.6, 8.8] | 25.8 [25.0, 27.5] | 60.5 [58.2, 63.0] | 84.4 [83.3, 85.5] | 96.4 [95.7, 97.0] | 1958/2005 | 95.4 [94.5, 96.2] | 78.9 [77.0, 80.8] | 1552 | 95.8 [94.9, 96.7] | 85.8 [84.6, 87.0] |
| robust | mfa | 160 | 4677/4963 (94.2%) | 7.5 [7.5, 7.5] | 17.5 [17.5, 17.5] | 73.0 [70.8, 75.1] | 92.0 [90.6, 93.1] | 97.8 [96.9, 98.4] | 2006/2027 | 98.1 [97.1, 98.9] | 94.9 [94.1, 95.7] | 1904 | 98.6 [97.7, 99.4] | 90.1 [89.1, 91.0] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 7.7 [7.5, 8.1] | 25.0 [23.7, 25.8] | 62.2 [60.2, 64.2] | 85.6 [84.5, 86.8] | 96.5 [96.0, 97.0] | 2005/2005 | 95.8 [95.2, 96.5] | 100.0 [100.0, 100.0] | 2005 | 95.8 [95.2, 96.5] | 86.2 [85.0, 87.3] |
| oracle_h | mfa | 160 | 3436/4963 (69.2%) | 7.5 [2.5, 7.5] | 17.5 [17.5, 17.5] | 74.7 [72.7, 76.5] | 92.2 [91.0, 93.2] | 98.2 [97.5, 98.7] | 1951/2027 | 97.1 [96.2, 97.9] | 76.6 [74.8, 78.4] | 1502 | 98.9 [98.0, 99.5] | 89.4 [88.5, 90.3] |
| oracle_m | human | 160 | 3561/4653 (76.5%) | 7.9 [7.5, 8.6] | 25.1 [24.8, 27.5] | 61.3 [58.9, 63.7] | 85.1 [83.9, 86.3] | 96.7 [96.2, 97.3] | 1951/2005 | 94.9 [94.0, 95.7] | 76.6 [74.8, 78.4] | 1502 | 95.8 [95.0, 96.5] | 85.5 [83.9, 86.9] |
| oracle_m | mfa | 160 | 4963/4963 (100.0%) | 7.5 [7.5, 7.5] | 17.5 [17.5, 17.5] | 72.4 [70.2, 74.5] | 91.5 [90.1, 92.7] | 97.6 [96.7, 98.3] | 2027/2027 | 98.1 [97.1, 98.9] | 100.0 [100.0, 100.0] | 2027 | 98.1 [97.1, 98.9] | 89.9 [88.5, 91.1] |
| mfa | human | 160 | 3550/4592 (77.3%) | 7.5 [7.5, 7.5] | 22.7 [22.5, 24.8] | 63.8 [61.4, 66.2] | 86.5 [85.1, 87.9] | 97.0 [96.1, 97.7] | 1951/1982 | 95.2 [94.1, 96.4] | 76.4 [74.6, 78.2] | 1497 | 95.8 [94.6, 97.0] | 86.0 [84.4, 87.1] |

paired strict vs human minus mfa vs human (160 utts, A - B): bd_le20 -2.2 pts [-3.3, -1.0]; bd_le40 -0.6 pts [-1.6, 0.4]; slot_mid_in -0.1 pts [-1.2, 1.0]; vow_mid_in -0.0 pts [-0.9, 1.0]; bd_med_ms +0.6 ms [0.1, 1.4]
paired robust vs human minus mfa vs human (160 utts, A - B): bd_le20 -2.1 pts [-3.3, -0.9]; bd_le40 -0.6 pts [-1.5, 0.4]; slot_mid_in +0.1 pts [-0.8, 1.2]; vow_mid_in +0.0 pts [-0.9, 1.1]; bd_med_ms +0.6 ms [0.1, 1.3]
paired oracle_m vs human minus mfa vs human (160 utts, A - B): bd_le20 -1.4 pts [-2.5, -0.4]; bd_le40 -0.3 pts [-1.0, 0.6]; slot_mid_in -0.4 pts [-1.3, 0.6]; vow_mid_in +0.0 pts [-0.8, 1.0]; bd_med_ms +0.4 ms [0.0, 1.1]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.3 pts [5.8, 8.8]; bd_le40 +1.4 pts [0.2, 2.4]; slot_mid_in +2.7 pts [1.6, 3.8]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.6 pts [6.0, 9.1]; bd_le40 +1.4 pts [0.3, 2.3]; slot_mid_in +2.7 pts [1.6, 3.8]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +6.4 pts [4.9, 7.9]; bd_le40 +0.9 pts [-0.1, 1.8]; slot_mid_in +3.2 pts [2.2, 4.2]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 84.8 [83.2, 86.4], slot mid-in 95.2 [94.0, 96.4] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 83.9 [82.2, 85.4], slot mid-in 95.0 [93.5, 96.4] (980 slots)
- f0 0-150 Hz: 4 speakers, 40 utts, <=20 ms 85.1 [84.3, 86.0], slot mid-in 96.8 [96.2, 97.4] (502 slots)
- f0 150-200 Hz: 4 speakers, 40 utts, <=20 ms 82.8 [80.0, 85.4], slot mid-in 93.1 [91.7, 94.7] (478 slots)
- f0 200+ Hz: 8 speakers, 80 utts, <=20 ms 84.8 [83.2, 86.4], slot mid-in 95.2 [94.0, 96.4] (993 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 86.2 [83.8, 88.6], slot mid-in 94.8 [93.2, 96.2] (984 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 86.8 [85.4, 88.3], slot mid-in 95.7 [94.0, 97.4] (967 slots)
- f0 0-150 Hz: 4 speakers, 40 utts, <=20 ms 86.3 [85.2, 87.4], slot mid-in 97.0 [95.0, 99.2] (493 slots)
- f0 150-200 Hz: 4 speakers, 40 utts, <=20 ms 87.4 [84.8, 89.7], slot mid-in 94.3 [92.4, 96.6] (474 slots)
- f0 200+ Hz: 8 speakers, 80 utts, <=20 ms 86.2 [83.8, 88.6], slot mid-in 94.8 [93.1, 96.2] (984 slots)

#### timit, condition p8

| system | ref | utts | boundaries (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 160 | 3662/4653 (78.7%) | 8.3 [7.7, 9.2] | 26.4 [25.0, 27.6] | 59.4 [57.0, 61.7] | 83.5 [82.1, 84.8] | 96.4 [95.8, 97.0] | 1973/2005 | 95.0 [94.0, 96.0] | 78.4 [76.5, 80.3] | 1553 | 95.8 [94.9, 96.7] | 85.8 [84.8, 86.9] |
| strict | mfa | 160 | 4728/4963 (95.3%) | 7.5 [7.5, 7.5] | 17.5 [17.5, 22.5] | 70.8 [68.6, 73.0] | 90.8 [89.5, 92.0] | 97.5 [96.7, 98.2] | 2024/2027 | 97.5 [96.5, 98.4] | 94.9 [94.0, 95.7] | 1920 | 97.8 [96.8, 98.8] | 89.9 [89.1, 90.7] |
| robust | human | 160 | 3650/4653 (78.4%) | 8.3 [7.7, 9.2] | 26.6 [25.0, 28.0] | 59.4 [57.1, 61.7] | 83.3 [82.0, 84.7] | 96.3 [95.7, 97.0] | 1961/2005 | 95.0 [94.0, 95.9] | 78.7 [77.0, 80.6] | 1551 | 95.6 [94.6, 96.6] | 85.7 [84.6, 86.7] |
| robust | mfa | 160 | 4690/4963 (94.5%) | 7.5 [7.5, 7.5] | 17.5 [17.5, 22.5] | 71.2 [69.1, 73.2] | 91.0 [89.8, 92.1] | 97.5 [96.6, 98.1] | 2011/2027 | 97.5 [96.5, 98.4] | 94.9 [94.0, 95.7] | 1908 | 97.9 [96.9, 98.8] | 89.7 [88.8, 90.6] |
| oracle_h | human | 160 | 4653/4653 (100.0%) | 7.9 [7.5, 8.4] | 25.0 [23.9, 26.0] | 61.2 [59.4, 63.0] | 85.0 [83.6, 86.3] | 96.7 [96.2, 97.2] | 2005/2005 | 96.0 [95.3, 96.7] | 100.0 [100.0, 100.0] | 2005 | 96.0 [95.3, 96.7] | 86.0 [84.8, 87.0] |
| oracle_h | mfa | 160 | 3436/4963 (69.2%) | 7.5 [2.5, 7.5] | 17.5 [17.5, 17.5] | 72.8 [71.0, 74.6] | 91.7 [90.4, 92.8] | 98.1 [97.4, 98.6] | 1951/2027 | 97.0 [96.0, 97.8] | 76.6 [74.9, 78.4] | 1502 | 98.5 [97.5, 99.3] | 89.0 [88.1, 89.9] |
| oracle_m | human | 160 | 3561/4653 (76.5%) | 8.1 [7.5, 8.8] | 25.6 [25.0, 27.5] | 60.3 [58.0, 62.7] | 84.3 [82.8, 85.7] | 96.7 [96.1, 97.3] | 1951/2005 | 94.9 [94.0, 95.9] | 76.6 [74.9, 78.4] | 1502 | 95.9 [95.1, 96.8] | 85.5 [84.3, 86.6] |
| oracle_m | mfa | 160 | 4963/4963 (100.0%) | 7.5 [7.5, 7.5] | 17.5 [17.5, 22.5] | 70.6 [68.4, 72.8] | 90.5 [89.1, 91.7] | 97.4 [96.6, 98.1] | 2027/2027 | 97.4 [96.5, 98.4] | 100.0 [100.0, 100.0] | 2027 | 97.4 [96.5, 98.4] | 89.6 [88.5, 90.6] |
| mfa | human | 160 | 3549/4592 (77.3%) | 7.5 [7.5, 7.5] | 22.7 [22.4, 24.6] | 63.2 [60.7, 65.5] | 86.8 [85.5, 88.0] | 97.2 [96.7, 97.8] | 1951/1982 | 96.0 [95.0, 97.0] | 76.3 [74.5, 78.1] | 1496 | 96.9 [95.9, 97.8] | 86.2 [85.4, 87.1] |

paired strict vs human minus mfa vs human (160 utts, A - B): bd_le20 -3.3 pts [-4.5, -2.3]; bd_le40 -0.8 pts [-1.7, -0.0]; slot_mid_in -1.0 pts [-2.0, -0.1]; vow_mid_in -1.0 pts [-1.8, -0.4]; bd_med_ms +0.8 ms [0.2, 1.7]
paired robust vs human minus mfa vs human (160 utts, A - B): bd_le20 -3.5 pts [-4.7, -2.4]; bd_le40 -0.9 pts [-1.8, -0.1]; slot_mid_in -1.0 pts [-1.9, -0.3]; vow_mid_in -1.2 pts [-2.0, -0.6]; bd_med_ms +0.8 ms [0.2, 1.7]
paired oracle_m vs human minus mfa vs human (160 utts, A - B): bd_le20 -2.5 pts [-3.6, -1.4]; bd_le40 -0.5 pts [-1.3, 0.2]; slot_mid_in -1.1 pts [-2.1, -0.2]; vow_mid_in -0.9 pts [-1.7, -0.2]; bd_med_ms +0.6 ms [0.0, 1.2]
paired optimism of strict = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.4 pts [6.3, 8.5]; bd_le40 +1.1 pts [0.1, 2.0]; slot_mid_in +2.4 pts [1.4, 3.5]
paired optimism of robust = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +7.7 pts [6.5, 8.9]; bd_le40 +1.2 pts [0.2, 2.1]; slot_mid_in +2.5 pts [1.3, 3.6]
paired optimism of oracle_m = (vs MFA clean) minus (vs human) (160 utts, A - B): bd_le20 +6.2 pts [5.0, 7.4]; bd_le40 +0.7 pts [-0.1, 1.5]; slot_mid_in +2.5 pts [1.5, 3.5]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 84.0 [81.8, 86.2], slot mid-in 95.1 [94.0, 96.2] (993 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 82.8 [81.5, 84.2], slot mid-in 95.0 [93.3, 96.6] (980 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 83.8 [82.3, 85.2], slot mid-in 95.8 [94.0, 97.6] (624 slots)
- f0 200+ Hz: 11 speakers, 110 utts, <=20 ms 83.3 [81.5, 85.2], slot mid-in 94.7 [93.6, 95.8] (1349 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex F: 8 speakers, 80 utts, <=20 ms 86.4 [84.4, 88.3], slot mid-in 96.0 [95.0, 97.1] (984 slots)
- sex M: 8 speakers, 80 utts, <=20 ms 87.2 [85.8, 88.7], slot mid-in 96.0 [94.1, 97.8] (967 slots)
- f0 150-200 Hz: 5 speakers, 50 utts, <=20 ms 86.8 [85.6, 88.0], slot mid-in 96.8 [94.7, 98.9] (616 slots)
- f0 200+ Hz: 11 speakers, 110 utts, <=20 ms 86.8 [85.0, 88.5], slot mid-in 95.7 [94.5, 96.7] (1335 slots)

### Hillenbrand et al. 1995 /hVd/ (hand-measured vowel start and end; strict graph "hh V d")
MFA TextGrids read: clean 1668/1668, phone 1668/1668

#### hillenbrand, condition clean

| system | ref | utts | vowel edges (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 1668 | 3336/3336 (100.0%) | 5.5 [5.5, 6.5] | 16.5 [16.5, 17.5] | 72.8 [71.1, 74.6] | 93.3 [92.4, 94.2] | 97.4 [96.9, 97.9] | 1668/1668 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 1668 | 100.0 [100.0, 100.0] | 97.1 [96.9, 97.3] |
| strict | mfa | 1668 | 3336/3336 (100.0%) | 17.5 [17.5, 17.5] | 47.5 [37.5, 47.5] | 35.9 [33.8, 38.1] | 67.9 [66.0, 69.8] | 89.2 [87.8, 90.6] | 1668/1668 | 99.9 [99.7, 100.0] | 100.0 [100.0, 100.0] | 1668 | 99.9 [99.7, 100.0] | 98.0 [97.7, 98.2] |
| mfa | human | 1668 | 3336/3336 (100.0%) | 10.0 [9.0, 10.0] | 20.0 [19.0, 20.0] | 54.3 [52.5, 56.2] | 91.6 [90.4, 92.7] | 99.5 [99.3, 99.7] | 1668/1668 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] | 1668 | 100.0 [100.0, 100.0] | 94.9 [94.7, 95.1] |

paired strict vs human minus mfa vs human (1668 utts, A - B): edge_le20 +1.6 pts [0.4, 2.9]; edge_le40 -2.1 pts [-2.7, -1.6]; slot_mid_in +0.0 pts [0.0, 0.0]; vow_mid_in +0.0 pts [0.0, 0.0]; edge_med_ms -4.5 ms [-4.5, -3.5]
paired optimism of strict = (vs MFA clean) minus (vs human) (1668 utts, A - B): edge_le20 -25.4 pts [-27.4, -23.3]; edge_le40 -8.1 pts [-9.5, -6.7]; slot_mid_in -0.1 pts [-0.3, 0.0]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 92.7 [90.9, 94.6], slot mid-in 100.0 [100.0, 100.0] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 90.6 [87.5, 93.4], slot mid-in 100.0 [100.0, 100.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 95.4 [94.0, 96.7], slot mid-in 100.0 [100.0, 100.0] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 92.6 [91.2, 94.0], slot mid-in 100.0 [100.0, 100.0] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 95.4 [94.0, 96.8], slot mid-in 100.0 [100.0, 100.0] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 92.7 [90.4, 94.7], slot mid-in 100.0 [100.0, 100.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 92.4 [91.2, 93.6], slot mid-in 100.0 [100.0, 100.0] (1012 slots)
- by vowel (n, mid-in %, purity %): aa 139 100.0 97.9; ae 139 100.0 96.4; ah 139 100.0 99.1; ao 139 100.0 99.2; eh 139 100.0 97.7; er 139 100.0 97.4; ey 139 100.0 94.0; ih 139 100.0 98.0; iy 139 100.0 96.2; ow 139 100.0 96.0; uh 139 100.0 97.4; uw 139 100.0 97.6
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 93.3, <=40 ms 97.4, median 5.5 ms over 3336 edges
- edges next to silence or gaps (not in the boundary columns): 3336 scored, <=20 ms 93.3, <=40 ms 97.4, median 5.5 ms
- /s/ purity n/a over 0 tokens

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 94.9 [92.9, 96.8], slot mid-in 100.0 [100.0, 100.0] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 91.7 [89.3, 93.9], slot mid-in 100.0 [100.0, 100.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 93.9 [92.3, 95.4], slot mid-in 100.0 [100.0, 100.0] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 87.6 [85.2, 89.8], slot mid-in 100.0 [100.0, 100.0] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 94.4 [92.6, 96.1], slot mid-in 100.0 [100.0, 100.0] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 89.7 [85.9, 93.1], slot mid-in 100.0 [100.0, 100.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 90.8 [89.3, 92.2], slot mid-in 100.0 [100.0, 100.0] (1012 slots)
- by vowel (n, mid-in %, purity %): aa 139 100.0 96.1; ae 139 100.0 95.3; ah 139 100.0 96.2; ao 139 100.0 96.5; eh 139 100.0 96.1; er 139 100.0 95.1; ey 139 100.0 94.8; ih 139 100.0 93.2; iy 139 100.0 93.8; ow 139 100.0 94.9; uh 139 100.0 93.4; uw 139 100.0 93.5
- old double-counting convention (start and end of every matched phone, score.py): <=20 ms 91.6, <=40 ms 99.5, median 10.0 ms over 3336 edges
- edges next to silence or gaps (not in the boundary columns): 3336 scored, <=20 ms 91.6, <=40 ms 99.5, median 10.0 ms
- /s/ purity n/a over 0 tokens

#### hillenbrand, condition phone

| system | ref | utts | vowel edges (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | human | 1668 | 3336/3336 (100.0%) | 9.5 [8.5, 9.5] | 56.5 [49.5, 63.5] | 52.8 [50.7, 54.7] | 76.1 [74.4, 77.7] | 87.1 [85.9, 88.3] | 1668/1668 | 99.3 [98.8, 99.6] | 100.0 [100.0, 100.0] | 1668 | 99.3 [98.8, 99.6] | 96.0 [95.6, 96.4] |
| strict | mfa | 1668 | 3336/3336 (100.0%) | 22.5 [17.5, 22.5] | 77.5 [67.5, 77.5] | 22.1 [20.6, 23.7] | 48.9 [46.5, 51.1] | 72.1 [69.8, 74.3] | 1668/1668 | 99.5 [99.2, 99.8] | 100.0 [100.0, 100.0] | 1668 | 99.5 [99.2, 99.8] | 97.1 [96.7, 97.4] |
| mfa | human | 1668 | 3336/3336 (100.0%) | 20.0 [19.0, 22.0] | 192.0 [179.0, 206.0] | 27.0 [25.2, 28.8] | 50.4 [48.3, 52.6] | 63.5 [61.4, 65.6] | 1668/1668 | 92.0 [90.5, 93.4] | 100.0 [100.0, 100.0] | 1668 | 92.0 [90.5, 93.4] | 86.7 [85.8, 87.6] |

paired strict vs human minus mfa vs human (1668 utts, A - B): edge_le20 +25.7 pts [23.6, 27.8]; edge_le40 +23.7 pts [21.7, 25.5]; slot_mid_in +7.3 pts [5.9, 8.8]; vow_mid_in +7.3 pts [5.9, 8.8]; edge_med_ms -10.5 ms [-12.5, -9.5]
paired optimism of strict = (vs MFA clean) minus (vs human) (1668 utts, A - B): edge_le20 -27.2 pts [-29.9, -24.7]; edge_le40 -15.0 pts [-17.3, -12.7]; slot_mid_in +0.2 pts [-0.1, 0.7]

breakdowns, strict vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 73.8 [69.9, 77.3], slot mid-in 98.8 [97.5, 99.7] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 73.0 [69.5, 76.5], slot mid-in 99.6 [98.7, 100.0] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 80.9 [78.1, 83.5], slot mid-in 99.8 [99.4, 100.0] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 74.1 [71.4, 76.8], slot mid-in 99.0 [97.9, 99.8] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 80.7 [77.7, 83.6], slot mid-in 99.8 [99.3, 100.0] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 76.1 [72.0, 79.9], slot mid-in 99.5 [98.4, 100.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 74.1 [72.1, 76.1], slot mid-in 99.0 [98.4, 99.6] (1012 slots)

breakdowns, mfa vs human (speaker-cluster 95% CI)
- sex b: 27 speakers, 324 utts, <=20 ms 49.4 [44.3, 54.6], slot mid-in 87.0 [83.3, 90.7] (324 slots)
- sex g: 19 speakers, 228 utts, <=20 ms 46.3 [40.1, 52.4], slot mid-in 87.7 [82.9, 92.5] (228 slots)
- sex m: 45 speakers, 540 utts, <=20 ms 55.3 [51.7, 58.9], slot mid-in 95.7 [93.7, 97.6] (540 slots)
- sex w: 48 speakers, 576 utts, <=20 ms 48.1 [44.8, 51.4], slot mid-in 92.9 [90.8, 94.8] (576 slots)
- f0 0-150 Hz: 43 speakers, 438 utts, <=20 ms 53.5 [49.6, 57.6], slot mid-in 95.9 [93.8, 97.9] (438 slots)
- f0 150-200 Hz: 47 speakers, 218 utts, <=20 ms 53.0 [47.0, 59.2], slot mid-in 94.5 [91.7, 97.0] (218 slots)
- f0 200+ Hz: 94 speakers, 1012 utts, <=20 ms 48.5 [45.8, 51.3], slot mid-in 89.7 [87.7, 91.7] (1012 slots)
