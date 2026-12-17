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

## Amendment 1 (proposed by the implementer, adopted by the lead 2026-12-17 with the decisions below)

Not a registration until the lead commits it. Source: `docs/research/pitch-sdc-dev-results.md` (dev only: 517 of 518 dev speakers, 507 with a pair; the locked pass was not run). Every number below is a dev figure; the locked set is untouched.

### 1. Data correction (Session counts section)
- The first dev pass lost three subsets to output-name collisions and was re-run (see the results file). 517 of 518 listed dev speakers have sessions; one (malays subset) has none. The 518 count and the locked list are unchanged.
- Usable sessions: 1,632 complete sessions of at least 12 clips; 507 speakers have at least 2, 191 at least 3, 96 at least 4.

### 2. Definitions the draft left open (frozen now)
- Usable session: at least 12 clips in the table, 12 usable clips, pitch rule (2 s uncensored gated F0) and resonance criterion `fuse` without fallback.
- Pair: the two largest usable sessions (ties to the earlier); d = later minus earlier; SDC = 1.96 sd(d) (the `sess_sdc` formula), speaker bootstrap of 2,000 draws.
- Secondary analyses: the R4 flag is replaced by a stated proxy (hum found in at least half the blocks of any session) unless the lead has the `cv-hum` flags for the locked speakers; the device proxy is a different native sample rate between the two sessions.

### 3. Pitch SDC (frozen on dev)
- Dev: 3.32 st [2.87, 3.78] (21.2% of F0), 507 speakers; F 3.26, M 3.33; folds 2.86-3.79; mean d -0.01 st [-0.16, +0.14].
- By the draft's rule the frozen value is the upper CI end rounded up to 0.1 st: **SDC = 3.8 st, `SDC_F0_REL` = 2^(3.8/12) - 1 = 0.2454 (24.5%)**. If the lead prefers the point estimate, the value is 3.32 st (0.2115); the draft's rule gives 3.8.
- Prediction update: the prior 1.5-3.5 st is met by the point (3.32) and the upper end is outside it; the prior for the locked pitch SDC becomes **2.4-4.2 st** (the dev CI with each end moved out by half its width), mean d within ±0.5 st.
- Pitch decision rule, unchanged in form: passes if the locked two-session false reliable-change rate with 3.8 st is at most 5% (dev, in-sample: 14 of 507 = 2.8%, Clopper-Pearson [1.5, 4.6]). Expected on the locked set: 1-6%.
- Note for the implementation: `reliableChange` also needs the reading's range for pitch (`f0Ci` exists in the app); the rule uses max(reading noise, 3.8 st), and with no range it never fires.
- Consequence to state in the product: a 2 st change alerts 11% of dev pairs and 3 st 26% under the two-session rule. The rule is protective but will rarely confirm a change of 2-3 st.

### 4. Alert rules (frozen on dev; same rule as the draft)
Baseline = session 1; R_n = mean of the last n sessions; alert when |R_n - B| > c_n and the n sessions are on the same side of B; looks at sessions 1+n..6. c_n is the dev value rounded up (to 0.1 st, and to 0.1 percentage point for the scale), so the dev false-alert rate stays at most 5%.

| rule | dev c_n (exact) | frozen c_n | dev false alerts (real sequences, in-sample) | leave-one-fold-out, held-out folds |
|---|---|---|---|---|
| pitch, n = 2 | 3.09 st | **3.1 st** | 4.7% (191 speakers) | 1.9-8.7% |
| pitch, n = 3 | 2.63 st | **2.7 st** | 4.2% (96 speakers) | 2.2-6.9% |
| resonance, n = 2 | 6.93% | **7.0%** | 4.7% (191 speakers) | 2.6-11.2% |
| resonance, n = 3 | 6.01% | **6.1%** | 4.2% (96 speakers) | 3.7-6.7% |

(On the scale the threshold is on the log scale: log(1.070) and log(1.061).) The draft says c_n are separate for pitch and resonance; they are.

### 5. Scorability of the alert rules on the locked set
- The draft scores a rule only if at least 30 locked speakers have 1+n sessions. Dev shares are 38% (n = 2) and 19% (n = 3) of speakers with a pair, so the locked set is expected to have about 28 and 14: **both rules are expected to be "not scorable"**.
- Options for the lead (choose before scoring): (a) keep the rule of 30 and report "not scorable" (the honest default, and what the draft says); (b) additionally report the false-alert rate on locked sequences padded to 6 sessions by redrawing each speaker's own values, labelled optimistic, so that n = 3 gets a number; (c) do not register the multi-session rules for the locked set at all and keep them dev-only, flagged unvalidated. The implementer recommends (a) plus (b) as a clearly labelled secondary.

### 6. Predictions for the locked set (replace the priors; dev results in brackets)
- Pitch SDC 2.4-4.2 st; mean d within ±0.5 st; two-session false reliable-change rate at most 5%.
- Alert false-alert rates (if scorable): at most 5% per rule is the target; dev held-out folds range up to 11%, so each rule has a real chance to miss with only about 75 locked speakers.
- Sensitivity within n = 3 sessions (padded, dev): pitch 2 st **21%** [19, 23], 3 st **71%** [69, 72]; resonance 2% **6%**, 3% **10%**, 5% **31%**. Prior "at least 80% for 2 st at n = 3" is refuted on dev and is replaced by: pitch 3 st at n = 3 at least 60%; pitch 2 st at most 35%. The prior "at most 50% for a 2% change in `s`" stands (dev 6%).
- Resonance cross-session SDC on the locked set (new, because the same sessions measure it): dev 6.88% [6.26, 7.52]; prediction 5.6-8.2% (dev CI moved out by half its width). The deployed `SDC_SCALE_REL` = 5.08% (m3b locked, 29 speakers, up to 24 clips per session) is below the dev interval; on dev pairs it alerts 11.6% falsely. Whether to raise `SDC_SCALE_REL`, or to keep 5.08% and say it is for longer recordings, is a separate lead decision; nothing in this amendment changes it.

### 7. What the dev analysis does not show
- Sessions are not days, devices are mixed (the sample-rate proxy shows more variance, pitch 4.6 st against 3.1 st), and the alert arm has no true drift or F0-formant coupling.
- c_n and the frozen SDC were derived on these dev speakers and are in-sample there; the locked pass is the first honest test.

## Lead decisions on Amendment 1 (2026-12-17): this file is now the registration
Made on dev only (`docs/research/pitch-sdc-dev-results.md`); the locked session pass has not been run.
1. **Adopted** as written: sections 1-4 and 6 of Amendment 1 (definitions, pitch SDC 3.8 st, alert thresholds c_n, predictions).
2. **Scorability (section 5):** option (a) plus (b). The 30-speaker rule stands; a rule below it is reported "not scorable". The padded-sequence false-alert rate is reported beside it, labelled secondary, and decides nothing.
3. **Resonance threshold.** Resonance cross-session SDC is scored on the same locked sessions. By the same rule as pitch (upper dev CI end, rounded up to 0.1 point) the frozen value is **7.6%** (`SDC_SCALE_REL` = 0.076), replacing 5.08%, which came from 29 speakers with longer sessions and falsely alerts 11.6% of dev pairs.
4. **What ships**, decided now so the locked result cannot steer it:
   - Pitch reliable change uses max(reading range, 3.8 st); resonance uses max(reading range, 7.6%). Each ships only if its locked two-session false reliable-change rate is at most 5%; otherwise the app makes no reliable-change claim for that measure until a new version passes on fresh data.
   - A multi-session alert rule ships only if it is scorable and its locked false-alert rate is at most 5%. Otherwise it does not ship in Release 1.
5. **Order.** The locked session pass (`session_set=locked`, `confirm_locked=LOCKED`) runs once, then the analysis code at the commit after this one is applied once to the locked sessions, and the report is committed as it comes out.
