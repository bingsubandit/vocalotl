# Results (scored once, 2026-12-12; numbers as printed in `test_scoring.log`, all in `test_results.json`)

Tuned on dev only: c_ref 5092 Hz, kappa_v 0.92 to 1.33, tau_EB 0.12. Pre-registered expectations: `PREREGISTRATION.md` (committed before this scoring).
Truth gates A and B passed (`vtlgen/gate2-result.txt`); the truth labelling was revised once before scoring (see README).

## Synthetic test (120 speakers x 5 F0 bands, held-out vowels e o I U @; log s vs log s_true; 95% speaker-bootstrap CI)
| method | slope (ideal 1) | sd | RMSE | ICC | retest med | F0 slope (ideal 0) | coverage (0.95) |
|---|---|---|---|---|---|---|---|
| fixed 5000 | 0.26 [0.20,0.32] | 0.078 | 0.099 [0.090,0.109] | 0.83 | 2.3% | 0.037 | 0.37 |
| fixed 5500 | 0.09 [0.01,0.16] | 0.082 | 0.119 [0.105,0.132] | 0.81 | 2.3% | 0.019 | 0.34 |
| M0 fit | 0.69 [0.60,0.79] | 0.080 | 0.083 [0.074,0.091] | 0.76 | 2.9% | 0.029 | 0.60 |
| Escudero | 0.19 [0.08,0.29] | 0.149 | 0.168 [0.154,0.183] | 0.30 | 3.9% | 0.029 | 0.53 |
| A | 0.02 [-0.19,0.21] | 0.198 | 0.235 [0.209,0.262] | 0.73 | 2.7% | 0.072 | 0.46 |
| B | 0.13 [-0.01,0.27] | 0.172 | 0.201 [0.177,0.223] | 0.25 | 3.8% | 0.004 | 0.58 |
A from three starts (0.85, 1, 1.15): 99% of units converge, median start spread 0.001 in log s, p95 0.62, max 0.73 (several fixed points, as the plan warned).
Truth exclusions (ambiguous formants per speaker, by tract-length bin 0..5): 0.30 0.10 0.15 0.50 0.60 0.10.

## Real test (30 VCTK, 30 LibriSpeech dev-clean; consistency checks; CIs in `test_results.json`)
| method | VCTK ICC all / within-sex | VCTK median halves | Libri ICC all / within-sex | Libri median halves | F0 slope V / L |
|---|---|---|---|---|---|
| fixed 5000 | 0.93 / 0.77 | 1.7% | 0.98 / 0.93 | 1.5% | -0.006 / 0.015 |
| fixed 5500 | 0.96 / 0.84 | 1.7% | 0.98 / 0.95 | 1.1% | 0.011 / 0.026 |
| M0 fit | 0.95 / 0.76 | 1.9% | 0.94 / 0.83 | 1.5% | 0.029 / 0.046 |
| Escudero | 0.97 / 0.87 | 1.3% | 0.98 / 0.95 | 1.0% | 0.003 / 0.039 |
| A | 0.77 / 0.48 | 2.3% | 0.97 / 0.90 | 1.2% | -0.017 / -0.015 |
| B | 0.96 / 0.85 | 1.9% | 0.97 / 0.89 | 1.8% | -0.001 / 0.064 |
Male/female ratio of s: 0.84 to 0.88 for every method. (The all-speaker ICC is inflated by the sex difference.)

## WORLD checks (real test voices, first 12 sentences; ratio of s_hat to the original; expected = alpha for warps, 1 for F0 shifts)
| method | warp 0.90 | 0.95 | 1.05 | 1.10 | F0 x0.70 | F0 x1.40 |
|---|---|---|---|---|---|---|
| fixed 5000 (VCTK) | 0.933 | 0.976 | 1.031 | 1.052 | 1.008 | 1.001 |
| M0 fit | 0.913 | 0.964 | 1.054 | 1.104 | 1.010 | 1.001 |
| Escudero | 0.910 | 0.961 | 1.054 | 1.108 | 1.008 | 0.996 |
| A | 0.919 | 0.970 | 1.061 | 1.102 | 1.015 | 0.999 |
| B | 0.909 | 0.961 | 1.052 | 1.101 | 1.007 | 0.999 |
(LibriSpeech is similar.) Fixed ceilings are compressed (a 10% warp gives 5 to 7%) because formants that shift past the fixed ceiling are lost; every method that moves
its ceiling recovers 91 to 99% of the warp. F0 shifts move s_hat by at most 1.5%.

## Verdict
- No method recovers the scale well on the synthetic test: slopes are 0.0 to 0.7. The realistic benchmark exposes strong compression of the DAP order-10 scale estimate; the F1/F2 of close vowels at long tract lengths and high F0 are lost.
- The pre-registered expectation that A wins is wrong. On the held-out vowels A has the WORST RMSE (0.235) and slope about 0; on the dev vowels it was marginally best (0.103). The winner on the synthetic test is the M0 "fit" argmin (RMSE 0.083, slope 0.69), clearly ahead of every fixed ceiling (RMSE 0.099 to 0.119) and of A, B and Escudero. On real voices the fixed ceilings and Escudero are as stable as anything (ICC within-sex 0.84 to 0.95), A is the least stable on VCTK (0.48).
- Expectation outcomes: (1) shared compression confirmed, (2) A lowest RMSE: failed, (3) slope of A closer to 1 than fixed 5000: failed, (4) B no better than A: failed (B better on test RMSE), Escudero worst: failed (A worst), (5) convergence 99% and median spread 0.001: held, p95 0.62: multiple fixed points, (6) real: A within CI of fixed within-sex ICC: failed on VCTK, held on LibriSpeech, (7) adaptive methods closer to alpha than fixed 5000: held; F0 shifts below 3%: held.
- Reading: the self-consistent ceiling (A) is unstable because F1..F3 from DAP depend non-smoothly on the ceiling, so the fixed point wanders; the vowel-specific kappa_v tuned on dev vowels did not transfer to the held-out vowels. Not changed after seeing test data.

## Deviations and limits
Truth: closed glottis (voicing raises F1 in the audio); labelling revised before scoring; ambiguous formants dropped. JD2 check not run (no loadable file). Real: mic2 check not repeated; kappa_v mapped from JD3 vowels to ARPA vowels; c_ref transferred from the synthetic dev set. Escudero used the per-speaker (not per-vowel) ceiling.
The test-vowel kappa_v come from dev speakers, so the held-out-vowel penalty of A measures kappa_v transfer, not only the ceiling idea. 
