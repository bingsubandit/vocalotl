# Results: can resonance be shown live? (M4c, 2026-12-18)

Scored once on confirm, as pre-registered in `prereg-live-resonance.md` (registration commit b97c0f1; fixes before any data was read: 265b366 script rename, d967876 parquet source). Data: run 50279161774 (`live-resonance.yml`), 80 of 80 speakers, every take B with a fuse reading; B streams median 109 s. Artifacts sha256: shard 0 `2036f438…`, 1 `8a40bf29…`, 2 `df191a60…`, 3 `1cd1a07a…`. Scorer output: `bench/live/explore.txt`, `bench/live/confirm.txt`. Nothing was changed after explore except reading the calibration constants (L1 +0.013/+0.012, L2 −0.007/−0.016, L3 /IY/ −0.011, /UW/ +0.005 ln).

## Decision: **don't ship**

No candidate passes all nine criteria. Practice stays without live resonance.

## Confirm (60 speakers; ln units; limit of agreement bound ±0.073 = 7.6 %)

| | L1 3 s | L1 6 s | L2 3 s | L2 6 s | L3 /IY/ 1 s | L3 /UW/ 1 s |
|---|---|---|---|---|---|---|
| 1 bias (≤ 0.02) | −0.004 ✓ | −0.004 ✓ | +0.010 ✓ | +0.015 ✓ | −0.007 ✓ | +0.008 ✓ |
| 2 sex difference (≤ 0.03) | −0.011 ✓ | −0.012 ✓ | **−0.047** | **−0.031** | −0.002 ✓ | +0.003 ✓ |
| 3 within-sex r (≥ 0.80) | **0.76** | **0.78** | **0.50** | **0.54** | 0.80 ✓ | **0.55** |
| 4 limits of agreement | **−0.158, +0.149** | **−0.127, +0.118** | **−0.178, +0.198** | **−0.158, +0.188** | **−0.074**, +0.061 | **−0.126, +0.141** |
| 5 repeat SD (≤ 0.03) | **0.039** | 0.029 ✓ | **0.058** | **0.046** | 0.024 ✓ | 0.024 ✓ (7 speakers) |
| 6 coverage (≥ 0.90) | 0.95 ✓ | 1.00 ✓ | 0.95 ✓ | 1.00 ✓ | **0.86** | **0.87** |
| 7 warp slope (fuse 0.94) | 0.86 ✓ | 0.88 ✓ | **0.59** | **0.67** | 0.86 ✓ | **0.79** |
| 8 F0 ×0.7 / ×1.4 vs fuse | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 9 p95 cost / latency | 5.5 ms / 211 ms ✓ | 5.5 / 211 ✓ | 4.3 / 208 ✓ | 4.6 / 209 ✓ | 4.3 / 208 ✓ | 4.4 / 208 ✓ |
| fails | 3, 4, 5 | 3, 4 | 2-5, 7 | 2-5, 7 | 4, 6 | 3, 4, 6, 7 |

Secondary, not registered as a criterion: SD of (mean live − fuse of the other take A) 0.053-0.069 for L1/L2, 0.032 for /IY/.

## Predictions against outcomes

| | Predicted | Outcome |
|---|---|---|
| L1 | r 0.60-0.85, LoA half-width 8-14 %, warp 0.9-1.4; fails 4 | r 0.76-0.78 ✓, LoA 12-16 % (3 s slightly above), warp 0.86-0.88 (below: it undershoots, not overshoots); fails 3, 4 (and 5 at 3 s) |
| L2 | r 0.40-0.75, sex difference 0.02-0.06, LoA 10-18 %, warp 0.7-0.95; fails 2, 4, 5 | all as predicted except warp 0.59-0.67 (worse) |
| L3 | /IY/ r 0.60-0.85, LoA 8-12 %; /UW/ worse, short streams | /IY/ r 0.80, LoA 6-7 % (better than predicted); /UW/ worse as predicted (median stream 1.8 s) |
| Overall | don't ship 70 % | don't ship |
| Cost | passes | 4-6 ms p95 natively, all pass |

## What it means

- **Running speech is not viable with these designs.** Without vowel identity, vowel choice and size trade off: L1 tracks only about three quarters of a real shift (warp 0.86-0.88) and single 6 s readings stray ±12 % from the saved take; L2 is worse and biased by sex (F0 pulls the pooled formants). A live number would often disagree with the check-in by more than the 7.6 % change threshold.
- **A held /IY/ came close.** Its lower agreement limit misses by 0.001 (−7.4 % against −7.3 %) and coverage is 0.86, both on a stand-in: short /IY/ vowels from reading joined with gaps. /UW/ fails clearly (fronting varies by speaker; little material).

## Recommendation

1. Don't ship live resonance now (registered outcome).
2. If wanted, one follow-up with its own registration: **held /IY/ only** ("heed"), on real held vowels of 1-2 s (pilot recordings, or a licensed held-vowel set), same criteria. Longer steady vowels should help coverage and agreement, but this test cannot show that.
3. Running speech: stop. A further vowel-agnostic design would need a new idea (for example joint vowel recognition), not tuning of these.
