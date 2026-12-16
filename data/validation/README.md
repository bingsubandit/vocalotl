# M2 data validation (LibriSpeech, VCTK)

Plan: `docs/plan.md`, section "M2 data validation". Run on 2026-12-12 on the two extracted corpora (tables `data/cues/`, per-utterance release `cues-v1`).
Common Voice is not fetched yet: see "Pending for Common Voice".

**Honest evaluation.** Every statistic that reads a cue value, a label or an alignment is computed on the 5 dev folds only (`data/splits/m3_speakers.json`).
Test-fold speakers are used for counts, for their ids in the selection file, and for audio embeddings (the label-free split-integrity checks: duplicates,
wrong speaker). No test-fold cue, quality field, alignment or distribution was read (`select_samples.py`, `table_checks.py`, `audio_shard.py` have the guards;
`audio_shard.py measure` returns right after the embedding for a test-fold utterance). `eval_human/` (TIMIT, Hillenbrand) was not used, only cited.
Nothing below was applied to any data. All rules are **proposed, for lead approval**.

## Reproduce

`.github/workflows/validate.yml` (run 48992569409 for the numbers below; smoke runs 48991323698 and 48991768863 were plumbing fixes). Jobs: `unit` (pytest,
12 tests), `tables`, 35 `shard` jobs (about 20 concurrent; the three VCTK shards took 1.5 to 2.3 h each because of the split-half pipeline runs and the
range-request download), `mfa`, `merge`. Results: `results/tables.json`, `results/audio.json`, `results/mfa.json`; `python3 scripts/summarize.py` prints every number quoted here
(`results/summary.txt`). The table checks were re-run locally from the committed script after the CI run (a field-name fix in the LibriTTS-P check, see Open items); the
`tables.json` here is that re-run, from the same release asset (sha256 checked by the workflow). Sample: `selection.v1.tsv` (committed, seeded hash): up to 12 ok dev utterances of at
least 2 s per dev speaker (4 of them for the second-method checks), 12 ids per test speaker (embedding only), 200 dev utterances per corpus for MFA, and the whole
utterance list of 60 LibriSpeech and 30 VCTK dev speakers for split-half reliability.
Code added outside `data/validation/`: `crates/pipeline/src/bin/dump.rs` and `process::dump_utt` (print alignment, tokens and F0 frames of the production code; estimators unchanged).

## Methods chosen

| check                                  | method                                                                                                                                                                  | why                                                                                                                        |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| aligner vs another aligner             | Montreal Forced Aligner 3.4.5, `english_us_arpa` v3.0.0 (same pin as `eval_human`)                                                                                      | the established forced aligner, already the reference in `eval_human/RESULTS.md`                                           |
| vowel label vs acoustics               | per-vowel Gaussians on (ln F1, ln F2) minus ln s, fitted on the other folds, trimmed refit (confident-learning style, Northcutt et al. 2021)                            | no new model: Gaussian discriminant, cross-fitted so a token never helps classify itself                                   |
| second F0 tracker                      | Praat autocorrelation `To Pitch (ac)` (Boersma 1993), 60 to 500 Hz                                                                                                      | the pipeline tracker is pYIN, so a second pYIN or YIN would share its failure modes; autocorrelation is a different family |
| second formant method                  | Praat Burg (parselmouth), 5 formants, at the ceiling the pipeline chose for the utterance                                                                               | the standard reference method; pipeline uses DAP-style LPC                                                                 |
| speaker embedding                      | ECAPA-TDNN `speechbrain/spkrec-ecapa-voxceleb`, cosine                                                                                                                  | off-the-shelf, trained on VoxCeleb (no LibriSpeech or VCTK)                                                                |
| duplicate and wrong-speaker thresholds | genuine vs impostor score densities of the data itself (Gaussian fit): the Bayes point for equal priors, and the point where one false pair is expected among all pairs | stated derivation, no constant                                                                                             |
| band limit                             | long-term average spectrum, largest 300 Hz cliff of at least 15 dB from 3 kHz, spectrum stays low above it                                                              | MP3 and resampler low-passes are brick-wall; speech roll-off is not                                                        |
| split-half reliability                 | utterances alternate into two halves by seeded hash, the real pipeline run on both, Pearson r stepped up by Spearman-Brown                                              | the textbook reliability of a pooled estimator                                                                             |
| label noise                            | noisy-label logistic regression (Lawrence and Schoelkopf 2001) on F0, ln s, F2n; flip rate e fitted jointly, speaker bootstrap                                          | the flip term of the model, estimated on the same cues                                                                     |

## Results (as printed by `scripts/summarize.py`; LibriSpeech / VCTK)

**Alignment.**

1. MFA agreement (200 dev utterances per corpus; re-run 2026-12-12 with the arrange fix, run 49010844183, after the first run mis-assigned VCTK ids such as `s5`): vowel midpoint of the
   pipeline inside MFA's interval 0.949 [0.943, 0.955] / 0.946 [0.934, 0.957] (speaker-cluster CI); the reverse direction 0.969 / 0.971; onset within 20 ms 0.854 / 0.853; 94% of the
   pipeline's vowels matched to an MFA vowel by label sequence. Agreement, not accuracy.
2. Acoustic vowel-label check (286,795 / 3,078 tokens): mismatch 0.424 / 0.386, gross mismatch 0.139 / 0.112 (0.080 / 0.066 without AH). These are upper bounds: vowel overlap is natural
   (AH, the reduced vowel, is 0.63 gross), so the absolute rate says little; it is useful per speaker: 78 of 1916 / 1 of 105 speakers have more gross mismatches than the
   binomial 99.9% bound at the corpus rate (ids in the json).
3. Split-half reliability (Spearman-Brown, all speakers; within label in the json, lower for F2n 0.94 to 0.97 and s 0.95 to 0.98 in LibriSpeech): F0 median 1.00, F0 p90 0.997 / 0.997, s 0.991 / 0.998, F2n 0.990 / 0.996,
   /s/ peak 0.998 / 0.992, dispersion 0.986 / 0.975, hull area 0.974 / 0.975, voiced fraction 0.995 / 0.982. All cues are reliable at the speaker level; the weakest are the vowel-space cues.
4. Human labels: `eval_human/RESULTS.md` (done, cited: 94.3% on TIMIT vowel midpoints; MFA 95.7%).

**Pitch.** Octave jumps between adjacent frames: 0 speakers above 1% for the pipeline tracker in both corpora (Praat ac: 51 / 9 speakers). Against Praat on 7,663 / 420 utterances: gross pitch error
(>20%) 0.0236 / 0.0229, octave error 0.0078 / 0.0078; speaker medians correlate 0.955 / 0.998 (differences in the json, median about 0.06 st), speaker p90 0.907 / 0.681. Creak proxy
(voiced frames at or below 75 Hz, not Kane et al. creak detection): mean 0.044 / 0.016; 998 of 1916 and 16 of 105 speakers exceed 1% of frames (mostly men; per-speaker rates in `audio.json`).

**Resonance.** s (p2.5, median, p97.5): F 0.987, 1.087, 1.190 / 1.000, 1.083, 1.163; M 0.839, 0.926, 1.027 / 0.862, 0.922, 0.984. Median 95% interval width (in ln s) 0.022 to 0.028; MAD-rule outliers
(|M| > 3.5) 10 speakers in LibriSpeech, 0 in VCTK. Against Praat Burg on 95,624 / 1,033 tokens: median |ln F2 ratio| 0.018 / 0.018, |ln F1| 0.034 / 0.035; 91% / 92% of F2 within 10%; speaker normalised-F2 medians correlate 0.985 / 0.960 (RMSE 0.016 / 0.024 ln).

**Failure bias.** Failed utterances 636 of 225,249 (0.28%) / 3,660 of 42,684 (8.6%), all "no vowel token long enough" (plus 28 "no word in the dictionary" in LibriSpeech). Women minus men: -0.07 pp [-0.14, -0.01] / -4.6 pp [-6.7, -2.2]:
the failures lose men, not high voices; no trend with pitch within label (Spearman 0.02, -0.01 / -0.12, -0.06; all p > 0.3). VCTK failures are short, silence-trimmed utterances; 34% of VCTK utterances have no /s/ (3% in LibriSpeech).

**Channel and corpus shift.** SNR median 29.1 / 22.8 dB; LibriSpeech SNR 2.5th percentile 7.3 dB. Clipping at 0.1% of samples in 81 / 0 utterances. Band limit (sampled files): 3.3% / 0.4% are
low-passed; 240 / 5 below 7 kHz (the /s/ band is 3 to 7 kHz); 25 LibriSpeech speakers have every sampled file low-passed (MP3 corners near 7.2 to 7.6 kHz). 38% of LibriSpeech utterances use the robust graph (a word not in CMUdict). Quality does not change the noise of
utterance s (MAD of ln s_utt - ln s_speaker 0.030 to 0.033 across quintiles of SNR, phone confidence, garbage, clipping). Shift between corpora within label (median difference in pooled-SD units, LibriSpeech minus VCTK; F / M): F0 median -0.11 / 0.63, s 0.07 / 0.10 (CI contains 0),
F2n 0.45 / 0.48, /s/ peak -0.85 / -0.56, /s/ CoG -0.77 / -0.59, voiced fraction 4.6 / 3.3, hull area 0.72 / 1.07, F0 sd 1.5 / 1.0: s is corpus-invariant, the /s/ cues, voiced fraction and the vowel-space cues are not (channel and speaker-population effects are confounded here). Full table in `tables.json`.

**Labels (dev only).** LibriTTS-P against SPEAKERS.TXT: 36 disagreements, 3 ties, 31 not annotated among 1,916 dev speakers (1.9% of 1,882 annotated; inflated by the split, which put all 40 disputed speakers in dev; corpus-wide 1.5%). Flip rate the cues support
(noisy-label logistic on F0, ln s, F2n): 0.99% [0.37, 1.54] LibriSpeech, 0 VCTK (CI [0, 4e-8]); 25 LibriSpeech speakers have a label posterior below 0.05 (an upper bound: class overlap is not separable from flips). Common Voice conflicts: pending.

**Leakage.** 2,342 speakers, 28,104 utterance embeddings. Genuine (half vs half of one speaker) cosine median 0.955; impostor mean 0.104. Bayes threshold (equal priors) 0.758: 33 speaker pairs, **14 straddle dev and test**, 14 straddle dev folds, none cross-corpus; 14 pairs are at 0.90 or above
(6 straddle dev/test). Pairs: (1054 test, 1760), (1054 test, 1474), (1097, 2288 test), (5484, 6583 test), (726, 886 test), (3816, 3852 test), (1472 test, 1765), (2694 test, 3157), (2694 test, 8193), (2504, 2730 test), (1724 test, 1809), (7848, 8316 test), (1414, 2694 test),
(3179 test, 5660) (cosines 0.94 to 0.81, all in `audio.json`). The one-false-pair threshold (0.586, Gaussian tail of impostor scores, probably too loose) gives 318 pairs, 8 cross-corpus. **The committed splits are not changed (stop condition); the lead decides.** Same-voice pairs are the known LibriVox readers with several ids; the embedding cannot tell a recording-condition
match from the same person, so a listening or metadata check of the top pairs is advisable.

**Wrong or multiple speakers per id.** Utterance vs leave-one-out centroid: threshold 0.511 (Bayes point), genuine miss rate 0.48%; 11 of 2,342 speakers exceed the binomial 99.9% bound (8 dev, 3 test; ids in `audio.json`).

**Coverage (dev).** LibriSpeech 924 F (362 h) / 992 M (389 h); VCTK 60 F (22.2 h) / 45 M (15.0 h); accent and age counts in `tables.json` (VCTK: Scottish 14 of 45 men; 58 of 60 women and 44 of 45 men aged 18 to 29; LibriSpeech has no age or accent). F0 bands (4 st) per label: very few
speakers beyond 20 st or below -8 st. Test folds: 317 / 4 speakers, 38,579 / 1,599 utterances (counts only).

## Proposed rules (proposed, for lead approval; none applied)

1. **Duplicate groups.** Merge speaker pairs with cosine at least 0.758 (33 pairs, derived as the equal-prior Bayes point) into one group for fold assignment; pairs straddling dev and test (14) need the lead's decision (drop the dev side from training, or accept). Count: 33 pairs, 14 dev/test.
2. **Wrong-speaker ids.** Exclude the 8 flagged dev speakers (binomial rule above) from training, or down-weight to zero their flagged utterances. Count: 8 speakers.
3. **Band-limited /s/.** Set the two /s/ cues missing for speakers whose sampled files have a cutoff below 7 kHz (the cue band's upper edge): 240 of 22,992 / 5 of 1,260 sampled files; the speaker-level count needs the full pass (only a 12-utterance sample was measured, not every file as the plan says; a full pass costs the corpus download again).
4. **Vowel-mismatch speakers.** Down-weight the 78 LibriSpeech and 1 VCTK speakers with excess gross mismatch (weight 0.5 is a placeholder; the lead picks, or fit it in M3 as a nuisance term).
5. **Label noise.** Put the flip prior at the cue-supported 1% (CI 0.4 to 1.5%) for LibriSpeech, in line with the 1.5% from LibriTTS-P; keep the 40 disputed speakers flagged and review the 25 with label posterior below 0.05.
6. **No quality exclusion.** SNR, clipping and aligner confidence do not change the noise of s (MAD flat at 0.030 to 0.033), so no data-driven cut exists. Weight speakers by the inverse variance from `scale_ci95` (the established heteroscedastic weighting) instead of excluding.
7. **VCTK failures** lose men more (11.2% vs 6.6% of utterances); speaker-level cues use the remaining utterances, so no rule, but M3 should carry the per-speaker utterance count.
8. **Corpus term.** The shift table supports a per-corpus term for the /s/ cues, voiced fraction, hull area and F0 sd; s needs none.

## Pending for Common Voice

Every script takes a corpus name: add the adapter branch in `audio_shard.py fetch`, the name to `validate.yml` (`corpora`, plan job) and rerun `select_samples.py`. Not possible without the data: conflicting `client_id` gender values (label check), several client_ids per user
(speaker-embedding leakage across `client_id`s, the same duplicate check but with the embeddings of all Common Voice speakers), band-limit and channel checks on phone-recorded audio, failure bias, coverage by age and accent, shift against the other corpora.
`table_checks.py`, `audio_merge.py` and `mfa_compare.py` already run on any corpus present in the tables and shard outputs.

## Open items

- The `tables` CI job ran with a bug (LibriTTS-P field read from `meta` instead of the line top level; every speaker counted as disagreeing). Fixed in `table_checks.py`; tables re-run locally; the CI job was not repeated.
- Total Actions wall time was about 2 h 40 min for the full run (the three VCTK shards), above the 2 h target; LibriSpeech shards took 20 to 30 min each.
- ECAPA threshold fits are Gaussian; the 0.586 threshold depends on the tail shape.

## Lead decisions applied (2026-12-12, after the report; `docs/plan.md` "M2 data validation result")

The numbers above were computed on the split as committed before this change (old file sha256 `03a58729f5a43d1df202e82be5322c99f00d5c1e32e2fb51b231a80dc3084d74`), i.e.
including the 8 dev speakers now excluded and without the 10 test speakers now moved to dev. No number above was recomputed.

1. **Duplicate groups** (`groups.json`, 25 groups of 54 speakers, connected components of the 33 pairs at ECAPA cosine >= 0.758; made by `scripts/make_exclusions.py`).
   `make_splits.py ROSTER OUT --groups groups.json --exclusions exclusions.json` runs the unchanged base split (it reproduces the old file exactly without the options), then moves
   groups: dev/test groups wholly into their lowest dev fold, dev groups into their lowest fold, test-only groups stay. Result: 10 speakers moved test to dev (1054, 2730, 3852, 2288, 6583, 1724, 1472,
   3179, 8316, 886), 14 moved to a lower dev fold, `fold_before` is kept in the file. Test fold 317 to 304 speakers (3 excluded, 10 moved): LibriSpeech 152 F / 165 M to 141 / 163, VCTK unchanged (3 / 1).
   New `data/splits/m3_speakers.json` sha256 `b41101d95044caa3656d55f2e4649b2603e356f31bb4d0b9a86c6eaf66a9c274` (`groups_sha256` and `exclusions_sha256` inside). Checks (`data/splits/test_make_splits.py`):
   no group straddles folds, no `touched` (the 172) or `disputed` speaker is in a test fold.
   **M3b v3 test draw (`bench/real/test_list_v3.json`, not edited): affected speaker ids = `2074` only (drawn from fold 4, now excluded as a multi-voice id).** No v3 speaker was moved to another fold. `splits_sha256` inside that file no longer matches the new split file.
2. **Excluded speakers** (`exclusions.json`, `speakers`, reason and evidence per id): 11 LibriSpeech ids (8 dev: 1094 2074 2312 2587 3554 4520 6676 8183; 3 test: 2694 5045 664), fold `"excluded"` in the split file; the app's `app/scripts/prepare-data.mjs` reads the file and
   skips them (reference table: 2023 speakers; it was 2021 + 10 moved - 8 excluded). `vcommon.is_dev` and the validation scripts treat `excluded` as not dev.
3. **/s/ cues blanked** (`exclusions.json`, `cue_blanks`): 16 dev LibriSpeech speakers with more than half of at least 3 sampled files low-passed below 7 kHz; cues `s_peak_hz_median`, `s_cog_hz_median`, `s_peak_edge_frac`.
   Test-fold speakers were not measured (their audio is not read), so none are listed; consumers of the speaker table apply the blank (`vcommon.load_exclusions`). The tables in `data/cues/` are not edited.
   **Locked fold (2026-12-16, lead decision 7 of the M3 draft):** `scripts/band_check.py` (workflow `band-check.yml`, run 49854232028) applies the same rule to the 12 sampled files of every LibriSpeech speaker from audio and file ids only (no label, cue or model output). On the dev speakers it reproduces the list above exactly (16 of 16, same file counts; 1,916 speakers). On the locked fold (303 speakers, 3,636 files, 57 low-passed) it blanks 4 speakers: 1544, 6196, 6978, 7871 (`exclusions_test_librispeech.json`, same `cue_blanks` shape; report `results/band_check.json`). The test sample is the first 12 ids by hash whatever their status, as for the dev sample's selection but without the status and duration filter; 11 of the 3,636 files are under 2 s, and dropping them leaves the list unchanged.
4. to 7. decided, no code: vowel-label mismatch stays a reported covariate (no hand-set down-weight); label-flip prior about 1%, no manual review of low-posterior speakers; inverse-variance weights from `scale_ci95`, no quality exclusion; per-corpus terms for the /s/ cues, voiced fraction, hull area and F0 SD, none for s.

## Item 8: dev speakers labelled F with median F0 of 60 to 70 Hz (`results/f0_floor.json`, `scripts/f0_floor_check.py`)

Five dev LibriSpeech speakers are labelled F with a speaker F0 median of 62 to 70.5 Hz and s of 1.02 to 1.17: 1715, 1800, 2553, 3641, 4071 (2553 and 3641 are F by LibriTTS-P too; the others are not annotated). Not a label issue, not real, and not the adjacent-frame octave jumps
the earlier check counted (0 for the pipeline tracker): it is a **sustained lock of the tracker at its lower bound** (F0_MIN = 60 Hz; the values 61 to 64 Hz are the floor, within a semitone of it).

- 1800: every utterance (100%) has a median at the floor in both trackers (Praat ac 61 to 62 Hz): consistent with sustained vocal fry or a subharmonic that both trackers follow; physically not a modal F0 of 62 Hz for a woman.
- 4071: 55% of utterances at the floor; Praat gives 61 to 62 in two sampled utterances and 182/204 in the others (pipeline 202 in one).
- 2553 and 3641: the sampled utterance medians are 125 to 161 Hz (pipeline) and 130 to 213 Hz (Praat); 27% and 18% of utterances sit at the floor, which drags the pooled speaker median to 70 Hz. The speaker line is wrong; most utterances are right.
- 1715: voiced fraction 0.03, almost no voiced speech found; Praat reads 435 to 441 Hz: noise or whispered speech, F0 meaningless.
- Males show the same lock (4433, 4681: 84% and 96% of utterances at the floor, Praat 117 to 430 Hz); real low voices are fine (VCTK p254 77 Hz, both trackers agree; no VCTK speaker has any utterance at the floor).
Across 1,918 dev LibriSpeech speakers, 75 have at least one utterance median at the floor, 23 more than 5% of them, 8 more than 20%; 1,843 have none.
**Proposed rule (not applied, for lead approval):** treat an utterance F0 median at or below `F0_MIN * 2^(1/12)` (63.6 Hz, one semitone above the tracker's lower bound) as left-censored, not as a measurement (the established treatment of values at an instrument limit: a censored/Tobit
likelihood or dropping them), so the F0 cues of a speaker come from the uncensored utterances; flag the F0 cues of a speaker as unreliable when more than 5% of utterances are censored (23 speakers; derivation: 96% of dev speakers have none, so a positive share is outside the bulk,
and 5% is the share that moves a pooled median by the width of the 95th percentile range of utterance medians; the number needs the lead's check). A pitch-tracking fix (a lower floor or a cepstral check) is a pipeline change and out of scope.

## MFA arrange fix

`validate-mfa.yml` reran only the MFA agreement on the stored shard artifacts with the corrected corpus attribution: run 49010844183, 200 / 200 utterances; `results/mfa.json` replaced (about 3 minutes).

## F0 censoring at the tracker floor (lead decision on item 8; code `crates/dsp/src/f0.rs`)

**Rule.** Frames with F0 at or below `F0_CENSOR_HZ = 60 Hz * 2^(1/12) = 63.57 Hz` (one semitone above the tracker's lower bound `F0_MIN`) are left-censored: the tracker cannot report below 60 Hz, so such a frame says "at or below the floor", not a measurement.
They are left out of the F0 median, p90 and sd and counted in `creak_frac` (share of voiced frames censored; JSON `dsp.f0.creak_frac`, `n_uncensored`; cue `f0_creak_frac`, `f0_uncensored_frames`). `voiced_frac` and `n_voiced` still count every voiced frame. Nothing else in the tracker changed (the token F0 used by the formants is the same).
**Minimum.** A pooled recording (speaker line; the app's analysis) with less than 2 s of uncensored voiced time (`MIN_F0_VOICED_S` = `checks::MIN_VOICE_S`, the app's voice check) gets no F0 cue (NaN, null in JSON; not excluded: its other cues stay). Utterance lines are not blanked.
**Derivation.** One semitone is the width of the pitch-bin neighbourhood in which a lock at the bound cannot be told from a value below it (bins are 0.2 st, the Viterbi pitch-rate limit allows 35.9 octaves/s, so a lock reaches one semitone above the bound within a frame); the dev data show the frames pile up at 61 to 64 Hz and nothing physical lives there
for the corpus labels (item 8 above). It is the lead's decision; no speaker-level threshold is used. The bootstrap interval in the app uses the same limit.
**Check on dev (workflow `f0-refresh.yml`, run 49011933912; `results/f0_refresh.json`, `scripts/f0_refresh_merge.py`).** The pipeline re-run on whole speakers: the 75 dev LibriSpeech speakers with any floor utterance, 40 LibriSpeech and 10 VCTK dev controls (125 speakers, `selection_f0.v1.tsv`); Praat autocorrelation F0 pooled over up to 30 utterances per speaker as the reference.

- The 75 floor speakers: median |pipeline - Praat| 0.89 st before, 0.35 st after; within 1 st of Praat 39 of 75 before, 60 after; beyond 6 st 5 before, 4 after (the rest are noise-like recordings: 1715 and 4433 have Praat medians of 409 and 421 Hz and 3,203 and 2,198 uncensored frames; Praat itself is wrong or the audio is not voiced speech). In the plausible range for their label (1st to 99th percentile of the other dev speakers: F 143 to 258 Hz, M 83 to 185 Hz): 67 before, 73 after.
  The five speakers of item 8: 2553 70.0 to 157.4 Hz (Praat 72.7, itself floor-locked on its sample), 3641 70.5 to 199.0 (Praat 169.3), 4071 63.1 to 186.5, 1800 62.6 to 71.1 (Praat 61.4: consistent with real fry, still low), 1715 65.5 to 74.7 (noise).
- All 119 refreshed speakers with any censored frame: the censored share is median 10%, 90th percentile 37%, largest 67%; the speaker F0 median moves by a median of 0.45 st (58 of 119 by more than 0.5 st, mostly upward). Against Praat the signed error goes from -0.23 st (36 speakers more than 1 st too low) to +0.17 st (11 more than 1 st too high, 5 too low); against Praat restricted to the same uncensored frames 112 of 119 agree within 1 st (77 before). The upward overshoot of some speakers (for example 1563: 163 to 229, Praat 175)
  is the cost of dropping frames that may be real low pitch instead of treating them as "below the median"; a censored (Tobit-type) median would keep them as low values. Not done, as decided.
- VCTK: censored share 0 to 0.2% (7 of the 10 control speakers have any), F0 cues change at the third digit. Cues other than F0 are bit-identical for all 125 speakers. Speakers with no censored frame (6 of 125) are bit-identical in every cue; nearly every other speaker has a few censored frames, so almost all LibriSpeech F0 rows will change.
**Tables.** `data/cues/*.speakers.v1.jsonl` and the release `cues-v1` utterance tables are NOT recomputed: that is a full re-extraction (same cost as the original, hours of Actions). Rows that change: the `f0_*` cues (and `dsp.f0` block) of almost every LibriSpeech speaker (median change 0.45 st, up to 11 semitones for floor-locked speakers) and a few VCTK ones; the F0-based map in the app still shows the v1 values.
Recommendation: batch the re-extraction with Common Voice processing (one run, new `f0_creak_frac` and `f0_uncensored_frames` columns, version v2 of the tables); until then F0 numbers in the v1 tables are the uncensored ones.
**App.** The recording checks show an information line "Some of your reading was creaky; it was left out of your pitch." from 5% creaky frames (provisional like the other passage limits); under 2 s of steady voice the pitch card says "No pitch number".
**README numbers above** (computed on the old split) were not recomputed: it needs `table_checks.py` and `audio_merge.py` to be re-run and the prose updated, not just `summarize.py`.

**Decision (lead, 2026-12-12): plain exclusion stays.** Floor-locked frames are treated as missing, not as low values: the dev evidence shows most floor-locked speakers really sit at 125 to 210 Hz, so those frames are tracking failures with unknown F0, and a censored-low (Tobit) median would assume the wrong thing.
**Known limitation:** against pooled Praat, 11 of 119 refreshed speakers end up more than 1 st too high after censoring (1 before) and 5 more than 1 st too low. Praat is a reference, not the truth; a second-tracker comparison can revisit it.
**Map:** a missing pitch (under 2 s of steady voice) leaves the user off the map with one line ("Your pitch could not be measured, so you are not shown on the map."); component test in `components.test.ts`.

## Label and hum rules R1 to R5 (lead decision 2026-12-13; plan `docs/research/label-and-hum-plan.md`, pre-registered before this change, `bench/PREREGISTRATION_v3.md` Amendment 3)

**R2 applied.** 9 LibriTTS-P multi-voice ids added to `exclusions.json` (reason "LibriTTS-P multi-voice"): dev 4455, 6032, 3546, 2262, 8097, 1734, 3793, 8295 and test 157. Splits regenerated with the unchanged command
(`make_splits.py rosters.tsv m3_speakers.json --groups groups.json --exclusions exclusions.json`, which reproduced the old file byte for byte before the change); only those 9 speakers changed fold.
Splits sha256 before `f29d2296455162f7ce59a7c8e4899723d71fd546f25a11b1d1d57ab6f868237d`, after `078cd80bb78b2654f4f97e3c7c9308ca3fb51ea5fa7158501f91f204d110144a`.
Counts per fold (before to after): LibriSpeech F folds 0..4 186/190/185/183/182 to 185/187/185/183/180, test 141 to 141, excluded 9 to 15; LibriSpeech M 202/198/201/198/193 to 202/197/201/197/193, test 163 to 162, excluded 2 to 5;
VCTK unchanged (F 12 x5, test 3; M 10/9/9/9/9, test 1). None of the 39 scored v3 LibriSpeech speakers is affected.
**R1 (owner amendment 2026-12-13).** The 36 LibriTTS-P disagreements and 3 ties of the split file (all dev) are excluded (reasons "LibriTTS-P listeners disagree with corpus label" / "LibriTTS-P tie"), not relabelled; no `perceived_*` fields. The split above was regenerated again: sha256 `92f19217247030e5cfd580a9d13e7ad1f1b3794962f7b547ea9560cbc1aba628` (the `078cd80b...` file with the perceived fields was only on main for one commit).
Folds 0..4 before (after R2) to after: LibriSpeech F 185/187/185/183/180 to 180/183/181/179/177, M 202/197/201/197/193 to 198/196/198/194/185; test 141 F / 162 M unchanged; excluded F 15 to 35, M 5 to 24; VCTK unchanged. Owner listening ratings go to `listening/` (see its README).
**R3 to R5.** See the plan; R3 counts and R4 hum flags are in the sections below as they are produced.

## R4 hum flags (detection only; run 49083467574, `scripts/hum.py`, `results/hum_flags.json`)
Thomson harmonic F-test on aligner pause intervals (up to 12 utterances per speaker, every fold, pauses and audio only), Fisher-combined per line, Bonferroni over 8 lines, alpha 0.01. Flagged / speakers: LibriSpeech 1,559 / 2,233 (50 Hz 361, 60 Hz 1,198; 662 not flagged, 12 with too little pause), VCTK 25 / 109 (all 50 Hz; 0 insufficient). These are detections at alpha only, not an effect-size threshold: `hum_db` is stored as the covariate and the threshold is derived later (plan, order of work 5). Common Voice (6 subsets, private, rows in the private release `cv-hum`): 708 flagged of 2,888 speakers (50 Hz 324, 60 Hz 384; 7 insufficient).
The high LibriSpeech share shows that detection at alpha alone flags weak lines; analyses use `hum_db`.

## Common Voice (v21, run 49460151092, all 9 subsets in one job)

Files: `results/cv_validation.json` (hashed ids, pair cosines, band counts; no embeddings), `groups_commonvoice.json`, `exclusions_commonvoice.json` (empty: no exclusion is applied), final split `data/splits/m3_speakers_commonvoice.json` (base split `m3_speakers_commonvoice_base.json` was committed first). The check covers every speaker including test (it finds leakage; it reads no cue values).
- Duplicates: genuine cosine 0.751 (sd 0.113), impostor 0.104 (sd 0.092). The Gaussian Bayes point (0.398) flags 153,288 pairs and is unusable on Common Voice (heavy impostor tail), so the LibriSpeech/VCTK threshold 0.758 is used (fixed beforehand, not tuned here): 62 pairs, 49 groups (44 of 2, 3 of 3, 1 of 4, 1 of 5), no group with mixed labels, 19 groups span test and dev and move wholly to dev. Final counts: F test 225, folds 264/263/263/255/256; M test 722, folds 846/841/840/829/835.
- Conflicting-gender client_ids (already dropped by R3, not in the roster): 305 British, 150 South Asian, 67 Australian, 18 Scottish, 20 Irish, 11 Malaysian, 2 Southern American; undeclared clients are also dropped.
- Band limit: 168 speakers (2.6%) have a clip with a cutoff below 7 kHz (31 in the test fold); proposal only: set the two /s/ cues missing for them, as for LibriSpeech.
- Dev-only checks (5492 speakers): utterance failure rate F 2.0%, M 3.3% (by subset 0.7% to 4.7%, highest Australian and British men); median SNR 24.0 dB (LibriSpeech dev 25.4), 18 speakers with clipping above 0.1% of samples (LibriSpeech 0); median F0 F/M 198.6/118.0 Hz (LibriSpeech 200.3/118.3); age: 20s dominate (M 1801, F 447), 70+ under 2%.
