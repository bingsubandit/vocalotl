# Pre-registration (written 2026-12-12, before any test data was scored)

## Design (frozen: `bench/FROZEN.json`, manifest sha256 `ee6f8cfac2b5bff62396afd824b265937dafa45fd5d134769150f817e2320833`)
- Synthetic: VTL JD3 tubes, 6 tract-length bins (13..19 cm) x 5 F0 bands, every tract reused in every band; 60 dev speakers (seed 7101001),
  120 test speakers (seed 7109009); 4 tokens per vowel per utterance, CVC-style coarticulation, channel (16 kHz, room response, 15-40 dB SNR).
  The JD2 check was dropped (no loadable JD2 file for API 0.0.17).
- Truth: closed-glottis TDS resonances, multisine measurement, monotone labelling anchored on the reference (`bench/README.md`). The labelling
  prior was revised once (on dev/pooled truth only, no estimator scored on test) after the first version mislabelled close vowels; the
  oral chain-matrix prior alone is not used any more. Excluded (ambiguous) formants are dropped from s_true and counted per cell.
- Vowel split (lead confirmed): dev-seed speakers produce all vowels; norms and kappa_v are fitted on them; tuning objectives (c_ref, tau) are scored on
  the dev-scored vowels a i u E O only. Test seeds are scored once on the held-out vowels e o I U @ (norms and kappa_v for them come from dev speakers).
  The disjointness that matters is speakers, seeds and scaling draws.
- Real data: dev = the M0 spike speakers (VCTK 40, LibriSpeech test-clean 32; norms fitted on them per method). Locked test =
  `bench/real/test_list.json` (seed 20261212: 30 unused VCTK speakers, 30 LibriSpeech dev-clean speakers), MFA alignment, DAP order 10, mic1 only
  (the mic1 vs mic2 check of M0 is not repeated).
- Methods, all DAP order 10 (`bench/methods.py`): fixed 5000, fixed 5500, M0 `m0fit` argmin, Escudero within-vowel log variance (grid 4500..6500 step 250),
  A (fixed point, ceiling = clip(c_ref kappa_v s), clip 4500..6500, tolerance 0.2%, primary start s0 = 1, also 0.85 and 1.15 with the spread reported),
  B (11-point eta grid +-20%, prior N(0, tau^2), pseudo-likelihood -(N/2) log sigma^2_within, N = finite values). A clip to the M0 grid range was added
  during dev tuning because unclipped ceilings above 6500 Hz made the fixed point diverge (DAP order 10 loses F1/F2 of close vowels there).
- Tuned on dev only (`bench/dev_tuned.json`): kappa_v and c_ref by the dev RMSE of the single-vowel fixed point; c_ref refined on the dev-scored vowels;
  tau by empirical Bayes (marginal pseudo-likelihood, no truth) = 0.12. By dev RMSE tau = 0 (B = A) would be chosen; B uses the EB value as registered.
  Real kappa_v: the synthetic kappa_v mapped to ARPA vowels (`bench/real_data.py`), c_ref transferred unchanged.
- Dev results (optimistic, tuned on this data; log s vs log s_true): slope fixed5000 0.18, fixed5500 0.01, m0fit 0.36, escudero 0.21, A 0.36, B 0.26;
  RMSE 0.116, 0.135, 0.108, 0.142, 0.103, 0.132; test-retest ICC 0.83, 0.79, 0.86, 0.15, 0.71, 0.40. (`bench/dev_tuning.log`)

## Metrics (frozen `bench/metrics.py`; real checks `bench/real_checks.py`)
Slope of log s_hat on log s_true, bias, sd, RMSE, ICC(2,1), test-retest median |sA/sB - 1|, F0 slope, coverage of 95% token-bootstrap intervals (100 draws,
the whole method re-run); speaker-bootstrap CIs (2000). Real: ICC all-speaker and within-sex, median |sA/sB - 1| over disjoint sentence halves,
F0-tercile slope, male/female ratio; WORLD: envelope warps 0.90, 0.95, 1.05, 1.10 (expect ratio = alpha), F0 x0.70 and x1.40 (expect ratio 1), first 12 sentences per speaker.

## Expectations (stated before scoring)
1. Absolute accuracy is poor for every method on the synthetic test: slopes well below 1 (dev 0.0 to 0.4), because DAP order 10 loses the low F1/F2 of close vowels at
   long tract lengths and high F0; the compression is shared by all methods and is a finding about the estimator, not about the ceiling rule.
2. A has the lowest synthetic RMSE and the best slope among methods (dev: 0.103 vs 0.108 m0fit, 0.116 fixed 5000); the margins will be small, inside the CIs.
3. The slope of A is closer to 1 than the slope of fixed 5000; the ICC of A is NOT expected to beat the fixed ceilings (dev ICC 0.71 vs 0.83).
4. B is no better than A (tau_EB > 0 only through the noisy likelihood); Escudero has the worst ICC and RMSE.
5. A converges from all three starts for at least 90% of test units; median start spread below 0.02 in log s.
6. Real test: fixed ceilings are at least as stable as A, B and Escudero (as in M0); A's within-sex ICC is within the CI of the fixed ceilings.
7. WORLD: no method gives warp ratios equal to alpha; ratios are compressed towards 1 for all methods; A is closer to alpha than fixed 5000 for the four warps.
   F0 shifts: |ratio - 1| below 3% for fixed ceilings.
Decision rule for "winner": lowest synthetic-test RMSE with non-overlapping-CI claims only where the CIs separate; real-test ICC reported as the secondary criterion.
