# Pre-registration v3 (M3b formant round; written 2026-12-12 before any test data of this round was generated, processed or scored)

Nothing in this file was computed on the v3 synthetic test, the v3 LibriSpeech list or the Common Voice list. No audio, truth, tokens or estimates exist for them.
Dev numbers below are cross-validated by speaker on DEV data only and are in `bench/m3b_dev/` (`select.txt` is the selection run printed by `m3b_report.py select`).

## Fresh test draws (committed in step 1, commit `97b140f`, before any M3b computation)
- Synthetic v3: `bench/vtlgen/manifest_v3.json`, seed 7131017 (arbitrary, fixed before generation), 120 JD3 speakers (20 per tract-length bin, 5 F0 bands), canonical sha256
  `4c37545a6f42136768ecb84f303debf9d9cb99145996740707fc9c73ae91d674` (`MANIFEST_V3.sha256`). Arms on the same 120 speakers: `clean` (as v2) and `stress` (300..3400 Hz mu-law phone channel,
  SNR 10..20 dB, glottis quality 0.85..1.0, velum open 0.2..0.4 cm2 on every token, 2 tokens per vowel). Generator `gen_v3.py` (frozen `gen.py` untouched), `shard_audio.py`; generate with `bench-audio.yml`
  (`manifest=bench/vtlgen/manifest_v3.json group=test arms=clean,stress`); truth with the v1 truth path (`bench-gen.yml mode=truth`, manifest v3). NOT generated yet.
- LibriSpeech v3: `bench/real/test_list_v3.json` (seed 20261214, sha256 `363e6a04a9e70da6e87159834c911ec10be9046204ecb86018fa604aa6017bb8`): 40 speakers (20 F, 20 M) of M3 dev fold 4, not touched, not disputed, at least 2 chapters of at least 3 min.
  Zero overlap with the 172 used speakers (checked). Common Voice (about 30 speakers, clips on at least 2 dates, fold 4): hook `draw_commonvoice` in `bench/real/draw_test_v3.py`, to be run once Common Voice is in the splits; its output is registered by a later commit before any scoring.

## Method frozen (code commit `bd90521`, Rust crate `crates/dsp`: `hstw.rs`, `m3b.rs`, `tokens.rs`; driver `examples/m3b.rs`; pipeline bin `vocalotl-tokens`)
Dev-fitted models (fit on all dev): `data/m3b/models_syn_dev.json` sha256 `3aa962439c3d24002e691b4b09f4caad4b6895eb1a186346a5cf3ba72d4926c5` (synthetic dev, truth-anchored, 60 speakers x 5 bands),
`data/m3b/models_real_dev.json` sha256 `3ca7d2fc92e71f1bc4f4ff6f575b6caac662c79eda19fb4a5e15c52161c6dfe4` (189 real dev speakers, EM from m0avg, minimum token duration 0.04 s). Source hashes: hstw.rs `2ba6bc72...97b140`.. see `sha256sum` in the report of commit bd90521: hstw.rs 2ba6bc729dabf0d37467b20c271a7d2613f80913f9a8de97d7bf07c0416b3042, m3b.rs d6b439487bfd9ec56a87d9e6d7ea461265a0a5d06690a77963990974227640b0, tokens.rs 713aeeab420194cdc367bcce43914fb82cd1ebff1e47ef96b75120e3db6e97b3, examples/m3b.rs 0b761618668268b73ecbbe3ab26f366f2c7d2571f41e55af3d8e1f216749026e, bench/m3b_report.py f789611deeb214514e799208471865d5f4d748d661b1739417e75c4ac56b2b51.
Candidates carried forward (the lead decides on (iii), see below): **fuse** (BLUE fusion of HSTW and m0avg, no token weights) and **hs** (HSTW alone). `fusew`/`hsw` (token weights) are not carried: no gain over unweighted (below). `mf` (multi-frame DAP) is the fallback, not carried.
Analysis: scoring command `m3b apply --models M.json --tokens T.jsonl --domain syn|real --out R.csv` (real tokens with `M3B_MIN_DUR=0.04`), then `python3 -I bench/m3b_report.py syn|real ...` with the flags used on dev. Truth for test: median reference, centred on the mean of the v3 test speakers (as dev).

## Dev results (CV by speaker; baseline m0avg reproduces the M1 v2 dev numbers: slope 0.89, RMSE 0.034, F0 slope 0.04, ICC 0.96)
Synthetic clean (300 readings): m0avg slope 0.890 RMSE 0.0337 F0slope +0.037 SDC 3.26% | HSTW 0.895 / 0.0155 / +0.003 / 1.16% | fuse 0.895 / 0.0156 / +0.005 / 1.14% | mf 0.861 / 0.0315 / +0.026 / 4.08%.
Synthetic stress (300): m0avg slope -0.08 RMSE 0.109 | HSTW 0.79 / 0.027 | fuse 0.64 / 0.042 | mf 0.12 / 0.113. Real dev (188 speakers, min token 0.04 s): ICC / SDC / cross-session SDC / warp slope: m0avg 0.864 / 3.35% / 5.65% / 0.899 | HSTW 0.926 / 2.75% / 5.38% / 0.960 | fuse 0.953 / 1.98% / 4.27% / 0.924.
Minimum token duration (lead addition; fuse SDC, m0avg SDC): 0.04 s 1.98%, 3.35%; 0.06 s 2.05%, 3.12%; 0.08 s 2.64%, 3.51%. Hard cut at 0.04 s chosen (the floor of the 25 ms analysis window). The duration weight (covariate log duration in the weight model) did not beat the hard cut (m0w 3.84% at 0.04 s).
Selection rule (docs/plan.md) on dev: (i) ICC non-inferior (upper CI bound of diff >= 0), (ii) upper bound of dSDC <= +0.5 pp, (iii) WORLD warp slope within 0.03 of 1, (iv) synthetic RMSE upper bound of diff <= +0.005. (i), (ii), (iv) hold for hs, hsw, fuse, fusew, mf. (iii) fails for all, the baseline too (m0avg 0.899, hs 0.960, fuse 0.924): NO candidate qualifies under the literal rule; the lead decides. Lowest SDC/slope among those passing the others: fuse 2.21, fusew 2.26, hs 3.08, mf 3.58, m0avg 3.76.

## Predictions for the test sets (stated before scoring; intervals = dev CV value widened for a fresh draw)
1. Synthetic v3 clean: m0avg slope 0.85-0.93, RMSE 0.030-0.042; HSTW slope 0.85-0.93, RMSE 0.012-0.022, F0 slope |.| <= 0.015; fuse RMSE within 0.002 of HSTW.
2. Synthetic v3 stress: HSTW RMSE 0.02-0.045 and slope 0.6-0.9; m0avg RMSE above 0.08 (slope below 0.3); fuse worse than HSTW (BLUE weights from a bootstrap are unreliable when m0avg is biased).
3. LibriSpeech v3 (40): within-sex ICC fuse 0.90-0.96, m0avg 0.80-0.90; SDC for one whole-recording reading fuse 1.6-2.8%, m0avg 2.8-4.0%; cross-session (two chapters) SDC fuse 3.5-5.5%, m0avg 4.5-6.5%.
4. WORLD warps were not drawn for the test list; the warp slope is a dev-only criterion.
Decision rules: a method is judged "better than m0avg" on a test set when the paired speaker-bootstrap 95% CI of dRMSE (synthetic) or dSDC (real) lies entirely below 0; reported as it comes out, both arms, no re-tuning after scoring. If the lead adopts fuse, the app needs HSTW templates (about 6 KB JSON per domain) and a method version bump.

## Dev checks the researcher left open
- Stress-0 vowel tokens in the Rainbow Passage (CMUdict first pronunciation, ten vowels): 41 of 104 (39%): AH 27, IH 8, ER 3, IY 2, UW 1. Stress-specific norms were not fitted separately; the stress covariate sits in the token-weight model and gave no SDC gain on dev.
- Harmonic amplitudes (`hstw::tests::harmonic_amplitudes_are_accurate_up_to_high_f0`, noise 30 dB, 3% F0 glide): median |error| 0.5, 1.1, 0.7, 1.3, 1.6, 1.4, 1.8 dB at F0 100, 150, 200, 250, 300, 350, 400 Hz; worst single harmonic 5-9 dB (deep valleys next to strong neighbours).

## Amendment 1 (2026-12-12, lead decisions of commit 0ecba11; written before any test audio of this round was generated)
1. Selection criterion (iii) becomes non-inferiority to m0avg: the lower bound of the WORLD warp-slope difference (method minus m0avg) is at least -0.03. Reason: the absolute band of 0.03 around 1 fails for every method including the baseline (m0avg 0.899), and WORLD's warp is not an exact tract scaling. Decided on dev data only.
2. Minimum token duration 40 ms for all methods (the estimators and the baseline use the same tokens). fuse and HSTW go to the test; the token-weighted variants and the multi-frame DAP are dropped.
3. The real-voice alignment is the Rust aligner (the product path), not MFA: the m0avg baseline of this round differs slightly from the M1 numbers (dev SDC 3.35% vs 3.28%, ICC 0.864 vs 0.873).
The original text above is unchanged. Test data generation after this amendment (nothing scored, no test metric looked at): see the hashes appended below by the generation commit.

## Amendment 2 (2026-12-12, before any scoring): speaker 2074 removed
LibriSpeech speaker 2074 (fold 4) is removed from the scored set: data validation excluded it as a multi-speaker id (`data/validation/exclusions.json`, commit 684696a). The exclusion rule was decided before any scoring and is not based on test metrics. The list stays at 39 speakers (no replacement draw); `bench/real/test_list_v3.json` is unchanged (its splits_sha256 field is the one at draw time). Splits file now: sha256 `f29d2296455162f7ce59a7c8e4899723d71fd546f25a11b1d1d57ab6f868237d`. Its tokens are generated with the others but must be dropped before scoring.

## Test data generated (2026-12-12, after amendment 1 and before any scoring; nothing scored, no test metric looked at)
- Synthetic v3 audio, clean and stress arms, 120 speakers: bench-audio run 48999665081 (artifacts `audio-v3test-0..7`, 30-day retention, raw int16 plus `index_*.jsonl`); tokens are extracted at scoring time with `m3b extract-synth`.
- Synthetic v3 truth: bench-gen truth-mode runs 49000832763, 49001719594, 49005330234, 49006802305, 49008089596 (artifacts `bench-truth*`, 14-day retention). Centred s_true values (median reference, centred on the 120 test speakers; truth only, no estimate): `bench/m3b_test/truth_v3.json`, sha256 `f52e5dc7faa19cb5d8905ed841bf60909e9e3db1810ff97ddd3e8241a9c231db` (made with `bench/m3b_truth.py TRUTH_DIR OUT test`).
- LibriSpeech v3 tokens (39 scored speakers plus 2074, to be dropped), minimum duration applied at scoring (`M3B_MIN_DUR=0.04`): m3b-real runs 49000815492 (train-clean-360, 21 speakers incl. 2074 if present there; artifact `m3b-tokens-v3test-train-clean-360-0`, sha256 `c309703f1612be42a40d94a4cf31e57f70d40800db3ee207ddb50c7e17f1742b`) and 49000817601 (train-other-500, 19 speakers; artifact `m3b-tokens-v3test-train-other-500-0`, sha256 `b1f5b329722f3744039b8f6321b6b67e43de18cb5a41e1bac0490c368da31f05`). Fetch: `bench/real/m3b_fetch.py bench/real/m3b_test_list_v3.json` (listed chapters, up to 3, first 8 utterances each as the tarball lists them), Rust aligner as on dev.
Score with the frozen models of code commit bd90521 (`m3b apply`), the amended criterion (iii), and 39 speakers.

## Durable copy and scorer update (2026-12-12, no scoring)
- The generated test data is copied to the public release `m3b-test-v3` (workflow `m3b-test-release.yml`, run 49017640262): `audio-v3test-0..7.tgz`, `m3b-v3-truth.tgz`, `truth_v3.json`, the two LibriSpeech token files (CC BY 4.0 credit in the notes), and `SHA256SUMS`. Scoring starts from it: `bench/m3b_fetch_test_release.sh DIR` (verifies SHA256SUMS), commands listed in that script.
- `bench/m3b_report.py` (commit d456d42): `select()` uses the amended criterion (iii) (bootstrap lower bound of the warp-slope difference to m0avg >= -0.03, `warp_noninferior`), and every report drops the speakers of `data/validation/exclusions.json` automatically; test `bench/test_m3b_report.py`.

## Amendment 3 (2026-12-13, before any scoring): label and hum rules
Rules R1 to R5 of `docs/research/label-and-hum-plan.md` (lead decision 2026-12-13, dev evidence only) are committed with this amendment.
1. The M3b primary analysis is unchanged: labels are frozen as drawn (`label_corpus`), the 39 scored LibriSpeech speakers and the synthetic and Common Voice lists are as registered.
2. R1 to R5 change none of the 39 LibriSpeech v3 test speakers. Check made on `bench/real/test_list_v3.json` against `data/splits/m3_speakers.json`: none of its ids is one of the 9 multi-voice ids (4455, 6032, 3546, 2262, 8097, 1734, 3793, 8295, 157); none is disputed (R1 relabels nothing anyway); the list has 40 ids, and 2074 is already dropped by Amendment 2. R3 and R4 touch Common Voice and flags only. Hum flags are covariates and cause no exclusion.
3. Secondary analysis, pre-registered now: the same scoring with the hum-flagged speakers (R4 detection) excluded, reported next to the primary and never in its place. The flag is computed on pause intervals and reads no cue value or test metric.

## Amendment 4 (2026-12-13, before any scoring): owner decision on labels (R1 amendment)
Details: `docs/research/label-and-hum-plan.md`, Amendment 1. The 40 LibriSpeech speakers whose LibriTTS-P majority disagrees with the corpus label or ties are excluded (not relabelled); none of them is in the locked test fold or in `bench/real/test_list_v3.json` (checked: the list has no `disputed` speaker), so the 39 scored speakers and the M3b primary analysis are unchanged and labels stay as drawn. The hum secondary analysis of Amendment 3 stands. Disclosure: excluding disputed voices removes some atypical voices; label accuracy reported by the M3 models applies to the cleaned population.
