# M3b test results (v3), scored once on 2026-12-15

Scored once on the locked v3 test sets, as pre-registered in `bench/PREREGISTRATION_v3.md` (Amendments 1 to 6). The test data comes from release `m3b-test-v3`, verified against its SHA256SUMS. The models are the frozen dev fits `data/m3b/models_syn_dev.json` and `data/m3b/models_real_dev.json`, run with `M3B_MIN_DUR=0.04`. Nothing was tuned after scoring.

Full report output: `bench/m3b_test/report_syn.txt`, `report_real.txt` and `report_real_nohum.txt`. Readings: `bench/m3b_test/syn.csv` (sha256 `90732e87...`) and `real.csv` (sha256 `bc3eb56c...`). The report's heading says "dev, 5-fold CV": that text is hard-coded. These are test readings, and the test apply uses no folds.

**Harness fixes made during the scoring run** (commit of this file): the first two report calls crashed before printing any metric.
1. Speaker ids were read as numbers, while the list keys them as strings.
2. The WORLD step failed because the test sets have no WORLD copies; under Prediction 4 the warp is a dev-only criterion.

Neither fix changes a metric. The scored CSVs were not regenerated.

## Synthetic v3 (120 speakers x 5 F0 bands = 600 readings per arm)
| arm | method | slope | RMSE | F0 slope | prediction | met |
|---|---|---|---|---|---|---|
| clean | m0avg | 0.894 | 0.0346 | +0.043 | slope 0.85-0.93, RMSE 0.030-0.042 | yes |
| clean | HSTW | 0.897 | 0.0159 | +0.001 | slope 0.85-0.93, RMSE 0.012-0.022, \|F0 slope\| <= 0.015 | yes |
| clean | fuse | 0.899 | 0.0158 | +0.004 | RMSE within 0.002 of HSTW | yes |
| stress | m0avg | -0.050 | 0.108 | | RMSE > 0.08, slope < 0.3 | yes |
| stress | HSTW | 0.819 | 0.0288 | | RMSE 0.02-0.045, slope 0.6-0.9 | yes |
| stress | fuse | 0.661 | 0.0425 | | worse than HSTW | yes |

dRMSE to m0avg, paired speaker bootstrap 95%:
- clean: HSTW [-0.0209, -0.0166], fuse [-0.0210, -0.0168];
- stress: HSTW [-0.0907, -0.0676], fuse [-0.0742, -0.0572].

**Decision rule:** HSTW and fuse are both better than m0avg on both arms.

## LibriSpeech v3, primary analysis (39 speakers; 2074 dropped by Amendment 2)
| method | within-sex ICC | SDC (one reading) | cross-session SDC | predictions (ICC / SDC / cross-session) |
|---|---|---|---|---|
| m0avg | 0.925 | 2.57% | 4.09% | 0.80-0.90 / 2.8-4.0% / 4.5-6.5%: all three **missed**; the baseline did better than predicted |
| HSTW | 0.932 | 2.23% | 5.30% | none stated |
| fuse | 0.950 | 1.99% | 3.54% | 0.90-0.96 / 1.6-2.8% / 3.5-5.5%: all three met |

Paired bootstrap against m0avg: fuse dICC [-0.020, +0.093], dSDC [-1.18, -0.02]; HSTW dICC [-0.050, +0.099], dSDC [-1.06, +0.37].

**Decision rule:** fuse is better than m0avg on LibriSpeech (the dSDC CI lies entirely below 0, with its upper bound close to 0). HSTW is not shown to be better (its CI includes 0).

Not pre-registered, reported because it bears on the choice: HSTW's cross-session SDC (5.30%) is worse than m0avg's (4.09%), while fuse's (3.54%) is the best. No interval was computed for the cross-session values.

## LibriSpeech v3, hum secondary analysis (Amendment 3)
33 of the 40 listed speakers are flagged by R4 detection, leaving 7 speakers. That is too few for the within-sex ICC: the bootstrap intervals span more than 2 and are meaningless. SDC: m0avg 3.64%, HSTW 1.88%, fuse 1.87%. fuse dSDC [-2.77, +0.01] and HSTW [-2.73, +0.05] are inconclusive. The direction agrees with the primary analysis.

## Common Voice v3, primary analysis (30 speakers, Amendment 6)
Registration: `bench/real/m3b_test_list_v3_commonvoice.json` (commit ccabb18, draw run 49615331948). Tokens: run 49616168594 (30 of 30 speakers have tokens; median 220.5 tokens per session, minimum 21). Score: run 49617340407, the only scoring run, artifact `m3b-cv-report`. The report header reads "real dev, 5-fold CV by speaker", the harness's fixed label; the models are the frozen `models_real_dev.json`.

| method | within-sex ICC | SDC (one reading) | cross-session SDC (n 29) | predictions (ICC / SDC / cross-session) |
|---|---|---|---|---|
| m0avg | 0.879 | 3.14% | 8.06% | 0.70-0.90 / 3.0-5.5% / 5-10%: all three met |
| HSTW | 0.946 | 1.87% | 6.26% | none stated |
| fuse | 0.941 | 1.52% | 5.08% | 0.80-0.95 / 2.0-4.0% / 4-8%: ICC and cross-session met; SDC **missed**, better than predicted |

Paired bootstrap against m0avg: fuse dICC [-0.066, +0.225], dSDC [-3.26, -0.05]; HSTW dICC [-0.047, +0.277], dSDC [-3.13, +0.58].

**Decision rule:** fuse is better than m0avg on Common Voice (the dSDC CI lies entirely below 0, with its upper bound close to 0). HSTW is not shown to be better (its CI includes 0).

Cross-session values have n 29: one speaker has a session below the frozen 60-token rule, so it has no cross-session pair. Not pre-registered: unlike LibriSpeech, HSTW's cross-session SDC (6.26%) is better than m0avg's (8.06%) here; fuse's (5.08%) is again the best. No interval was computed for the cross-session values. The token-weighted variants and the multi-frame DAP (m0w, hsw, fusew, mf) were dropped in Amendment 1 item 2 and are printed by the harness only; they are not reported.

## Common Voice v3, hum secondary analysis (Amendment 3)
14 of the 30 speakers are flagged by R4 detection, leaving 16. SDC: m0avg 1.24%, HSTW 1.72%, fuse 1.15%. ICC: m0avg 0.975, HSTW 0.945, fuse 0.962. Cross-session SDC: m0avg 7.86%, HSTW 4.53%, fuse 4.55%. fuse dSDC [-0.51, +0.39] and HSTW dSDC [-0.25, +1.19] are inconclusive. Unlike LibriSpeech, the direction does not clearly agree with the primary analysis for SDC within one reading: on unflagged speakers m0avg is almost as good as fuse, and HSTW is worse. Cross-session, both estimators remain well ahead of m0avg.

## Summary across the three test sets
fuse beats m0avg by the pre-registered rule on synthetic, LibriSpeech and Common Voice. HSTW beats m0avg only on synthetic. fuse has the best cross-session SDC on both real corpora.
