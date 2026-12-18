# Pre-registration: align.bin retrained on our own MFA labels (plan M7 item 7, 2026-12-18)

Written and committed before the labels were made, before the retrained model existed, and before any of the sets below was scored with it. Owner, 2026-12-18: "Do the aligner label now too."

## Why

`align.bin` was trained on frame labels from a third-party MFA label set that states no licence (`docs/assets-inventory.md`, open item 1). We make the same kind of labels ourselves with Montreal Forced Aligner, publish them with credit, retrain with the unchanged training code, and ship only if the retrained model is as good as the shipped one on the checks below.

## Licences (primary sources, read 2026-12-18)

- Montreal Forced Aligner: MIT, "Copyright (c) 2016 Montreal Corpus Tools" (`LICENSE` of https://github.com/MontrealCorpusTools/Montreal-Forced-Aligner). Package `montreal-forced-aligner` 3.4.5 with kalpy 0.10.6 (conda-forge), the versions `eval-human.yml` already uses.
- Acoustic model `english_us_arpa` v3.0.0: CC BY 4.0 (`acoustic/english/us_arpa/v3.0.0/LICENSE` of https://github.com/MontrealCorpusTools/mfa-models is the CC BY 4.0 legal code; the model page https://mfa-models.readthedocs.io, "English (US) ARPA acoustic model v3.0.0", says "License: CC BY 4.0"). Credit: McAuliffe and Sonderegger (2024). Release asset `acoustic-english_us_arpa-v3.0.0/english_us_arpa.zip`, sha256 `d35ce271ded357d833d2f4b8d1041dc3748b9538567ba13f2c697f4e4126711b`; its `meta.json`: GMM-HMM, trained 2024-02-10 on LibriSpeech (982 h, 2,484 speakers, 292,367 utterances).
- Dictionary `english_us_arpa` v3.0.0: CC BY 4.0 (`dictionary/english/us_arpa/v3.0.0/LICENSE` and `README.md` of the same repository: "License: CC BY 4.0", 199,858 words, ARPA phones). Release asset `dictionary-english_us_arpa-v3.0.0/english_us_arpa.dict`, sha256 `e8c6c7b036ae2b7c78d2768b8dc6b1f9359175b842956d00b48c53c9c332e6b0`.
- LibriSpeech (audio and transcripts): CC BY 4.0 (https://www.openslr.org/12/).
- So the labels are CC BY 4.0 material derived from CC BY 4.0 inputs with an MIT tool: publishable with credit to LibriSpeech and the MFA models and a statement of changes. The labels are not distributed with the app; the trained weights are.

## What the shipped model used, and how labels enter training

- Subsets: LibriSpeech **train-clean-100** (training; the old table had 28,538 of its 28,539 utterances), **dev-clean** (2,703) and **test-clean** (2,620). `train/fetch_data.sh` fetched one table per subset as `ref/train100.parquet`, `ref/dev.parquet`, `ref/test.parquet`; columns `identifier, duration, phones, start, end` (ARPAbet without stress, upper case, `[SIL]`, `[UNK]`; intervals tile the utterance).
- Training (`train.py` → `data.Corpus`): every train-clean-100 utterance in the table that is at least 4 s long (27,268 in the old table); the class of each 10 ms frame is the interval at that time (`[SIL]`, `[UNK]` → class 0). The codec pool (`prep_pools.py codec`) indexes the same corpus, so it is rebuilt from the new table.
- Evaluation: the M0 dev speakers (48 utterances of `data/eval_utterances_m0.json`) chose the width, the decoder's alpha and d and the penalties; the 80 M0 test utterances were the locked LibriSpeech test, scored once (run 48915156302). Both use the tables as reference. The human-label evaluation (`eval_human/`) does not use them.
- Shipped configuration (`crates/align/README.md`): width 256, dilations 1,2,4,8,16, batch 24, 45 minutes on the 2-core runner, seed 0, 4000 codec segments; decoder strict `alpha=0.5 d=4`, robust `skip=16 rep=12 garb=2.0 enter=12` (`results/dev/*_params.txt`, `src/decode.rs`).

## The change

`.github/workflows/mfa-labels.yml`:
1. MFA over the three subsets, one folder per LibriSpeech speaker (MFA's default speaker adaptation), transcript in lower case:
   `mfa align CORPUS english_us_arpa.dict english_us_arpa.zip OUT -j 4 --clean --use_mp --output_format long_textgrid --beam 10 --retry_beam 40`
   (train-clean-100 in 8 speaker shards). `train/mfa_labels.py` converts the TextGrids to the same table format and writes `PROVENANCE.json` (versions, sha256 of model and dictionary, command, counts, utterances MFA could not align).
2. Retrain with the shipped configuration and the unchanged `train.py`. One run; no seed or duration search. A rerun is allowed only for an infrastructure failure before the human-label score is printed.
3. **The decoder parameters stay as deployed** (no dev search): only the weights change, so the app, the pipeline and the passage limits stay as they are. The dev evaluation is reported, not used to select anything.
4. The locked LibriSpeech test utterances are scored once with the new model against the new test labels (reported, no criterion: the reference changed too, so the numbers are not comparable with the README's).

## Criteria (all must pass to ship)

**A. Human-labelled timings** (locked TIMIT sample and Hillenbrand 1995, `eval_human/`, scorer unchanged: `freeze.py --check` with only `align.bin` exempt; MFA reference as in `eval-human.yml`; scored once). The previous result (run 48948644880): primary 94.3% [93.4, 95.3].
- A1 PRIMARY, as before: **slot midpoint-in**, clean TIMIT, deployed strict graph, against the human labels = share of slot-matched reference vowels whose aligned vowel midpoint lies inside the reference vowel, pooled over slots (definition in `eval_human/PREREGISTRATION.md`). Pass: **at least 93.3%** (no more than 1.0 point below 94.3).
- A2 paired against the stored per-utterance counts of the 2026-12-12 run (`eval_human/results/results.json`, strict vs human, clean TIMIT): new minus old, speaker-cluster bootstrap (10,000 resamples, numpy `default_rng([20261218, crc32('timit/clean/paired')])`, percentile 95% interval). Internal boundaries within 20 ms: lower bound at least **-3.0 points**. Label-matched midpoint-in: lower bound at least **-2.0 points**. (The stored counts have no slot fields, so A1 is compared unpaired.)
- A3 Hillenbrand clean slot midpoint-in (pooled): at least **98.0%** (was 100.0).
- A4 TIMIT phone chain slot midpoint-in: at least **89.2%** (was 91.2).

**B. Passage gate** (robust decoder; the app's limits: words found at least 80%, garbage at most 25%; `bench/passages/aligntest.py` and `realalign.py`, the same sets as `docs/research/extra-passages.md` and `passage-shift-results.md`; old and new model in the same job):
- B1 synthetic readings (espeak-ng, voices en-us+m3, en-us+f3, en-gb+m1, en-gb+f2, 160 words a minute) of the six texts (Rainbow, Stella, both North Wind wordings, Bakery, Storm), each aligned to all six graphs: every right-text reading passes (was 24/24), **no** wrong-text reading passes (was 0/120).
- B2 VCTK 0.92 dev speakers' real readings joined into one take (rainbow_app, rainbow_rest, stella to their own text; each to a wrong passage): per text, right-text passes at least the old model's count in the same run minus 1 (was 104/104, 105/105, 105/105); **no** wrong-passage take passes (was 0/314).
- B3 After the workflow, on the dev box: pull main, rebuild every passage graph the app ships at that time, and repeat B1 (synthetic) with the new model for all of them, including passages added after this file. Same rule: all right pass, no wrong passes.

**C. End-to-end resonance and pitch on the dev bench**: `vocalotl-cues --scale-method 2` built with the old and with the new model over the VCTK dev passage manifest (`bench/passages/extract_vctk_texts.py`: 105 dev speakers x 4 texts, 3,362 utterances), speaker lines, both ok:
- ok lines: new at least old minus 2.
- pitch (`f0g_median_st_re100`, lines with at least 200 voiced frames): median |new - old| at most **0.1 st**, max at most **0.5 st**.
- resonance (ln `scale`): |mean(new - old)| at most **0.01** (1%) and 95th percentile of |new - old| at most **0.025** (2.5%, a third of the 7.6% reliable-change threshold).

**Decision.** All of A, B and C pass: ship the new `align.bin` and the labels (release `mfa-labels-v1`), regenerate fixtures that embed aligner output, update the inventory and notices, and remove every use of the old label set. Any criterion fails: do not ship; report the numbers; the old model stays and the open item stays open.

## Expectations (before anything is run)

- Labels: more than 99.9% of utterances aligned; intervals differ from the old table by a few frames (MFA 3 with the 2024 model versus an unknown older MFA), not systematically.
- A1: 94.3% (range 93.0-95.5); A2: boundaries within 20 ms change by -1 to +2 points (the new model's MFA agrees better with the human boundaries than the 10 ms grid of the old table, `eval_human/RESULTS.md`); A3 99-100%; A4 90-92%.
- B: same pass counts as the old model. C: pitch nearly unchanged (median under 0.02 st; pitch depends on alignment only through which frames are speech), resonance mean shift under 0.5%.

## Limits

One training run, one seed: some of any difference is run-to-run noise, which this design does not separate. The 2026-12-12 human-label caveats hold (16 TIMIT speakers, wide intervals). LibriSpeech dev and test were in the MFA model's training data. B2 and C are dev data used before (passage research), not locked sets.
