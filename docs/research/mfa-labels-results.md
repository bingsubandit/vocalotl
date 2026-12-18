# Results: align.bin retrained on our own MFA labels (2026-12-18)

Scored once, as pre-registered in `prereg-mfa-labels.md` (commit 111d674, before the labels or the model existed). Workflow `.github/workflows/mfa-labels.yml`, run 50268958667 (commit 03bc02d). Verdict: **every criterion passed; the new model ships.**

## Labels (release `mfa-labels-v1`, CC BY 4.0)

MFA 3.4.5, english_us_arpa v3.0.0 acoustic model and dictionary (sha256 checked), per-speaker folders, `--beam 10 --retry_beam 40`. `PROVENANCE.json` in the release has the versions, command and counts.

| subset | utterances | not aligned | hours | 4 s or longer | `[UNK]` intervals | sha256 |
|---|---|---|---|---|---|---|
| train-clean-100 | 28,539 | 0 | 100.6 | 27,269 | 2,473 | `d5e4de39...` |
| dev-clean | 2,703 | 0 | 5.4 | 1,940 | 178 | `f7d3dea0...` |
| test-clean | 2,620 | 0 | 5.4 | 1,850 | 213 | `12ac03df...` |

The earlier table had 28,538 train utterances and 177 / 213 `[UNK]` in dev / test. A diagnostic on dev-clean only (smoke run, not registered): 87.5% of 10 ms frames carry the same class in both tables.

## Model

Shipped configuration, one run, seed 0, 45 minutes: **4,822 steps** (the shipped model had 2,361: the runner now has 4 cores, the first one 2; the duration, not the step count, is the fixed setting). Decoder parameters unchanged. `align.bin` sha256 `1c3cf67404b295a6d6493026e59e397091156cbd49f16d00020bbea023d6508e`, 1,057,408 B (same architecture and size).

## A. Human-labelled timings (locked; scored once)

Scorer frozen (`freeze.py --check`, only `align.bin` exempt). Printed output: `eval_human/results/mfa-labels/results_printed.md`; criteria: `eval_human/results/mfa-labels/human.json`.

| | before (12-12) | after | criterion | |
|---|---|---|---|---|
| A1 slot midpoint-in, clean TIMIT, strict vs human | 94.3 [93.4, 95.3] | **95.4 [94.5, 96.3]** | at least 93.3 | pass |
| A2 paired, boundaries within 20 ms (new - old) | | **+5.3 [+4.3, +6.4] points** | lower bound at least -3.0 | pass |
| A2 paired, label-matched midpoint-in (new - old) | | +0.3 [-0.5, +1.2] points | lower bound at least -2.0 | pass |
| A3 Hillenbrand clean slot midpoint-in | 100.0 | 100.0 | at least 98.0 | pass |
| A4 TIMIT phone chain slot midpoint-in | 91.2 | 92.7 | at least 89.2 | pass |

Also (not registered as criteria): boundaries within 20 ms 79.3 → 84.6%, median boundary error 10.2 → 8.4 ms, within 40 ms 96.6 → 96.9%; slot coverage 98.5 → 98.4%; slot purity 84.5 → 86.7%; WORLD +4 / +8 semitones slot midpoint-in 94.1 / 93.9 → 95.1 / 95.0; F0 band 200 Hz and up 92.7 → 94.5. MFA itself against the same human labels: 95.6 (slot), 87.0% within 20 ms. Hillenbrand vowel edges within 20 ms 92.1 → 93.3%.

Against the expectations: the primary came out at the top of the expected range (94.3, 93.0-95.5) and the boundary gain (+5.3) above it (-1 to +2). One cause is visible: the earlier labels were on a 10 ms grid, the new ones on MFA 3's grid, and the boundary medians moved toward MFA's. The step count doubled at the same time, so the two effects are not separated.

## B. Passage gate (robust decoder, words found at least 80%, garbage at most 25%)

`crates/align/results/relabel/gate.json`.

| set | old model | new model | criterion | |
|---|---|---|---|---|
| B1 synthetic, right text (6 texts x 4 voices) | 24/24 | 24/24 | all pass | pass |
| B1 synthetic, wrong text | 0/120 | 0/120 | none pass | pass |
| B2 VCTK dev, rainbow_app / rainbow_rest / stella on own text | 104/104, 105/105, 105/105 | 104/104, 105/105, 105/105 | at least old minus 1 | pass |
| B2 VCTK dev, wrong passage | 0/314 | 0/314 | none pass | pass |
| B3 every passage on main at the end (rainbow, wind, bakery, storm), synthetic, right | | 16/16 | all pass | pass |
| B3 the same, wrong | | 0/48 | none pass | pass |

B3 ran on the dev box after pulling main: graphs rebuilt with `train/make_passage_graphs.py` (unchanged), espeak-ng 1.51, the same four voices. The wrong-text margin grew slightly: on real takes, words found on a wrong passage fell (median 45 → 38% for Rainbow takes) and garbage rose (41 → 46%).

## C. End-to-end resonance and pitch (VCTK dev passage manifest, `vocalotl-cues --scale-method 2`)

`crates/align/results/relabel/cues.json`. 419 speaker lines (105 speakers x 4 texts; one has no pitch), all ok with both models.

| | result | criterion | |
|---|---|---|---|
| ok lines | 419 → 419 | at least old minus 2 | pass |
| pitch, median abs change | 0.005 st | at most 0.1 st | pass |
| pitch, max abs change | 0.24 st | at most 0.5 st | pass |
| resonance, mean change | -0.13% | within ±1% | pass |
| resonance, 95th percentile abs change | 1.8% | at most 2.5% | pass |

Largest single resonance change 3.6% (under half the 7.6% reliable-change threshold). As expected, pitch is nearly unchanged and the resonance mean is under 0.5%.

## LibriSpeech (reported only)

Against the new MFA labels (`crates/align/results/dev/`, `results/test/`): dev clean 93.5% of boundaries within 20 ms, vowel midpoint-in 98.9%; locked test speakers (scored once in this run) clean 91.9% / 98.1%, phone chain 79.7% / 94.0%. Not comparable with the earlier 87.4% / 98.3%: the reference changed too.

## What changed in the repository

New `align.bin` and `train_info.json`; result tables of `crates/align/results/dev` and `test`; parity goldens regenerated (`app/tests/fixtures/parity/`: `UPDATE_GOLDEN=1 cargo test --release --test app_cues`, `app/scripts/update-parity.sh`); `train/fetch_data.sh` fetches the labels from release `mfa-labels-v1` and checks their sha256; credits in `ATTRIBUTION.md`, `DATA_LICENCES.md`, `assets-inventory.md` and the site's notices. `eval_human/FROZEN.json` still names the earlier model, as the record of the 12-12 pre-registration; a new human-label scoring needs a new pre-registration.

## Limits

One training run: part of the gain may be run-to-run variation and the longer training, not the labels. 16 TIMIT speakers. B2 and C are dev data used before. The confidence analysis and the speed bench in `crates/align/README.md` were not re-run (same architecture and size).
