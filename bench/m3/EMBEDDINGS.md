# Speaker embeddings for the M3 challenger

Frozen speaker embeddings, one per speaker, for the challenger of `bench/PREREGISTRATION_M3_DRAFT.md` section 3 (plan 113-117, 162). Extraction code: `embed.py`; workflow: `.github/workflows/extract-embeddings.yml`; loader: `data.load_embeddings`.

## Model and pins
- Model: `speechbrain/spkrec-ecapa-voxceleb` (ECAPA-TDNN, trained on VoxCeleb 1+2, 192-dimensional embeddings, 16 kHz mono input).
- **Revision: `0f99f2d0ebe89ac095bcc5903c4dd8f72b367286`** (Hugging Face commit of 2025-02-18; `MODEL_REVISION` in `embed.py`). `embedding_model.ckpt` sha256 `0575cb64845e6b9a10db9bcb74d5ac32b326b8dc90352671d345e2ee3d0126a2`.
- Software (`requirements-embed.txt`): speechbrain 1.0.3, torch 2.6.0+cpu, torchaudio 2.6.0+cpu, huggingface_hub 0.27.1, numpy 2.5.5, requests 2.34.2. Python 3.12 on the runner (3.13 locally). CPU only.
- **Licence: Apache-2.0** (licence field of the model card at the pinned revision; SpeechBrain is Apache-2.0 too). Caveat: the card says the model was trained on VoxCeleb 1+2 training data, which has its own terms (annotations CC BY-SA 4.0, audio from YouTube). The model card does not restate them; this was not checked further. We use the released weights, not VoxCeleb audio.

## Procedure (fixed before any scoring)
1. The corpus adapters (`crates/pipeline/adapters/`) write `work/manifest.tsv` and 16-bit WAV files at the source rate.
2. Per speaker, the utterances are ordered by sha256 of the utterance id (ties by id), never by audio quality. The first N readable ones are used (N = 20 by default, `--max-utts`). An unreadable utterance or one shorter than 1 s is skipped and the next in order takes its place; `n_utts` is the number actually used.
3. Each utterance is mixed to mono, resampled to 16 kHz, cut to its first 30 s, and embedded (no extra normalisation beyond the model's own). The vector is L2-normalised.
4. The speaker embedding is the mean of those unit vectors (not normalised again). Values are rounded to 5 decimals.

## Output
`<corpus>.embeddings.<version>.jsonl` (merged from shards), one line per speaker, sorted by speaker:
`{"corpus": ..., "speaker": ..., "n_utts": ..., "embedding": [192 floats]}`. The shard file also has `<name>.meta.json` (versions, counts, no speaker ids). No audio, transcript, metadata or raw client id.
- `speaker` is the manifest speaker, copied verbatim. It is the key of the cue tables: LibriSpeech and VCTK ids as in the corpus, Common Voice the first 16 hex digits of sha256(client_id) made by the adapter. `data.load_embeddings` joins on `(corpus, speaker)`.
- Common Voice per-speaker values stay private: the workflow uploads them as assets of release `emb-v1` of `vocalotl/vocalotl-data` (needs `DATA_REPO_TOKEN`), not as an artifact. LibriSpeech and VCTK are public artifacts `emb-<corpus>-<subset>-<k>of<n>`; so are EARS (subset `rainbow`, Rainbow files only) and SAA (subset `all`, frozen list `bench/m3/saa_frozen_list.json`). PTMV (subset `all`, descriptive only) is private: assets `emb-ptmv-all-<k>of<n>.jsonl` of release `ext-ptmv` (same routing as its cues), never an artifact. The adapters are those of `extract-cues.yml`; EARS has at most 24 Rainbow files per speaker, so `max_utts` 20 takes the 20 smallest by hash.
- Merged files go in `data/embeddings/` (or any folder passed as `emb_dir`). Do not commit the Common Voice one.

## Use
`data.load_embeddings(version)` calls `load_rows` first (dev folds only, excluded speakers dropped, locked fold only with `locked=True`, `M3_LOCKED_OK=1` and a matching `FROZEN.json`) and then looks up embeddings only for the speakers it allowed. It returns `(rows, missing)`; rows carry `_embedding`.
The embedding extractor has no labels and no split knowledge; extracting locked-fold speakers is allowed, reading them is guarded in the loader.

## Run
`gh workflow run extract-embeddings.yml -f corpus=librispeech -f subset=dev-clean -f shard=0 -f shards=8 -f limit_speakers=2` (inputs as `extract-cues.yml`, plus `max_utts`). Locally: `python3 -I bench/m3/embed.py --manifest work/manifest.tsv --out out/emb.jsonl`.

## Local timing (4 cores, CPU)
Model load 2.7 s after download (about 85 MB). 24 utterances of 6 s took 11.5 s, about 0.48 s per 6 s utterance (roughly 0.08 s per second of audio). Per speaker at N = 20: Common Voice (clips about 5 s) about 8 s; LibriSpeech (about 12 s) about 16-20 s; VCTK (about 3 s) about 5 s. Add the adapter time, which dominates for download-bound shards.
