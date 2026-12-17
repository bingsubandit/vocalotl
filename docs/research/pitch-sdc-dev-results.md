# Pitch SDC and multi-session alerts: dev results

2026-12-17. Dev only (Common Voice folds 0-3). The locked set was not touched. Aggregates only; no speaker id, clip id or per-speaker value appears here.
Draft: `docs/research/prereg-pitch-sdc-alerts-DRAFT.md`. Code: `bench/pitch_sdc_dev.py` with `bench/pitch_sdc_load.py` (reads the private files of release `cv-sessions`; seed 20261217): `python3 -I bench/pitch_sdc_dev.py --splits data/splits/m3_speakers_commonvoice.json --out OUT.md <sessions_dev_*.jsonl>`.

## Data and how the files were recovered

- The release `cv-sessions` held only 3 of the 6 subset outputs of the first dev pass (374 of 518 speakers, 22 F). The other three subsets (americ-079c33be 89 speakers, south-9d6029b6 54, malays-80cb1833 1) were missing: the output name `sessions_dev_<k>of<n>.jsonl` does not contain the subset, the subsets were dispatched with the same shard counts, and `gh release upload --clobber` let the last finisher replace the others.
- Re-run on 2026-12-17 (dev only, unused shard counts so the names cannot collide): americ-079c33be as 3 shards, south-9d6029b6 as 5 shards, malays-80cb1833 as shard 0 of 6. All 9 runs succeeded. The malays shard wrote no file (its one listed speaker is not in shard 0 of 6, so the run skipped the upload).
- Analysed: **517 of the 518 listed dev speakers** (F 121, M 396). Missing: 1 speaker (malays subset), 0.2%.
- Rule choices the draft leaves open, fixed before looking at results:
  - a session counts when its table size is at least 12 clips, it is complete (12 usable clips) and it passes the measure's rule (pitch: at least 2 s of uncensored gated F0 and a value; resonance: criterion `fuse`, no fallback). All 1,632 complete sessions of at least 12 clips passed both;
  - the pair is the two largest usable sessions by table size (ties to the earlier), d = later - earlier;
  - SDC = 1.96 sd(d), the formula of `sess_sdc` in `bench/m3b_report.py` (equal to 1.96 sqrt(2) SEM with SEM = sd(d)/sqrt(2)); for resonance, expm1 of it;
  - "hum-flagged" (R4) is a proxy, because the R4 flags are private per-speaker: hum found in at least half the blocks of any of the speaker's sessions. The device proxy is a different native sample rate between the two sessions (band limit is not recorded);
  - alert looks use the first 6 usable sessions in order; c_n is the smallest value with at most 5% of speakers alerted at any look (strict >);
  - at least 50 speakers reach 1+n sessions for both n, so c_n comes from the real sequences (no padding). The padded sequences (200 redraws per speaker of the speaker's own values, to 6 sessions; no drift: optimistic) serve the known-shift arm, which needs 6 sessions, and the leave-one-fold-out check;
  - known-shift arm: a shift of random sign is added to the values only, from a random session 2..K-n+1 onward; "alerted within n sessions" = an alert at a look from the shift's first session to its n-th.

## Counts

- Dev speakers with output: 517 (F 121, M 396); by fold and sex: fold 0 F 32 / M 110; fold 1 F 32 / M 105; fold 2 F 32 / M 97; fold 3 F 25 / M 84
- Session lines: 2065; of at least 12 clips in the table: 1654; complete (12 usable clips): 1632.
- Usable pitch (2 s rule): 1632 sessions; speakers with at least 2: 507 (F 119); with 3: 191; with 4: 96.
- Usable resonance (fuse): 1632 sessions; speakers with at least 2: 507 (F 119); with 3: 191; with 4: 96.

## Pitch (F0 median, semitones): cross-session SDC of the two largest sessions

| group | SDC = 1.96 sd(d) [95% speaker-bootstrap CI] | mean d (later - earlier) [CI] |
|---|---|---|
| all | 3.32 [2.87, 3.78] st (n 507) | -0.01 [-0.16, +0.14] st |
| F | 3.26 [2.27, 4.37] st (n 119) | -0.24 [-0.54, +0.02] st |
| M | 3.33 [2.87, 3.82] st (n 388) | +0.06 [-0.11, +0.24] st |
| fold 0 | 3.51 [2.62, 4.52] st (n 137) | -0.24 [-0.55, +0.05] st |
| fold 1 | 2.86 [2.46, 3.26] st (n 134) | +0.13 [-0.11, +0.37] st |
| fold 2 | 3.12 [2.64, 3.55] st (n 128) | +0.09 [-0.18, +0.37] st |
| fold 3 | 3.79 [2.48, 5.08] st (n 108) | -0.01 [-0.40, +0.33] st |
| without hum-flagged speakers (proxy: hum found in at least half the blocks of any session) | 3.32 [2.69, 3.96] st (n 268) | +0.04 [-0.16, +0.23] st |
| pairs with the same native sample rate | 3.11 [2.77, 3.47] st (n 449) | +0.01 [-0.13, +0.15] st |
| pairs with a different native sample rate (device proxy) | 4.64 [2.47, 6.69] st (n 58) | -0.18 [-0.83, +0.38] st |

Frozen value by the draft's rule (upper CI end rounded up to 0.1 st): **3.8 st**, `SDC_F0_REL` = 2^(3.8/12) - 1 = **24.54%**. Point estimate 3.32 st = 21.15%.

Days between the two sessions are unknown; the median gap of the pair in session indices is 1 and the share of pairs that are adjacent sessions is 75%.

## Resonance (fuse scale, log): cross-session SDC of the two largest sessions

| group | SDC = 1.96 sd(d) [95% speaker-bootstrap CI] | mean d (later - earlier) [CI] |
|---|---|---|
| all | 6.88% [6.26, 7.52] (n 507) | -0.00 [-0.00, +0.00] (log units) |
| F | 5.37% [4.65, 6.08] (n 119) | +0.00 [-0.00, +0.01] (log units) |
| M | 7.28% [6.58, 8.03] (n 388) | -0.00 [-0.01, +0.00] (log units) |
| fold 0 | 7.63% [6.20, 9.10] (n 137) | -0.00 [-0.01, +0.01] (log units) |
| fold 1 | 6.05% [5.14, 6.87] (n 134) | -0.00 [-0.01, +0.00] (log units) |
| fold 2 | 6.38% [5.30, 7.43] (n 128) | -0.00 [-0.01, +0.00] (log units) |
| fold 3 | 7.46% [6.23, 8.60] (n 108) | -0.00 [-0.01, +0.00] (log units) |
| without hum-flagged speakers (proxy: hum found in at least half the blocks of any session) | 6.70% [5.91, 7.48] (n 268) | -0.00 [-0.01, +0.00] (log units) |
| pairs with the same native sample rate | 6.80% [6.23, 7.41] (n 449) | -0.00 [-0.00, +0.00] (log units) |
| pairs with a different native sample rate (device proxy) | 6.89% [4.70, 8.81] (n 58) | -0.01 [-0.02, -0.01] (log units) |

Compare: dev fuse figure of `bench/RESULTS_v3.md` 4.27% (m3b dev), locked 5.08% (n 29), LibriSpeech 3.54%. Here: 6.88% [6.26, 7.52].

Days between the two sessions are unknown; the median gap of the pair in session indices is 1 and the share of pairs that are adjacent sessions is 75%.

## Two-session rule on dev pairs

- Pitch, threshold point SDC: 23 of 507 dev pairs exceed it (4.5% [2.9, 6.7] Clopper-Pearson); in-sample, these pairs have no intervention.
- Pitch, threshold frozen 3.8 st: 14 of 507 dev pairs exceed it (2.8% [1.5, 4.6] Clopper-Pearson); in-sample, these pairs have no intervention.

Sensitivity of the two-session rule to a sustained pitch shift added to one session of each dev pair (frozen threshold):

| shift | pairs alerted |
|---|---|
| +-0.5 st | 3.1% [2.1, 4.3] (both signs pooled; intervals treat pairs as independent) |
| +-1.0 st | 4.0% [2.9, 5.4] (both signs pooled; intervals treat pairs as independent) |
| +-2.0 st | 11.1% [9.3, 13.2] (both signs pooled; intervals treat pairs as independent) |
| +-3.0 st | 25.6% [23.0, 28.4] (both signs pooled; intervals treat pairs as independent) |

Resonance, the deployed threshold (5.08%, without the reading-uncertainty term):

- False reliable changes on dev pairs at 5.08%: 59 of 507 (11.6%).
- Sensitivity to a sustained 2% change: 18.2% of dev pairs alerted (both signs pooled).
- Sensitivity to a sustained 3% change: 27.2% of dev pairs alerted (both signs pooled).
- Sensitivity to a sustained 5% change: 49.2% of dev pairs alerted (both signs pooled).

## Multi-session alert rules

Padding when fewer than 50 speakers reach 1+n sessions: each speaker's sequence is completed to 6 sessions by 200 redraws of the speaker's own values.

### Alert rules, pitch (semitones)

Speakers with at least 2 usable sessions: 507. Looks at sessions 1+n..6; threshold c_n = smallest value with a dev false-alert rate of at most 5%.

| n | speakers with 1+n sessions | sequence set used for c_n | c_n | c_n / two-session SDC | false alerts at c_n, padded sequences (in-sample) | leave-one-fold-out false alerts (held-out fold) |
|---|---|---|---|---|---|---|
| 2 | 191 | real sessions | 3.09 st (padded-only: 2.87 st) | 0.93 | 4.2% [2.8, 5.8] | fold 0: 4.7% (c 2.87 st); fold 1: 1.9% (c 3.09 st); fold 2: 8.7% (c 2.82 st); fold 3: 4.6% (c 2.87 st) |
|   | real sequences only: 191 speakers | real sessions | same c | - | 4.7% [2.2, 8.8] (Clopper-Pearson) | |
| 3 | 96 | real sessions | 2.63 st (padded-only: 2.45 st) | 0.79 | 3.3% [2.3, 4.5] | fold 0: 6.6% (c 2.35 st); fold 1: 2.2% (c 2.53 st); fold 2: 6.9% (c 2.35 st); fold 3: 4.2% (c 2.50 st) |
|   | real sequences only: 96 speakers | real sessions | same c | - | 4.2% [1.1, 10.3] (Clopper-Pearson) | |

Known-shift arm (padded sequences, no drift; the shift is added to the values only, so the F0-formant coupling is not modelled). Share alerted within n sessions of the start, speaker-bootstrap 95% interval.

| shift | n = 2 (c 3.09 st) | n = 3 (c 2.63 st) |
|---|---|---|
| +-0.5 st | 3.1% [2.2, 4.2] | 4.8% [3.7, 6.2] |
| +-1.0 st | 5.0% [3.9, 6.3] | 7.2% [5.9, 8.6] |
| +-2.0 st | 12.9% [11.4, 14.5] | 20.9% [19.2, 22.7] |
| +-3.0 st | 40.5% [39.5, 41.5] | 70.5% [68.9, 72.1] |

### Alert rules, resonance (log scale, fuse)

Speakers with at least 2 usable sessions: 507. Looks at sessions 1+n..6; threshold c_n = smallest value with a dev false-alert rate of at most 5%.

| n | speakers with 1+n sessions | sequence set used for c_n | c_n | c_n / two-session SDC | false alerts at c_n, padded sequences (in-sample) | leave-one-fold-out false alerts (held-out fold) |
|---|---|---|---|---|---|---|
| 2 | 191 | real sessions | 6.93% (padded-only: 6.79%) | 1.01 | 4.6% [3.2, 6.3] | fold 0: 3.7% (c 6.93%); fold 1: 2.6% (c 7.01%); fold 2: 4.8% (c 6.79%); fold 3: 11.2% (c 6.37%) |
|   | real sequences only: 191 speakers | real sessions | same c | - | 4.7% [2.2, 8.8] (Clopper-Pearson) | |
| 3 | 96 | real sessions | 6.01% (padded-only: 5.58%) | 0.88 | 3.3% [2.3, 4.5] | fold 0: 6.7% (c 5.27%); fold 1: 3.7% (c 5.68%); fold 2: 4.0% (c 5.66%); fold 3: 6.0% (c 5.40%) |
|   | real sequences only: 96 speakers | real sessions | same c | - | 4.2% [1.1, 10.3] (Clopper-Pearson) | |

Known-shift arm (padded sequences, no drift; the shift is added to the values only, so the F0-formant coupling is not modelled). Share alerted within n sessions of the start, speaker-bootstrap 95% interval.

| shift | n = 2 (c 6.93%) | n = 3 (c 6.01%) |
|---|---|---|
| +-2% | 4.8% [3.7, 5.9] | 6.3% [5.0, 7.6] |
| +-3% | 7.3% [6.0, 8.7] | 10.3% [8.8, 11.8] |
| +-5% | 19.5% [18.0, 21.1] | 31.1% [29.4, 32.8] |

## Reading the numbers

- **Pitch SDC is large: 3.32 st [2.87, 3.78] over 507 speakers** (point 21.2% of F0). The distribution is heavy-tailed (excess kurtosis 8.7): the robust sd (1.48 MAD) is 1.21 st against 1.69 st, the median |d| is 0.82 st, the 95th percentile of |d| is 3.2 st. Most sessions agree within about 1 st and a few pairs differ by a lot (octave-like errors, device or voice-use changes). The device proxy gives 4.6 st [2.5, 6.7] when the native sample rate changes (58 pairs) against 3.1 st for the same rate (449 pairs). F and M are alike (3.26 and 3.33 st), the mean d is within ±0.5 st in every group, and the folds range from 2.86 to 3.79 st with overlapping intervals.
- **Resonance (fuse) cross-session SDC on the same sessions is 6.88% [6.26, 7.52]**, above both 4.27% (m3b dev) and 5.08% (m3b locked, 29 speakers); 5.08% lies outside this interval. Differences from the m3b figure: 12 clips (about 60 s) per session with different sentences, 507 speakers instead of 29, no 60-token rule. On the 507 dev pairs, the deployed 5.08% threshold (without the reading-uncertainty term of `reliableChange`, which can only lower the rate) alerts 11.6% with no intervention, and a sustained 2%, 3% or 5% change alerts 18%, 27% and 49%. F is lower (5.37%) than M (7.28%); the folds range from 6.05% to 7.63%.
- **Two-session pitch rule**: with the frozen value 3.8 st (upper CI end, rounded up), 2.8% of dev pairs exceed it (in-sample). A sustained 2 st change alerts 11% of pairs, 3 st alerts 26%. The rule is safe and nearly blind to the changes people are likely to make in weeks.
- **Averaging sessions helps only modestly.** At the 5% false-alert rate, c_2 is 3.09 st and c_3 is 2.63 st for pitch (0.93 and 0.79 of the pair SDC), and 6.93% and 6.01% for resonance (1.01 and 0.88 of the pair SDC). The noise is mostly persistent per session (device, setting, voice use) and the baseline is a single session, so averaging the last n removes only part of it. Sensitivity within n = 3 sessions (padded, no drift): pitch 2 st 21%, 3 st 71%; resonance 2% 6%, 3% 10%, 5% 31%. A sustained 2-3% resonance change is essentially not detectable by this rule with 12-clip sessions.
- **Held-out check (leave one fold out, padded sequences)**: false-alert rates on the held-out fold range 1.9-8.7% (pitch n = 2), 2.2-6.9% (pitch n = 3), 2.6-11.2% (resonance n = 2) and 3.7-6.7% (resonance n = 3). The 5% target holds on average, but fold 2 (pitch) and fold 3 (resonance n = 2) exceed it: with 100-140 speakers per fold the false-alert rate is known only to within several points. The locked set has 75 speakers.
- **Locked set size**: of 507 dev speakers with a pair, 191 reach 3 usable sessions (n = 2) and 96 reach 4 (n = 3), that is 38% and 19%. Scaled to 75 locked speakers, about 28 (n = 2) and 14 (n = 3) are expected to reach 1+n sessions, below the draft's 30 for scoring. As the draft is written, expect both alert rules to be "not scorable" on the locked set.
- Limits: sessions are not days (75% of the pairs are adjacent sessions in clip order); devices are mixed; hum and device flags are proxies; c_n was set on these dev data, so the in-sample false-alert rates (4-5%) hold by construction.
