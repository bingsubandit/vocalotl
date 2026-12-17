# Per-speaker cue tables (v1)

Cue extraction with `vocalotl-cues` (`crates/pipeline/README.md`; schema `vocalotl-cues/1`), one JSON line per speaker (all of the speaker's utterances pooled).
Produced on GitHub Actions (`.github/workflows/extract-cues.yml`, LibriSpeech from the Hugging Face parquet shards, VCTK from the datashare zip) on 2026-12-12.

**Pipeline commit.** The Rust extraction code (`crates/pipeline/src`, `crates/dsp`, `crates/align`, model embedded) is byte-identical in the three commits the runs used
(`868bbfdb`, `a5d4565f`, `db7b205a`, the `git` field of each line; between them only adapters, workflow files and align training scripts changed). The data
splits are `data/splits/m3_speakers.json` (committed before these tables existed in the repository and before any distribution analysis).

## Files

| file | content | where |
|---|---|---|
| `librispeech.speakers.v1.jsonl`, `vctk.speakers.v1.jsonl` | speaker lines (cues, quality, `meta`) | this folder |
| `*.stats.v1.json` | counts, hours, failures by reason, pipeline versions, sha256 of both tables | this folder |
| `*.utterances.v1.jsonl.gz` (157 MB, 20 MB) | per-utterance lines | release `cues-v1` of this repository (workflow `cues-release.yml` rebuilds it from the run artifacts and checks the sha256 of the speaker tables against the committed ones) |

`meta.sex` is the corpus label (never used by a measurement), `meta.sex_src` its source: LibriSpeech `SPEAKERS.TXT` (assigned by the corpus authors, not self-reported; 1.5% disagree
with the LibriTTS-P listeners), VCTK `speaker-info.txt`. LibriSpeech lines also carry `libritts_p_sum` (sum of the three annotators' femininity scores, slightly/plain/very = 1/2/3; absent = empty)
and `libritts_p_majority` (F, M, tie, none = speaker not annotated): an extra column, no relabelling (`docs/research/datasets.md`, label audit).

## Counts

| corpus | speakers (ok / failed) | speakers F / M | utterances ok / all | hours (ok) | failures |
|---|---|---|---|---|---|
| LibriSpeech train-clean-360, train-other-500, dev-clean, dev-other, test-clean, test-other (not train-clean-100) | 2233 / 0 | 1076 / 1157 | 263098 / 263828 | 881.2 | utterance: no transcript word in the dictionary: 32; utterance: no vowel token long enough for the formant tracker: 698 |
| VCTK 0.92 mic1 | 109 / 0 | 63 / 46 | 40471 / 44283 | 38.5 | utterance: no vowel token long enough for the formant tracker: 3812 |

Speaker failure rate 0% in both corpora (stop limit was 5%). Every utterance failure is a single utterance (a speaker line is still produced from the rest). VCTK p315 has no text in the corpus
(a known issue), so it has no row; its entry in the split file stays (dev fold 2) and is simply empty. All speaker ids of the split file are in the tables, except p315.

## Licences

- LibriSpeech: CC BY 4.0 (OpenSLR 12). VCTK 0.92: CC BY 4.0 (Edinburgh DataShare 10283/3443). LibriTTS-P annotation columns: CC BY 4.0 (github.com/line/LibriTTS-P). The tables contain derived numbers
  only (no audio, no transcripts, no speaker names; `SPEAKERS.TXT` names are not carried).

## Common Voice

Not in these tables yet. Status and the fetch/quota rules: `crates/pipeline/README.md`, section Common Voice. Quota note: the MDC daily limit is 7 downloads a day; the 429 response said
`retry-after: 57774` s at 07:57 UTC on 2026-12-12, i.e. a reset at about 00:00 UTC (midnight UTC, not Pacific).

## v2 tables (decided 2026-12-12)

The F0 censoring of floor-locked frames (`crates/dsp/src/f0.rs`, `data/validation/README.md`, "F0 censoring at the tracker floor") changes the `f0_*` cues of almost every LibriSpeech speaker and a few VCTK ones, and adds `f0_creak_frac` and `f0_uncensored_frames`.
The v1 tables above are NOT recomputed. The full re-extraction becomes the **v2 tables**, batched with the Common Voice processing; **M3 fits on v2 only** (v1 F0 cues carry the floor-lock artefact).

## v2 tables (LibriSpeech, VCTK), produced 2026-12-13

`librispeech.speakers.v2.jsonl`, `vctk.speakers.v2.jsonl`, `*.stats.v2.json` (same layout and merge as v1; per-utterance tables: release `cues-v2`, built by `cues-release.yml`).
Same speakers and counts as v1 (LibriSpeech 2233, VCTK 109, 0 speaker failures); the changes are the F0 cues (censoring at the tracker floor, `f0_creak_frac`, `f0_uncensored_frames`).
LibriSpeech: one pipeline commit (06825bb). VCTK: shards 0-3, 5, 7 of 8 ran at 06825bb; the six shards re-run after timeouts (4of16, 6of16, 12/14/28/30of32, same speakers as 4of8 and 6of8) ran at f9b7bea and bdfe977, after
the F0 gating and hum columns (`f0g_*`, `hum_*`) were added to the pipeline; those shards carry the extra columns and the same values in every older column (`f0_*` unchanged by design). The v2.1 tables supersede this
(all corpora, one commit, new columns, R3 for Common Voice).

## v2.1 (all corpora, speech-gated F0 and hum columns, R3 drop list applied)

Extracted with `extract-cues.yml` (`drop_clients=true` for Common Voice), merged by `cues-release.yml` run 49459107246 (version `v21`, `drop=true`); per-utterance tables are in the release `cues-v21` (from v3 on, Common Voice per-utterance tables go only to the private release `cv-cues` of vocalotl-data, because their lines carry clip ids). Pipeline git shas are in each stats file (`pipeline_versions`: `c71996c` LibriSpeech, `17035e8`/`7b60cfa`/`b73a799`/`c71996c` VCTK, `17035e8`/`fdeb0c5`/`c71996c` Common Voice; later shas change only adapters and workflows, not the Rust crates).

**v3** (method 2, fuse resonance): extracted with `extract-cues.yml` (`scale_method=2`; Common Voice `drop_clients=true`), 150 shards dispatched 2026-12-15 at `edfae70`, merged by `cues-release.yml` run 49731735852 (`drop=true`). VCTK shard 20/32 failed three times on download and was re-extracted at `d19b667`: that code is byte-identical in output except CPPS dB values (at most about 1e-15 relative, `docs/research/pipeline-perf.md`); the shas are in `vctk.stats.v3.json`. Committed: LibriSpeech and VCTK speaker tables and all three stats files. The Common Voice v3 speaker table is held back pending the owner's decision on per-speaker hum fields. LibriSpeech and VCTK per-utterance tables: release `cues-v3`.

| corpus | speakers (failed) | utterances ok / total | speaker hours |
|---|---|---|---|
| LibriSpeech | 2233 (0) | 263,098 / 263,828 | 881.2 |
| VCTK | 109 (0) | 40,471 / 44,283 | 38.5 |
| Common Voice 26.0 (9 MDC Curators subsets, CC0) | 6439 (0) | 441,092 / 454,476 | 583.6 |

Common Voice failures by reason: no vowel token long enough 13,330; no transcript word in dictionary 45; audio too short for the transcript 9. At most 350 clips per speaker (clips with the smallest sha256 of the file name); speakers under 60 s of speech after conversion are dropped. `dropped_r3` is 0 in the merge because the adapter already removed the R3 list (`drop_clients=true`): `cv-r3` counted 14,871 clients, 573 dropped (label changes within a subset), 14,298 kept before the 60 s rule, the cap and dedupe by client_id; the merge found no listed speaker left. The speaker ids are the first 16 hex of sha256(client_id).

Common Voice splits: `data/splits/rosters_commonvoice.tsv` (ids and self-reported labels only) and `data/splits/m3_speakers_commonvoice_base.json` (committed before any cue distribution of Common Voice was looked at). Base counts: F test 229, folds 260/260/259/259/259; M test 737, folds 836/835/835/835/835. Duplicate-voice groups and exclusions come later from `cv-validate.yml` on dev speakers and are proposals until approved.

## Common Voice privacy rule (from v3)

Public artifacts, logs and releases of this repository never hold Common Voice clip ids, per-clip tokens or per-speaker hum values.
- `extract-cues.yml` (corpus `commonvoice`) uploads the shard JSONL and its one-line summary to the private release `cv-shards` of `vocalotl/vocalotl-data` as `cues-commonvoice-<subset>-<k>of<n>[-m2].r<run id>.jsonl` (the run id keeps re-runs apart; `collect.py --cv` takes the newest per name inside `--since`/`--until`, by upload time, like the artifacts). No artifact, and no per-speaker table in the log.
- `cues-release.yml` collects LibriSpeech/VCTK from artifacts and Common Voice from `cv-shards` (`DATA_REPO_TOKEN`), merges, and sends `commonvoice.utterances.<v>.jsonl.gz` and the full `commonvoice.speakers.<v>.jsonl` (with hum fields) only to the private release `cv-cues`.
- The public artifact `cues-tables-<v>` carries `commonvoice.speakers.<v>.public.jsonl` (made by `merge.py`, `strip_hum`): the same lines without every key that has `hum` as an underscore-separated part, at any depth (`cues.f0g_hum_frac`, `cues.hum_found_frac`, `cues.hum_level_db`, `cues.hum_mains_hz`, `dsp.hum`, `dsp.f0.hum_frac`, `dsp.f0_variants.*.hum_frac`). LibriSpeech and VCTK tables are unchanged.
- Committed Common Voice speaker tables (owner approved 2026-12-17): `commonvoice.speakers.v21.public.jsonl` and `commonvoice.speakers.v3.public.jsonl`, the full tables with the 9 hum keys removed by `strip_hum` (6,439 speaker lines each, aggregates only: no clip ids, paths or per-clip tokens; `speaker` is the hashed client id). sha256: v3 `f1fb60b677b576b67f17cab66808718640b6b380c1c67574d730a08bcef87073`, v21 `8ac69557d24fcae8262f318dc647555c8d8849f5a7fb874da62c9b76f987553b`. The sha256 in `commonvoice.stats.<v>.json` are those of the private full tables. The old `commonvoice.speakers.v21.jsonl` (with hum fields) was removed from the tree but stays in git history (history is not rewritten).
- `bench/m3` dev code reads the full tables: point `--cues DIR` at a private folder holding `commonvoice.speakers.<v>.jsonl`; the committed `.public` files lack the hum cues and are not read by it.

Tests (offline): `python3 -I data/cues/test_cues.py`.
