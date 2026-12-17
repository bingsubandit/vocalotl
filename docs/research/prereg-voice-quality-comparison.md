# Pre-registration: comparison of weight and CPPS with other voices

Registered by the lead 2026-12-17, before anything was run. Thresholds, split and decision rule below are adopted as written; the usable frame limits are frozen at the end of the explore phase by an amendment before confirm is scored. No weight or CPPS value of any Common Voice speaker existed when this was registered. Plan: `docs/plan.md` "M1b Measurement integration", "Comparison with other voices (owner approved, 2026-12-15)". Measures and storage: `docs/research/m1b-measurement-integration.md`.

Question: do differences between speakers clearly exceed recording-condition effects, for each of H1\*-H2\*, H2\*-H4\*, H1\*-A3\* and CPPS? Pass: the measure may go on the map and in comparisons with its uncertainty. Fail: it stays as change against the user's own same-device baseline.

## Data
- Common Voice 26.0, sessions by Amendment 6 of `bench/PREREGISTRATION_v3.md` (a clip-number gap over 50,000 starts a new session). Devices are unknown and vary between sessions; that variation is the recording-condition effect under test.
- Eligible: labelled F or M, not in `data/validation/exclusions_commonvoice.json`, not on the R3 list, at least 2 sessions of at least 12 clips.
- Speakers: dev only, folds 0-3 of `data/splits/m3_speakers_commonvoice.json`. From the session counts of the pitch work (2026-12-16): 518 eligible (122 F, 396 M). The per-speaker lists are in the private release `cv-sessions`, as for the pitch SDC work. No speaker of fold 4, of the M3b test list, or of any other locked set is used.
- Per speaker: the up to 3 largest sessions (ties to the earlier), each its first 12 usable clips by clip number (about 60 s, as the pitch draft).
- Measurement: the app's own code on each session through the cues pipeline (`crates/pipeline`, `--scale-method 2`, utterances of a session pooled with 0.5 s gaps). The speaker line's `dsp.weight` block already carries all four measures (`cpps` is on by default, "Robust" fit). The same per-session run as the pitch work can serve, if the private session table keeps the `weight` object (see data gaps).

## Measures (fixed now)
- H1\*-H2\* (`weight.h1h2_star_db`), H2\*-H4\* (`h2h4_star_db`), H1\*-A3\* (`h1a3_star_db`): session median over voiced vowel frames, Iseli-Alwan corrected (`iseli-alwan-2007-z`).
- CPPS: `cpps_praat_vowels_db` (mean over frames centred in the vowel tokens; Praat 6.4 defaults, Robust fit). This is the only CPPS reading (the app and the pipeline compute exactly this; the whole-recording value was dropped, lead decision 2026-12-17) and the vowel-based cue of the M3 model.
- Usable session value: only if the app's rule leaves it unsuppressed: at least 150 corrected frames for the weight measure (its own frame count for each of the three), at least 1000 CPPS vowel frames, a tracked pitch (`VOICE_LIMITS` in `app/src/lib/voice.ts`; the values 150 and 1000 are provisional and are frozen by an amendment at the end of the explore phase, before confirm; until then they may be changed on explore only). Speakers with fewer than 2 usable sessions for a measure drop out of that measure's analysis; drops are counted per measure and sex. The share of sessions suppressed is itself reported.

## Split
The pass criterion is fixed below and nothing is fitted, so the dev speakers are not used to fit or select anything. They still get a split, because the pipeline checks and the predictions need a look at data first:
- Order each sex's eligible dev speakers by sha256("20261217:voicequality:<speaker>"). The first 20% are **explore**, the other 80% **confirm** (expected about 24 F and 79 M explore, 98 F and 317 M confirm, before usable drops).
- Explore may be run repeatedly: distributions, suppressed shares, pipeline faults, and the amendment of the predictions below. Its values never enter the confirm result.
- Confirm is scored once per measure, with the code frozen by commit before the run. If the code fails, the fix is made on explore and the run repeated, and the failure is reported. Nothing is re-tuned after scoring.
- Why not the fold-4 locked set: the plan says to test on dev speakers not in any locked set, so the locked lists stay untouched (they serve the pitch and M3 tests, each scored once).

## Statistics (per measure, F and M separately)
Within-sex, because the sexes differ in H1\*-H2\* and CPPS and pooling them would raise the ICC without showing anything about individual differences.
- Sessions j of speaker i give values y_ij (up to 3 per speaker).
- **ICC** (primary): one-way random-effects ICC(1,1) for unbalanced groups, ICC = (MSB - MSW) / (MSB + (k0 - 1) MSW), k0 = (N - sum n_i^2 / N) / (a - 1). Speaker bootstrap, 2,000 draws, percentile 95% interval. A negative estimate is reported as is.
- **Between-speaker SD** = sqrt(max(0, (MSB - MSW) / k0)); **within-speaker SD across sessions** = sqrt(MSW). Their ratio is reported (ICC 0.7 equals a ratio of 1.53).
- **SDC**: one pair per speaker, the two largest sessions, d = later minus earlier. SEM = SD(d) / sqrt(2), SDC = 1.96 sqrt(2) SEM, in dB, with the speaker-bootstrap 95% interval; mean d reported too. Also SDC divided by the between-speaker 10th-to-90th percentile range (under normality ICC 0.7 means a ratio of 0.70).
- **Device change** (secondary, descriptive unless enough pairs): pairs split by the device proxy of the pitch draft (change of native sample rate or band limit class, `data/validation/band_limited_commonvoice.json`). ICC and SDC are reported for pairs with a change and without.
- **Pitch and level** (secondary): ICC of the F0-adjusted value (residual of y on the session median F0 in semitones within sex), and the share of the within-speaker variance explained by the change in F0 between sessions. A measure whose between-speaker spread is just F0 is not a weight or breathiness reading.
- **Corpus shift** (secondary, not part of the pass): LibriSpeech and VCTK dev speakers, one value per speaker (all utterances pooled), from the v3 cue tables `data/cues/librispeech.speakers.v3.jsonl` and `vctk.speakers.v3.jsonl` (`dsp.weight.h1h2_star_db`, `h2h4_star_db`, `h1a3_star_db`, `cpps_praat_vowels_db`; all four are present; dev-fold speakers only, as listed in `data/splits/m3_speakers.json`, none in the locked test fold). Same code and Robust fit as the Common Voice sessions, but with a v3 dsp build; the weight and CPPS code is unchanged since. Strata: sex x tercile of the speaker's median F0 (terciles of the pooled corpora within sex). Per stratum and reference corpus, shift = median(Common Voice) - median(reference); the pooled shift is the stratum-size-weighted mean, speaker-bootstrap 95% interval, divided by the Common Voice between-speaker SD of the same sex.

## Pass criterion (per measure, fixed now)
"Differences between speakers clearly exceed recording-condition effects" means, for **both** sexes, on confirm:
1. within-sex ICC point estimate at least 0.70, and
2. the lower end of its bootstrap 95% interval at least 0.60, and
3. SDC at most 0.70 times the between-speaker 10th-to-90th range (the same condition as 1 under normality; it is the check that the data are not skewed or unbalanced in a way that makes 1 misleading).
If fewer than 60 speakers per sex have 2 usable sessions for the measure, it is **not scorable** for that sex and does not pass.
Device-change check: if at least 60 speakers per sex have a device-change pair, the ICC of those pairs must also have a point estimate of at least 0.50; below that the measure fails (it is device-sensitive and may be shown only against the user's own same-device baseline). With fewer pairs it is reported as not tested and the result carries that label.
A reference corpus may enter comparisons for a passing measure only if the pooled shift to Common Voice is at most 0.5 and its interval within 1.0 of the Common Voice between-speaker SD (in the same sex); otherwise the passing measure is compared against Common Voice-derived statistics only.

## Predictions (priors; explore results are added by amendment before confirm is scored)
- Most likely none passes. Absolute H1\*-H2\* and CPPS depend on device and processing (Penney et al. 2021: offsets of 0.8 to 1.7 dB for H1-H2, CPPS lower on every device; Jannetts et al. 2019, `docs/research/voice-quality.md`), the formant tracker adds 4-10 dB of error above 150 Hz on synthetic vowels (`crates/dsp/README.md`), Common Voice clips are lossy MP3 from consumer microphones, and sentences differ between sessions.
- Within-sex ICC: H1\*-H2\* 0.2-0.6, H2\*-H4\* 0.2-0.6, H1\*-A3\* 0.3-0.7, CPPS (vowels) 0.3-0.7.  No prior on which sex is higher.
- SDC: harmonic measures 4-10 dB, CPPS 2-5 dB.
- Share of sessions suppressed: below 10% for CPPS, below 25% for each weight measure (A3 needs a peak near F3).
- Device-change pairs have a lower ICC than same-device pairs by at least 0.1.
- Pooled corpus shift (Common Voice minus LibriSpeech or VCTK): CPPS lower in Common Voice by 1-3 dB, harmonic measures shifted by 1-3 dB.
A prediction that is missed is reported as missed.

## Decision rule
- A measure that meets the criterion on confirm in both sexes: the lead may put it on the map and in comparisons with its interval (ICC and SDC) and the reference corpora that meet the shift rule. Display needs an approved mockup first (`AGENTS.md`).
- Otherwise (including not scorable, one sex only, device-change failure): it stays as change against the user's own same-device baseline, with no comparison against other voices and no map axis.
- Each measure is judged on its own; no measure is chosen as the best of four after scoring.
- Nothing is re-tuned after scoring; a changed estimator (a new correction, another CPPS fit) is a new measure and a new pre-registration.

## Reported
Aggregates only, in the format of `bench/RESULTS_v3.md`: counts (speakers, sessions, drops and suppressed shares by measure and sex), ICC with interval, between and within SD, SDC in dB with interval, device-change split, F0-adjusted ICC, corpus shift with interval, each prediction met or missed. No clip ids, client ids or per-speaker values; the per-speaker table stays in the private release.

## Threats
- Sessions are not days and devices are unknown, so the within-speaker spread mixes same-device and cross-device change; the proxy split is partial. This is the recording-condition effect, which is intended, but it is not a same-device repeat.
- Sentences differ between sessions (the app uses one passage), so vowel mix differs: this lowers the ICC and is conservative.
- 12 pooled clips with 0.5 s of artificial gaps, not one passage read continuously: CPPS (100 ms window, 20 ms averaging) is computed on joined speech.
- MP3 coding and Common Voice's own processing change harmonic amplitudes and the cepstrum; this affects the ICC and, more, the corpus shift.
- Voice changes within a speaker over sessions (health, effort, time of day) are counted as noise, though a real effect. Dev speakers are volunteers who are not training their voices.
- Only 122 dev F speakers are eligible: the F interval will be wide, and a measure can fail for lack of speakers.
- The weight correction has a known tracker error above 150 Hz; a high ICC would show consistency, not accuracy.
- The usable-session rule drops speakers with poor recordings, which may raise the ICC; the suppressed share is reported for that reason.
- Weight and CPPS were never used to fit M3 or any other model, so dev speakers have not been selected on them.

## Data gaps
1. The per-session pass must keep the `weight` object (with `cpps_praat_*`) in the private release: the lead re-runs the dev session pass (session_set=dev only, never locked) with a dsp build from this change or later.
2. `cpps_praat_vowels_frames`, `n_frames_h2h4_star` and `n_frames_h1a3_star` exist only in the dsp built from this change onward; earlier session lines lack the usable counts.
3. The v3 reference tables carry only `n_frames` and `n_frames_corrected` (the H1\*-H2\* count) per speaker, no per-measure counts: the corpus-shift analysis cannot apply the usable rule to them beyond that, and uses all speakers with a finite value.
4. The device proxy needs the band-limit table for the dev speakers' sessions (`band_limited_commonvoice.json` covers speakers, not sessions); if sessions are not covered, the split is by native sample rate only.
5. The analysis script (ICC, bootstrap, SDC, strata) is not written; it should be committed and tested on synthetic data before the explore run.

## Lead decisions (2026-12-17)
1. Adopted as written: ICC 0.70, interval floor 0.60, SDC at most 0.70 times the between-speaker 10th-to-90th range, both sexes; the device check stays as specified.
2. Dev speakers of folds 0-3 carry the single scored run: 20% explore, 80% confirm by speaker hash; confirm is scored once.
3. The usable frame limits are frozen at the end of the explore phase in a committed amendment before confirm.
4. Order: dev session pass with the new dsp build, explore run, amendment, confirm run once; aggregates only go to `docs/research/voice-quality-comparison-results.md`, with the predictions next to the outcomes and the decision.

## Amendment 1 (2026-12-17, end of the explore phase, before confirm is scored)

Data: the dev session pass was re-run with a dsp build of commit fd837ef (session_set=dev only, subset names in the output names): 19 runs, all succeeded, 2,068 session lines for 518 speakers (122 F, 396 M), 2,067 with status ok, all with the new weight block and frame counts. Code: `bench/voice_quality_compare.py` (commit 2ab7772; tests on synthetic sessions `bench/test_voice_quality_compare.py`), run once on explore. Explore speakers by the hash rule: 24 F, 79 M. Confirm: 98 F, 317 M. Nothing of the locked sets was read.

Explore result (aggregates; full tables in `docs/research/voice-quality-comparison-results.md`): F has only 24 explore speakers (not scorable by the rule, which applies to confirm); M within-sex ICC: H1\*-H2\* 0.55, H2\*-H4\* 0.43, H1\*-A3\* 0.59, CPPS 0.67; F: 0.70, 0.41, 0.69, 0.42. The criterion was not met by any measure on explore in M.

Changes:
1. **Usable limits frozen** at 150 corrected frames per weight measure and 1000 CPPS vowel frames (`bench/voice_quality_limits.json`), unchanged from the provisional values. Suppressed shares on explore: weight 12% of complete M sessions (1 of 65 F), CPPS 0%.
2. **Corpus shift** uses the v3 cue tables as stated; the reference corpora hold only per-speaker values with `n_frames` (no per-measure counts), so every reference speaker with a finite value is used.
3. **Final predictions for confirm** (set from explore; they replace the priors above for scoring):
   - no measure meets the full criterion in both sexes (most likely outcome for all four);
   - within-sex ICC on confirm within 0.15 of the explore value in M; in F wide (explore n 24); CPPS in M is the closest to 0.70 (0.55 to 0.75), H1\*-H2\* and H1\*-A3\* 0.45 to 0.70, H2\*-H4\* 0.30 to 0.55;
   - SDC (dB): H1\*-H2\* 5-10, H2\*-H4\* 3.5-5.5, H1\*-A3\* 11-15, CPPS 2.3-3.3;
   - SDC / P10-P90 range above 0.70 for H2\*-H4\* in both sexes and for H1\*-A3\* in M;
   - device-change pairs are too few to be tested on explore (1 F, 7-8 M); on confirm the 60-pair rule is likely not met, so the result is "not tested";
   - corpus shift: CPPS lower in Common Voice than in both reference corpora (not within 0.5 SD); LibriSpeech shift for H1\*-H2\* within the rule in both sexes.
Nothing else in the registration changes.
