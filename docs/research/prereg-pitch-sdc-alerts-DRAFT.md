# DRAFT pre-registration: pitch SDC and multi-session alerts

Draft, 2026-12-15, with the lead's decisions at the end. Not yet a registration. No session statistic exists yet on any Common Voice speaker, dev or locked.

Aims: a cross-session pitch SDC for `SDC_F0_REL` (null in `app/src/lib/change.ts`), and k-session alerts for pitch and resonance with at most 5% false alerts.

## Data
- Common Voice 26.0, cue tables v2.1. Sessions follow Amendment 6 of `bench/PREREGISTRATION_v3.md`: a clip-number gap over 50,000 starts a new session.
- Eligible: labelled F or M, not excluded, not on the R3 list, at least 2 sessions of at least 12 clips (the v3 draw rule).
- Dev: eligible speakers of folds 0-3 of `data/splits/m3_speakers_commonvoice.json`. Fold sizes (all speakers): F 264/263/263/255, M 846/841/840/829. No public file gives the eligible count.
- Locked set, scored once: eligible fold-4 speakers, minus the 30 in `bench/real/m3b_test_list_v3_commonvoice.json`. That is 105 eligible (23 F, 82 M) minus 30, so 75 remain (8 F, 67 M).
- Each session uses its first 12 usable clips (about 60 s, like one app recording).

## Measures
- Pitch: session median F0 in semitones, as the app computes it.
  - Frames inside speech, after hum removal (`f0_gated_clean` via `gate_f0`, `crates/dsp/src/analysis.rs` lines 69 and 419 at HEAD).
  - Frames above the censor floor (`crates/dsp/src/f0.rs` lines 15 and 339).
  - At least 2 s of such frames (`app/src/lib/analysis.ts` line 225, `quality.ts` line 18).
  - Semitones are 12 log2(f/ref) (`progress.ts` line 20).
  - The 12 clips are pooled (`crates/pipeline/README.md` line 40).
- Resonance: the fuse scale `s` (method 2, `docs/method-v2.md`), on the log scale.

## Pitch SDC
- One pair per speaker: the two largest sessions. d = later minus earlier, in semitones.
- SEM = SD(d)/sqrt(2). SDC = 1.96 * sqrt(2) * SEM. Mean d is reported too.
- 95% CI: speaker bootstrap, 2,000 draws; overall, F and M.
- Frozen value: the upper end of the dev CI, rounded up to 0.1 st. `SDC_F0_REL` = 2^(SDC/12) - 1.

## Alert rule
- Baseline B: session 1, as in the app.
- R_n: the mean of the last n sessions, n in {2, 3}.
- Alert when |R_n - B| > c_n and all n of those sessions lie on the same side of B.
- Looks: every session from 1+n up to K = 6.
- False alert: any alert at any look in a speaker with no true change (covers repeated, correlated looks).
- No true change: real sessions in order. Volunteers get no intervention, so natural drift counts as noise.
- If fewer than 50 dev speakers reach 1+n sessions, sequences are padded to K by redrawing each speaker's own deviations (no drift: labelled optimistic).
- c_n: the smallest value with a dev false-alert rate of at most 5%. Pitch and resonance get separate values.
- Known-shift arm, dev and locked:
  - from a random session onward, add ±y st to pitch (y = 0.5, 1, 2, 3), or scale `s` by 1 ± x (x = 2, 3, 5%);
  - sensitivity is the share alerted within n sessions;
  - the shifts are added to the values only, so the F0-formant coupling is not modelled;

## Predictions
Priors; dev results are added by amendment before scoring.
- Pitch SDC: 1.5-3.5 st. Mean d within ±0.5 st.
- Locked SDC: inside the dev CI, widened by 50%.
- Locked false alerts: at most 5% per rule.
- Sensitivity at n = 3: at least 80% for 2 st; at most 50% for a 2% change in `s`.

## Decision rule
- Pitch passes if the two-session false reliable-change rate on locked pairs is at most 5%. The rate uses `reliableChange` with the frozen SDC.
  - Pass: the lead may set `SDC_F0_REL`.
  - Fail: it stays null.
- An alert rule passes if its locked false-alert rate is at most 5%.
  - It is scored only if at least 30 locked speakers have 1+n sessions. Otherwise it is reported as not scorable.
- Nothing is re-tuned after scoring.

## Reported
In the format of `bench/RESULTS_v3.md`:
- counts: speakers and sessions, and drops by rule;
- SDC in st and %, with CIs, and each prediction met or missed;
- false-alert and sensitivity rates with Clopper-Pearson intervals.

Secondary analyses: without hum-flagged speakers (R4), and pairs split by a device proxy (a change of sample rate or band limit).

Aggregates only: no clip ids, client ids or per-speaker values.

## Threats
- Devices are unknown, so device changes are mixed in. This is not a same-device SDC, and the proxy split is partial.
- Sessions are not days. Same-day sessions understate day-to-day variation; long gaps add drift.
- Sentences differ between sessions, while the app uses one passage. This inflates variance, so the estimate is conservative.
- Hum removal can fail.
- Only 8 F speakers are in the locked set, so sex results are descriptive.
- Fold-4 speaker cues were used in M3 fits. Their session differences were not.

## Data gaps
1. Per-session values need a per-session pipeline pass, which means Common Voice audio on Actions (MDC quota of 7 downloads a day).
   - The `cues-v21` utterance tables keep at most 350 clips per speaker.
   - The fallback is the median of per-utterance medians. That is a different estimator, and the choice must be made before dev work.
2. Dev session counts need the private session table.
3. fuse `s` needs m3b tokens for dev speakers; none exist.
4. The locked set may have too few speakers with 3 or more sessions.

## Lead decisions (2026-12-15)
1. **Estimator:** the app's own estimator, so a per-session pipeline pass on Common Voice dev and locked speakers is required (gap 1). The fallback (median of per-utterance medians) is rejected: it is not what the app measures.
2. **One run for both measures:** that pass runs after method 2 lands in `crates/dsp` and uses `method: 2`. It produces session pitch and fuse resonance together, which also closes gap 3. It counts against the MDC quota like any Common Voice fetch.
3. **Locked set:** the fold-4 remainder (75 speakers) is accepted. Its per-speaker cues were used in M3 fits, but its session-to-session differences never were.
4. **No pitch-rise flag** in resonance alerts (owner decision, 2026-12-15: those sessions count).
5. **Order:** dev counts (gap 2) come from the same run's private session table and are published as aggregates. Then dev results and final predictions go in as an amendment, committed before the locked set is scored once.

## Session counts (2026-12-16, `cv-session-lists` run 49710958192; aggregates only)
Eligible speakers (at least 2 sessions of at least 12 clips, rules above), F / M:
- fold 0: 33 / 110; fold 1: 32 / 105; fold 2: 32 / 97; fold 3: 25 / 84. Dev total: 518 (122 F, 396 M).
- fold 4: 23 F / 82 M eligible; minus the 15 F and 15 M of the M3b test list, the locked set is 8 F / 67 M = 75, as planned.
- Most speakers drop for having fewer than 2 such sessions (for example fold 0: 231 of 264 F, 736 of 846 M).
The per-speaker table and both lists stay in the private release `cv-sessions`.
