# Pre-registration M3 (DRAFT, not registered): core gender-perception model, challenger, evaluation suite

Researcher draft, 2026-12-15. Nothing here was computed on a test fold, EARS, the Speech Accent Archive (SAA), PTMV or a published table. "Prior" marks a number with no dev basis; priors are amended after dev, before any test.

## 1. Data
- Cue tables **v3** (`data/cues/*.speakers.v3.jsonl`, `--scale-method 2`, fuse) for LibriSpeech, VCTK and Common Voice 26.0. They are being extracted. Their sha256 values go in Amendment 1.
- Splits (`docs/plan.md` 146-150): `data/splits/m3_speakers.json` (sha256 `92f19217…a628`) and `m3_speakers_commonvoice.json` (sha256 `dfc0c3bf…b35b9`). Folds 0-4 are dev. Fold `test` is locked.

| corpus | dev F / M | locked test F / M | excluded |
|---|---|---|---|
| LibriSpeech | 900 / 971 | 141 / 162 | 59 |
| VCTK | 60 / 45 | 3 / 1 | 0 |
| Common Voice | 1301 / 4191 | 225 / 722 | R3 drops before roster |

- Exclusions: `data/validation/exclusions.json` (multi-voice, LibriTTS-P disputes; plan 383; label-and-hum-plan Amendment 1); duplicate groups per the split files (plan 378-382).
- /s/ cues missing for band-limited speakers (`cue_blanks`; `band_limited_commonvoice.json`).
- F0 cues: speech-gated, hum-cleaned `f0g_*`; under 2 s uncensored voicing gives no F0 cue.
- No quality exclusion (plan 387); hum and clipping are covariates. The 172 method-selection speakers and the M3b fold-4 list stay in dev.

## 2. Core model (plan 99-111)
- **Cues** (plan 102): F0 median (st re 100 Hz), F0 p90 (st), F0 SD (st), ln s, normalised F2 (`f2_norm_median`), ln /s/ peak (`s_peak_hz_median`) and vowel-space spread (`vowel_dispersion`; hull area is the dev alternative).
- **Resonance:** ln s, s = exp(fuse), method 2 (`docs/method-v2.md`). The variance from `scale_ci95` is added to the class covariance per speaker: plan 387's inverse-variance weighting as a measurement-error term.
- **Density:** p(cues | g), g in {F, M}, Gaussian or Gaussian mixture. Corpus random effects on the /s/ cues, the vowel-space cue and F0 SD, none on ln s (plan 388); new devices and missing cues are marginalised (datasets.md §4).
- **Labels:** the flip term ε is per corpus. LibriSpeech uses the prior Beta(0.5, 2148.5) (label-and-hum-plan Amendment 1). VCTK and Common Voice use about 1% (plan 386); the exact prior is fixed on dev. P(F) = P(M) = 0.5.
- **Outputs:** P(F | cues) with a 95% interval from parameter and measurement uncertainty (plan 107). Typicality: log density per class and under the all-speaker density (plan 108, 157). "Less certain" when both class densities fall below a dev percentile (prior: 2.5th of own-class).
- **Display:** the M3c wording mapping is fixed on dev and registered here before any locked test (plan 545). A posterior near 0.5 is not androgyny (plan 547).
- **Ablation:** voice quality (H1\*-H2\*, CPPS) enters only if the ablation lowers held-out log loss without hurting calibration (plan 106; voice-quality.md §6). Prediction: Δ log loss < 0.01 nats per speaker.

## 3. Challenger (plan 113-117, 162)
- Frozen speaker embeddings plus a small head (logistic or one-layer MLP), same speakers and labels. Default ECAPA-TDNN (VoxCeleb); dev alternative a pooled wav2vec-class embedding.

## 4. Fitting and tuning (dev only; plan 136)
- 5-fold grouped CV over dev folds, plus leave-one-corpus-out (datasets.md §3).
- Tuned on dev: density family and components, cue set (spread variant), corpus-effect structure, ε priors for VCTK and Common Voice, the typicality threshold, the M3c wording cut-points, and the challenger's embedding, head and regularisation.
- Criterion: class-balanced log loss; ties go to the simpler model. Final models are refitted on all dev, frozen and hashed before any locked score.

## 5. Metrics
- **Discrimination:** AUC and class-balanced log loss.
- **Calibration:** Brier, reliability diagram, ECE (10 bins), 90% and 95% interval coverage (share of reliability bins whose observed rate lies in the bin's mean interval; definition fixed on dev).
- **Typicality:** the "less certain" rate and the distribution of typicality.
- **Groups** (datasets.md §4): label (sex), corpus, age band, accent group, F0 band (<145, 145-165, >165 Hz) and SNR band. Each gets a 95% speaker-bootstrap CI. VCTK test has 4 speakers, so it is reported as a count only.

## 6. Tests (each scored once, in this order; plan 121-138; datasets.md step 7)
1. **Locked in-distribution fold** (1250 speakers), both models, with the LibriTTS-P graded check: Spearman of P(F) with the listener femininity sum, overall and within label (plan 155).
2. **EARS:** 103 F/M speakers, regular style, both models. Secondary: within-speaker Δ P(F) for high- and low-pitch styles. Non-binary plus prefer-not is 4 speakers (<5), not reported (plan 158).
3. **SAA:** English-L1 speakers primary, L1 family secondary, both models.
4. **Perception re-runs** (plan 124-129): Hillenbrand & Clark 2009, Gelfer & Bennett 2013, Skuk & Schweinberger 2014; base voices from the locked fold, resynthesised per paper; both models.
5. **Published trans per-speaker data** (plan 130-132): Gelfer & Schofield 2000, Dahl & Mahler 2020; core only. Mean SFF maps to F0 median, upper SFF to p90, /a/ and /i/ formants to ln s via the vowel norms; other cues are marginalised. Method mismatch is a caveat.
6. **Trans and non-binary, descriptive** (plan 156-158): PTMV; Common Voice transgender, non-binary, intersex if extracted. Aggregates for groups of 5 or more only.

## 7. Predictions
| test | prediction | basis |
|---|---|---|
| 1, LibriSpeech/CV | AUC ≥ 0.98; class-balanced log loss 0.05-0.15 (LS), 0.08-0.25 (CV) | prior, to be amended after dev |
| 1, LibriTTS-P | Spearman > 0 within each label | prior |
| 2, EARS | log loss above test 1's, ECE ≤ 0.05 | prior |
| 2, EARS styles | median Δ P(F) high-pitch minus regular > 0; low-pitch < 0 | datasets.md §2 |
| 4, H&C 2009 | joint F0+formant shift flips class in most voices; single shifts flip fewer than the joint shift (direction only) | paper: about 82%; single shifts "mostly failed" (plan 126) |
| 4, G&B 2013 | P(F) = 0.5 crossing at mid resonance lies in 145-165 Hz | plan 110, 127 |
| 4, S&S 2014 | F0 effect > formant effect per morph step | plan 128; core has no spectrum-level cue |
| 5 | Spearman of P(F) with femininity ratings > 0; CI may include 0 (n = 15, 12) | plan 59; Dahl & Mahler: F0 correlated, formants not |
| ablation | Δ log loss < 0.01 nats | voice-quality.md §6 |
| challenger | no clear win on EARS | plan 116 (extrapolation risk) |

## 8. Decision rules
- **Challenger ships** only if, on test 1 and EARS, the paired speaker-bootstrap 95% CI of Δ class-balanced log loss (challenger minus core) lies below 0, ΔECE upper bound ≤ 0.01, and no group's Δ log loss CI lies above 0. The core's cues still drive feedback (plan 117).
- **Voice-quality ablation:** adopted only by the rule of plan 106, on EARS.
- **Core:** reported as it comes out, never re-tuned on a test. A fix is a new version scored on fresh data (later Common Voice speakers; datasets.md §3).
- If EARS ECE exceeds 0.10 (prior), M3c keeps "still being tested" (lead to confirm).

## 9. Reported
All metrics, both models, all groups with CIs, failures and missing-cue counts, and predictions next to outcomes.
Sensitivity fits: ε at the cue-supported 1%; age post-stratification; hum-flagged speakers dropped; no /s/ cues. Label accuracy applies to the cleaned population (label-and-hum-plan Amendment 1).

## 10. Threats
- Annotator labels (LibriSpeech) mix with self-report; excluding disputed speakers removes atypical voices.
- Corpus and channel are confounded; Common Voice is male-heavy and young.
- The typicality density has no trans or non-binary speakers unless the Common Voice categories are extracted.
- Test-fold LibriSpeech band limits were never measured, so the /s/ blank rule is asymmetric. Run the label-free band check on test audio first.
- Published studies differ in method, task and listeners, with small n. Tests 1 and 4 share speakers. Group results are descriptive.

## 11. Still missing to run M3
1. v3 cue tables and hashes; check how `f2_norm` is computed under method 2.
2. M3 fit and scoring code with test-fold guards (none exists).
3. Challenger embedding extraction, all corpora and test sets.
4. EARS, SAA, PTMV fetch and extraction (no tooling; SAA terms and EARS size unverified), plus the cross-set duplicate check.
5. Common Voice transgender, non-binary and intersex speakers (not in the roster).
6. Full texts and tables:
   - Gelfer & Schofield 2000 (J Voice 14(1):22-33; 15 trans women plus 9 controls; SFF mean, SD and limits, /a/ and /i/ formants, intonation).
   - Dahl & Mahler 2020 (J Voice 34(6):961.e19-e26; 12 transfeminine speakers plus 10 controls; 20 listeners).
   - Needed from each: per-speaker acoustic tables and per-speaker ratings. Whether those tables exist is unverified.
   - Both are Elsevier; publisher pages refused automated access (403), probably paywalled. The URI record of Dahl & Mahler links only to the publisher. Dahl's 2018 URI thesis (same 22 speakers) is listed as open access; its PDF also returned 403.
   - Test 4 needs the protocols and result tables of Hillenbrand & Clark 2009, Gelfer & Bennett 2013 and Skuk & Schweinberger 2014 (access unverified).
7. Resynthesis tooling for test 4.
8. The ablation's device-shift term needs multi-device re-recordings (none exist); lead decides whether to defer.
9. Dev decisions: ε priors (VCTK, Common Voice), typicality threshold, coverage definition, M3c cut-points, EARS ECE bar.

## Lead decisions on the draft (2026-12-15)
1. Status: draft, not a registration. It becomes one after the dev fit, by an amendment that fixes every "prior" value before any locked fold or external test is scored.
2. The researcher's own numbers (less-certain threshold at the 2.5th percentile of typicality, ECE margin 0.01, EARS ECE bar 0.10, the performance intervals) are accepted as starting values. Each is fixed on dev in that amendment.
3. Order of work:
   - core model fit and scoring code with test-fold guards, first, on dev only;
   - the challenger (embeddings) after the core;
   - external test sets (EARS, Speech Accent Archive, PTMV) and the perception re-runs after that, each with its own fetch tooling.
4. Voice-quality ablation: its device-shift term is deferred, because no multi-device recordings exist. The ablation runs without it and says so.
5. Published trans-voice studies: the owner is asked for the full texts. If no per-speaker tables exist, that test becomes a check of correlation direction only, as the draft says.
6. VCTK locked fold (4 speakers): reported as a count only, as proposed.
7. LibriSpeech test-fold band limits: run the label-free band check on test audio before scoring, as proposed. It reads no labels and no model output.

## Dev notes on v21 (development only; bench/m3/results/dev_v21.txt, commit 340a9c2)
Core model, 5-fold CV on 7,468 dev speakers: AUC 0.986, class-balanced log loss 0.129, ECE 0.023. Common Voice is weakest (AUC 0.973, log loss 0.176), as are the 145-165 Hz band (AUC 0.93) and teens (ECE 0.12), as plan line 110 expects. These are v21 numbers (m0avg resonance); the registration uses v3.

Lead decisions from the dev run:
1. **Prior.** The model keeps P(F) = P(M) = 0.5. It estimates how a voice may be heard, not the sex mix of a corpus. Calibration (ECE, reliability, Brier) is computed after reweighting each corpus to a 50/50 class balance, and unweighted values are reported beside them. In Common Voice the predicted 0.64 bin observed 0.28 F unweighted, about 0.55 after reweighting (24% F base rate). The remaining gap is a dev finding to study, not to tune away on test.
2. **Intervals.** The bootstrap interval leaves out label noise and misspecification, and bin-level coverage was 0.5. Before registration, either widen it on dev (for example a dev-fitted inflation factor, as the resonance CI uses) or drop the interval-coverage criterion. Decided in the amendment.
3. **Freeze.** `freeze` runs only on the v3 tables, after the dev amendment. It was never run on v21.
4. **Interval coverage dropped (lead, after d90304f).** No per-speaker truth exists for P(F). On dev, the bootstrap half-width (median about 0.01 logit) is far below the calibration error (median about 0.23), and no inflation factor up to 1000 reaches nominal coverage. Interval coverage is removed as a criterion. M3c shows words, not percentages (plan line 544), so no numeric interval is displayed. Calibration is judged by the 50/50-reweighted ECE and reliability (dev: all 0.019, Common Voice 0.026).
5. **Corpus prior.** The base-rate prior was checked descriptively: it lowers plain log loss but not class-balanced loss. It is not adopted.
6. **Published trans-voice studies dropped as a test (owner, 2026-12-16: "Work without those papers").** Gelfer & Schofield 2000 and Dahl & Mahler 2020 are not scored. Their abstracts stay as background only: F0 relates to perceived femininity, and Dahl & Mahler found no formant correlation in 12 speakers. The trans and non-binary evaluation rests on the descriptive PTMV, EARS and Common Voice groups (at least 5 speakers each).
7. **External sets and perception re-runs (lead, 2026-12-16; evidence in `docs/research/m3-external-sets.md`).**
   - Licences: EARS (CC BY-NC 4.0), SAA (CC BY-NC-SA 4.0) and PTMV (CC BY-NC-ND 3.0 US) are accepted under the owner's non-commercial decision of 2026-12-12 (`docs/plan.md`, Licences). No adapted or resynthesised audio from SAA or PTMV is shared.
   - EARS: scored (test 2). Only the Rainbow files are fetched, with byte-range reads. 103 F/M speakers; the other 4 are not reported. Men's age bands are merged where a band has fewer than 5 speakers.
   - SAA: scored. FLAC copy from OSF. The speaker list is frozen before any fit and committed as hashed ids with the rule: speakers 18 or older, metadata row and audio both present, gender female or male. The sample rate is logged per file.
   - PTMV: descriptive only, aggregates only, no per-speaker numbers. Groups: all 20 speakers, then non-binary (7) versus the other 13, by a literal text rule on the self-described identity that is committed before extraction. Its terms ask users to draw no conclusions about the people, so results are worded about the model, not the speakers.
   - Perception re-runs: none can be scored against published numbers.
     - Hillenbrand & Clark 2009: direction only (see the table above).
     - Gelfer & Bennett 2013 (doi:10.1016/j.jvoice.2012.11.008): pitch set to 116, 145, 155, 165 and 207 Hz with formants unchanged. Prediction: P(F) rises with F0.
     - Skuk & Schweinberger 2014: the three morph levels from the open CC BY 4.0 supplement. Prediction: P(F) rises with the morph level.
     - All are reported as qualitative checks, not pass/fail tests. Hillenbrand 1995 /hVd/ recordings are not used as base voices: they are a locked aligner test set.

## Amendment 2: dev decisions that fix every prior (lead, 2026-12-16)
Made on dev folds 0-4 only, before any locked, EARS, SAA or PTMV score. Evidence: `bench/m3/results/dev_v3.txt`, `dev_v3_selected.txt`, `dev_v3_round2.txt`, `dev_v3_challenger.txt`, `bench/m3/DECISIONS.md` (Round 2). This section becomes the registration when FROZEN.json is committed; its sha256 is recorded there.

1. **Data.** Cue tables v3 (method 2), sha256 as on the `inputs` line of `dev_v3.txt`: Common Voice `5f1aca0e…b701c` (private), LibriSpeech `0a4e989a…99a3`, VCTK `ee6fcd7a…6fdb93`. Locked LibriSpeech /s/ blanks: `data/validation/exclusions_test_librispeech.json` (label-free band check, 4 speakers; the same rule reproduced the dev list 16/16).
2. **Core model.** One full-covariance Gaussian per class (a 2-component mixture was worse on dev; 3 components was outside the decision set and its CI included 0). Spread cue `vowel_dispersion` (hull area tied). Corpus offsets on f0_sd, ln_speak and vdisp: a tie in CV, kept because leave-one-corpus-out favours them (0.127 vs 0.135) and tests 2-3 are new corpora. ε: LibriSpeech 0.0002327 (Beta prior mean), VCTK 0.002, Common Voice 0.02. Dev: class-balanced log loss 0.120, ECE 0.025, 50/50-reweighted ECE 0.011.
3. **Voice-quality package** (H1\*-H2\*, CPPS; no offsets on these cues): frozen beside the core and decided on EARS by plan 106. Dev Δ log loss +0.004 (not an improvement).
4. **Typicality.** Less certain = both class typicalities below the 2.5th percentile of own-class. Dev rate 0.020.
5. **Calibration** is judged on 50/50-reweighted ECE and reliability; unweighted values are reported beside. Interval coverage is not a criterion (decision 4 above).
6. **Challenger.** ECAPA-TDNN embedding, standardised, L2 logistic head, C = 0.01 (dev choice in every fold). No wav2vec-class alternative was tried; the default stands. Dev: log loss 0.091 vs core 0.124 in CV, but worse in leave-one-corpus-out and on LibriSpeech and VCTK. The section 8 rule is coded in `bench/m3/compare.py`; on dev predictions it would not ship (LibriSpeech, VCTK and two groups have Δ CIs above 0).
7. **M3c cut-points** (wording comes later, by a mockup the owner approves): P(F) bands [0, 0.10), [0.10, 0.35), [0.35, 0.65), [0.65, 0.90), [0.90, 1]. Dev reliability is poor in the middle bins, so the middle band is wide. Test 1 reports observed F rates per band.
8. **Predictions, amended from dev** (replaces the "prior" rows of section 7):
   - Test 1 LibriSpeech: AUC ≥ 0.99, class-balanced log loss 0.015-0.06. Common Voice: AUC ≥ 0.96, log loss 0.12-0.22. Reweighted ECE ≤ 0.03 overall.
   - Test 2 EARS: log loss above test 1's; ECE ≤ 0.05 predicted, the M3c "still being tested" bar stays at 0.10.
   - Challenger: no clear win on EARS (unchanged).
   - Voice quality: Δ log loss < 0.01 nats on EARS, not adopted (dev says no gain).
9. **Test 4 base voices.** 10 F and 10 M locked LibriSpeech speakers chosen by a fixed seeded hash of speaker id (seed 20261216), excluding the 4 band-limited speakers, fixed before any resynthesis. Hillenbrand & Clark shifts are the dev female-male mean differences (direction only); Gelfer & Bennett targets the median F0; Skuk & Schweinberger levels are rebuilt from one base voice (the supplement has no audio). All test 4 results are qualitative.
10. **Sensitivity fits** (reported, never selected on): ε 1% everywhere, hum-flagged dropped (Common Voice has no flags in the checkout; stated), no /s/ cues, Common Voice age post-stratification.
11. **Order.** Tests 1, 2, 3 and 6 are run once each by `score-locked`, in that order, which refuses to overwrite a report. Test 4 follows with its own tool.
12. **Clarifications before freeze (lead, 2026-12-16).**
    - EARS primary view: each speaker's 8 regular-style Rainbow files pooled into one speaker line (same pooling as training), core, voice-quality package and challenger (regular-only embeddings). The high- and low-pitch secondary contrasts use per-style pooled lines minus regular. The all-styles pooled line is a labelled sensitivity only.
    - SAA cues are re-extracted with scale method 2 (2,971 speakers, matching the frozen list).
    - Challenger "C = 0.01" is the L2 penalty on the mean class-weighted loss (`PENALTY_FROZEN` in `bench/m3/challenger.py`).
    - Voice-quality rule (plan 106) made concrete: adopted only if, on EARS, the paired speaker-bootstrap 95% CI of Δ class-balanced log loss lies below 0 and the ΔECE upper bound is ≤ 0.01.
