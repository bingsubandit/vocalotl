# Pitch SDC and multi-session alerts: locked-set results

Registered: `docs/research/prereg-pitch-sdc-alerts-DRAFT.md` (Amendment 1 and the lead decisions of 2026-12-17). Code: `bench/pitch_sdc_locked.py` with `bench/pitch_sdc_dev.py` helpers, seed 20261218. Scored once. Aggregates only.

## Counts

- Speakers listed: 75; with session lines: 75 (F 8, M 67); without: 0.
- Session lines: 336; complete sessions of at least 12 clips: 258.
- Usable pitch sessions: 258; speakers with a pair (at least 2): 74; with 3: 29; with 4: 17.
- Usable resonance sessions: 258; speakers with a pair (at least 2): 74; with 3: 29; with 4: 17.

## Pitch (F0 median, semitones): two-session SDC and rule

| group | SDC = 1.96 sd(d) [95% speaker-bootstrap CI] | mean d [CI] |
|---|---|---|
| all | 5.15 [2.66, 7.79] st (n 74) | -0.51 [-1.16, +0.00] st |
| F (descriptive) | 3.62 [1.35, 4.50] st (n 8) | -0.68 [-1.90, +0.40] st |
| M | 5.32 [2.55, 8.15] st (n 66) | -0.49 [-1.20, +0.06] st |
| without hum-flagged speakers (proxy) | 6.28 [2.27, 9.94] st (n 41) | -0.70 [-1.78, +0.11] st |
| same native sample rate | 3.15 [2.46, 3.79] st (n 60) | -0.31 [-0.70, +0.08] st |
| different native sample rate (device proxy) | 10.00 [2.03, 15.81] st (n 14) | -1.37 [-4.37, +0.48] st |

Two-session rule, frozen 3.8 st: 3 of 74 locked pairs exceed it = **4.1%** [0.8, 11.4] (Clopper-Pearson). Target at most 5%.

- A sustained 0.5 st change in one session of each pair alerts 4.7% of pairs (both signs).
- A sustained 1.0 st change in one session of each pair alerts 6.1% of pairs (both signs).
- A sustained 2.0 st change in one session of each pair alerts 14.2% of pairs (both signs).
- A sustained 3.0 st change in one session of each pair alerts 27.0% of pairs (both signs).

## Resonance (fuse scale): two-session SDC and rule

| group | SDC = 1.96 sd(d) [95% speaker-bootstrap CI] | mean d [CI] |
|---|---|---|
| all | 6.48% [5.07, 7.85] (n 74) | -0.00 [-0.01, +0.00] (log units) |
| F (descriptive) | 2.34% [0.60, 3.35] (n 8) | +0.00 [-0.01, +0.01] (log units) |
| M | 6.83% [5.22, 8.34] (n 66) | -0.00 [-0.01, +0.00] (log units) |
| without hum-flagged speakers (proxy) | 6.10% [4.48, 7.51] (n 41) | +0.00 [-0.01, +0.01] (log units) |
| same native sample rate | 6.54% [4.92, 8.11] (n 60) | -0.00 [-0.01, +0.01] (log units) |
| different native sample rate (device proxy) | 6.28% [3.20, 8.47] (n 14) | -0.01 [-0.03, +0.00] (log units) |

Two-session rule, frozen 7.6%: 2 of 74 locked pairs exceed it = **2.7%** [0.3, 9.4] (Clopper-Pearson). Target at most 5%.
For comparison, the previous 5.08%: 9 of 74 = 12.2% [5.7, 21.8].

- A sustained 2% change in one session of each pair alerts 5.4% of pairs (both signs).
- A sustained 3% change in one session of each pair alerts 8.1% of pairs (both signs).
- A sustained 5% change in one session of each pair alerts 19.6% of pairs (both signs).

## Multi-session alert rules (frozen thresholds)

A rule is scored only if at least 30 locked speakers have 1+n usable sessions; otherwise it is "not scorable" and decides nothing. False alert = an alert at any look 1+n..6 of a speaker's real sessions (no intervention). The padded rate (sequences completed to 6 by redrawing each speaker's own values, no drift) is secondary and optimistic.

| rule | frozen c_n | speakers with 1+n sessions | scorable | false alerts, real sequences (CP 95%) | secondary: padded (speaker bootstrap) |
|---|---|---|---|---|---|
| pitch, n = 2 | 3.10 st | 29 | no | not scorable | 6.0% [1.8, 10.7] |
| pitch, n = 3 | 2.70 st | 17 | no | not scorable | 5.8% [2.1, 10.3] |
| resonance, n = 2 | 7.00% | 29 | no | not scorable | 5.6% [1.4, 11.0] |
| resonance, n = 3 | 6.10% | 17 | no | not scorable | 4.6% [1.0, 9.0] |

Known-shift arm on locked sequences (padded, no drift; secondary, descriptive; share alerted within n sessions of the start):

| shift | pitch n = 2 | pitch n = 3 | resonance n = 2 | resonance n = 3 |
|---|---|---|---|---|
| pitch ±0.5 st / resonance ±2% | 5.1% [2.3, 8.3] | 5.8% [2.8, 9.6] | 5.0% [2.1, 8.3] | 6.0% [2.5, 10.3] |
| pitch ±1.0 st / resonance ±3% | 6.5% [3.4, 10.1] | 9.1% [5.5, 13.2] | 6.5% [3.3, 10.2] | 8.6% [4.8, 12.9] |
| pitch ±2.0 st / resonance ±5% | 14.6% [10.3, 19.0] | 22.1% [17.4, 26.9] | 17.5% [13.3, 21.8] | 25.7% [21.5, 30.1] |
| pitch ±3.0 st | 39.9% [36.7, 42.8] | 70.5% [66.5, 74.9] | - | - |

## Predictions next to outcomes

| registered prediction | outcome | |
|---|---|---|
| Pitch SDC inside 2.4-4.2 st | 5.15 st [2.66, 7.79] | **missed** |
| Mean d within ±0.5 st | -0.51 st | **missed** |
| Two-session false reliable-change rate at most 5% | 4.1% [0.8, 11.4] | met |
| Resonance SDC inside 5.6-8.2% | 6.48% [5.07, 7.85] | met |
| Resonance two-session false reliable-change rate at 7.6% at most 5% | 2.7% [0.3, 9.4] | met |
| Pitch sensitivity at n = 3 for 3 st at least 60% (padded) | 70.5% [66.5, 74.9] | met |
| Pitch sensitivity at n = 3 for 2 st at most 35% (padded) | 22.1% [17.4, 26.9] | met |
| Resonance sensitivity at n = 3 for a 2% change at most 50% (padded) | 6.0% [2.5, 10.3] | met |

## What ships (lead decision 4, fixed before scoring)

| item | rule | verdict |
|---|---|---|
| pitch pair | pitch reliable change = max(reading range, 3.8 st), ships if the locked false reliable-change rate is at most 5%; otherwise no pitch reliable-change claim | SHIPS: false reliable-change rate 4.1% at 3.8 st |
| resonance pair | resonance reliable change = max(reading range, 7.6%), same condition; otherwise no resonance claim (SDC_SCALE_REL stays a lead decision) | SHIPS: false reliable-change rate 2.7% at 7.6% |
| pitch n = 2 | multi-session alert ships only if scorable and the locked false-alert rate is at most 5% | does not ship (not scorable): not scorable (fewer than 30) |
| pitch n = 3 | same | does not ship (not scorable): not scorable (fewer than 30) |
| resonance n = 2 | same | does not ship (not scorable): not scorable (fewer than 30) |
| resonance n = 3 | same | does not ship (not scorable): not scorable (fewer than 30) |

Limits: as in `docs/research/pitch-sdc-dev-results.md` (sessions are not days, devices are mixed, hum and device flags are proxies; 8 F speakers on the locked list, so sex results are descriptive; the padded arm has no drift and no F0-formant coupling).
