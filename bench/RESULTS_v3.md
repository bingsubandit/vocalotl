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

## Common Voice v3
Pending: the list is drawn and registered under Amendment 6, then scored once.
