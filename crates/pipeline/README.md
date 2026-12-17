# crates/pipeline: batch cue extraction (M2)

`vocalotl-cues` turns a recording and its transcript into the cue vector of the gender model (`docs/plan.md` section 2), with
exactly the app's code: the aligner (`crates/align`, model embedded) and the measurement core (`crates/dsp`). One JSON line per
utterance and one per speaker (all of the speaker's utterances pooled). A file that fails (unreadable, empty or unknown
transcript, too short, no alignment, no usable vowel) gets a line with `"status":"failed"` and a `reason`; it never stops the batch.

## Use

```
cargo build --release                       # in crates/pipeline
curl -O https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict
target/release/vocalotl-cues --manifest M.tsv --cmudict cmudict.dict --out OUT.jsonl [--threads N] [--boot 100] [--seed 1]
target/release/vocalotl-cues --audio a.wav --text "any English text" --cmudict cmudict.dict      # one file, JSON on stdout
python3 -I tools/summarize.py OUT.jsonl      # table per speaker and failure reasons
```

Manifest (UTF-8 TSV, paths relative to the manifest): `corpus  speaker  utt  wav  transcript  [key=value;key=value]` (the last column
is passed through as `meta`, e.g. `sex=F`; it is never used in a measurement). WAV in any rate (resampled to 16 kHz with the dsp
resampler), PCM or float, any channel count (mixed to mono). Output order and content are deterministic (same bytes for any `--threads`).

## Alignment of arbitrary text

The transcript is split into words (letters and inner apostrophes), each word gets all its CMUdict pronunciations
(`cmudict.dict`, stress removed), and the word graph goes to the aligner. All words known: strict forced alignment (the benchmarked mode).
A word not in CMUdict is left out of the graph and counted (`n_oov`) and that utterance uses the robust graph (skip, repeat, garbage), so the
audio of the unknown word becomes garbage and does not distort its neighbours' phones (`align_mode`). No G2P fallback.

## Output (schema `vocalotl-cues/1`)

Line keys: `kind` (`utterance`|`speaker`), `corpus`, `speaker`, `utt`, `meta`, `version` (`schema`, `pipeline`, `align`, `dsp`, `git`, `scale_method`),
`status`, then `reason` (failed) or `cues`, `quality`, `dsp` (the dsp crate's whole JSON, so the weight measures and anything added
to it pass through untouched; the v1 model does not use them).
`cues`: `f0_median_hz`, `f0_median_st_re100`, `f0_p90_st_re100`, `f0_sd_st`, `f0_voiced_frac`; `scale` (s), `scale_ci95` (inflated), `scale_ceiling_hz`; with `--scale-method 2` also `criterion` and `scale_m0avg` (`--scale-method 1|2`, default 1 = m0avg, 2 = fuse, `docs/method-v2.md`; `scale_m0avg` is absent when fuse fell back to m0avg; the speaker line fits fuse once on all the speaker's tokens);
`f2_norm_median`, `f2_norm_by_vowel` (`{AA:{n,median}}`); `s_peak_hz_median`, `s_cog_hz_median`, `s_n_tokens`, `s_peak_edge_frac`;
`vowel_dispersion`, `vowel_hull_area`, `vowel_n_categories`. Numbers that cannot be computed are `null`.
`quality`: `duration_s`, `speech_s`, `native_rate`, `n_vowel_tokens` (tokens the scale used), `n_vowel_intervals`, `n_s_intervals`, `n_words_text`,
`n_words_graph`, `n_words_found`, `n_oov`, `align_mode`, `phone_conf_mean`, `vowel_conf_mean`, `vowel_conf_p10`, `word_conf_median`, `garbage_frac`,
`snr_db` (null without 0.1 s of aligned silence), `clip_frac` (share of samples at full scale, native rate), `peak_abs`.
A speaker line's `dsp` block covers the pooled recording (utterances joined by 0.5 s of silence): its `duration_s` includes the gaps, `quality.duration_s` does not.

## Cue definitions (code: `crates/dsp/src/cues.rs`, tests there)

- **Normalised F2**: per vowel token the median over frames of `ln F2 - ln mu_2(v)`, F2 from the dsp tracker at the ceiling of largest weight in the scale
  estimate, `mu` the shipped ARPA norms. Per vowel: median over tokens; plus the median over all tokens. Not divided by `s`.
- **/s/ spectral peak**: aligner /s/ intervals; the middle 50% is cut into 20 ms Hann frames (10 ms hop), power spectra averaged, peak = largest bin in
  **3 to 7 kHz** (parabolic interpolation). Intervals under 40 ms are dropped (no full window in the middle). Per utterance or speaker: median of the tokens.
  Band: below 3 kHz voicing and formant leakage; the upper edge 7 kHz is under the 8 kHz Nyquist of the 16 kHz aligner/browser rate and under the cut-off of wideband
  phone paths; the same band is used for every corpus (48 kHz VCTK is resampled to 16 kHz first), so the cue is the same everywhere. Women's /s/ often peaks above 7 kHz
  (Fuchs & Toda 2010; Jongman et al. 2000), so the peak is then at the band edge; `s_peak_edge_frac` says how often, and the centre of gravity in the same band
  (`s_cog_hz_median`) is reported as the cue that does not saturate. Not usable below 15 kHz sampling rate (returns null). Spectral peak and CoG are the standard /s/ measures (Jongman et al. 2000;
  Fuchs & Toda 2010); the citations are from memory, the full texts were not re-read.
- **Vowel-space spread**: category medians (at least 3 tokens each) of (ln F1, ln F2) of the ARPA vowels; dispersion = RMS distance of the medians from their centroid;
  convex-hull area reported too. In log space, so the speaker's size scale cancels. Dispersion over all categories is the primary measure (not a corner-vowel triangle: the close
  vowels are the least reliable tokens, `crates/dsp/README.md`); after Bradlow et al. 1996 (dispersion) and Neel 2008, Sandoval et al. 2013 (area vs dispersion), cited from memory.
- **Quality**: SNR from the aligner's silence segments (noise power) and phone segments (signal power minus noise power); clipping = share of samples at |x| >= 0.999.

## Corpora (adapters in `adapters/`)

`adapters/<corpus>.py --subset S --shard I --shards N [--limit-speakers K] --work DIR [--root LOCAL_COPY]` writes `DIR/manifest.tsv` and `DIR/wav/`; needs ffmpeg.
Speakers are split over shards (LibriSpeech: speaker id mod shards; VCTK: sorted id index mod shards). LibriSpeech streams the subset tarball (OpenSLR) and keeps only the shard's speakers; VCTK 0.92 reads single members of the
11.7 GB zip with HTTP range requests. New corpus: copy an adapter (a page), use `common.pick_speakers` and `Manifest.add`, add the name to the workflow choices.
Workflow: `.github/workflows/extract-cues.yml` (inputs: corpus (librispeech, vctk, commonvoice, ears, saa, ptmv), subset, shard, shards, limit_speakers, sessions, session_set); artifact `cues-<corpus>-<subset>-<k>of<n>` holds the JSONL and `summary.txt`.
Licences and splits are the researcher's call (M2); this crate chooses none.

## External M3 test sets (EARS, Speech Accent Archive, PTMV)

Adapters `adapters/ears.py`, `adapters/saa.py`, `adapters/ptmv.py`; facts, hosts, licences and data problems: `docs/research/m3-external-sets.md`; scoring rules: decision 7 at the end of `bench/PREREGISTRATION_M3_DRAFT.md`. Workflow corpus choices `ears`, `saa`, `ptmv`; the artifact name carries `-m2` when `scale_method=2`. Tests (synthetic fixtures, no network): `python3 -I adapters/test_external.py`.

- **EARS** (CC BY-NC 4.0; `--subset rainbow`). Only `pXXX/rainbow_NN_<style>.wav` (NN 01 to 08; regular, highpitch, lowpitch, fast, slow, loud, whisper; 56 files per speaker) are read, with range requests (`common.RangeFile`) from the speaker's release zip (0.6 to 0.8 GB; the 69 GB total is never held). Speakers: the 107 ids of `speaker_statistics.json`, sorted, index mod shards. `speaker_statistics.json` and `transcripts.json` come from a pinned commit of facebookresearch/ears_dataset and are sha256-checked. Meta: `sex` F or M (female, male), `report=yes`; the 4 others keep `gender_ears=<label>` with `sex=O`, `report=no` (not reported, n under 5); `style`, `part`, `age` (the corpus band). Files are 48 kHz 32-bit WAV, converted to 16-bit mono at their own rate. The release URL redirects to a signed URL: a zip is reopened on a read error. Output goes to a normal artifact.
- **Speech Accent Archive** (CC BY-NC-SA 4.0; `--subset all`). FLAC copy on OSF (osf.io/e2j5y, about 3,000 files, 3.46 GB, one "Please call Stella" reading each). The adapter reads only the **frozen speaker list**, `bench/m3/saa_frozen_list.json`, which the lead builds and commits before any extraction: `python3 -I tools/saa_frozen_list.py --fetch --out ../../bench/m3/saa_frozen_list.json` (reads `speaker_information.xlsx` and the OSF file listing; no audio) and prints only the rule counts. Rule: age 18 or more, metadata row and audio file both present (exact `<speech_sample stem>.flac`; misspelt names and rows without audio are dropped and counted, never repaired), gender female or male. The list holds hashed ids (16 hex digits of sha256 of `saa:` plus the file stem), sex, age band, native language and `l1_english`, the rule counts and the sha256 of the spreadsheet. The adapter fails if a listed id has no audio. The native sample rate of each FLAC is read from its header and only the counts per rate are printed. Output goes to a normal artifact. On the 2026-12-16 data the rule keeps 2,971 of 3,031 rows (1,514 F, 1,457 M, 653 English L1).
- **PTMV** (CC BY-NC-ND 3.0 US; `--subset all`). One zip (187 MB) from `conservancy.umn.edu/server/api/core/bitstreams/<id>/content`, MD5-checked (e92b31a1c5ff8e901b71d4678030a7c3); the identity text and the sentence texts come from the `ReadMe.rtf.txt` bitstream (sha256 pinned). The terms ask users to draw no conclusions about the people, so: the output goes **only to release `ext-ptmv` of the private repo `vocalotl/vocalotl-data`** (`DATA_REPO_TOKEN`; no artifact, the log shows one aggregate line), only aggregates may become public, no per-speaker value is logged, ids are hashed, and no audio is shared or resynthesised. Grouping rule (`identity_group`, also in the adapter docstring): "non-binary" iff the self-described identity text (NFKC, casefolded, dashes mapped to `-`, whitespace collapsed) contains `non-binary`, `non binary` or `nonbinary`, otherwise "other"; groups are all 20 and non-binary (7 expected) versus the other 13. Meta: `group`, `kind` (sentence|rainbow), `sex=?`. Used: `sent01..27` and the Rainbow file; CAPE-V is not (5 files for 6 sentences, no reliable transcript).
- TODO: cross-set duplicate check (speaker embeddings, else metadata) of EARS, SAA and PTMV against LibriSpeech, VCTK and Common Voice (`docs/research/datasets.md`, overlap table); out of scope here.

## Check

`cargo test --release` (unit tests in `crates/dsp/src/cues.rs`, failure and determinism tests in `tests/batch.rs`).

## Local proof run (LibriSpeech dev-clean, shard 0 of 8, first 5 speakers; 308 utterances, 40.1 min)

Speaker lines: `results/librispeech_dev-clean_5speakers.speakers.jsonl`. `python3 -I tools/summarize.py` prints (F0 in Hz and semitones re 100 Hz, F2n = normalised F2 in ln units, disp/hull = vowel space, s-peak/s-cog in Hz):

```
305/308 utterances ok
speaker sex  utts  vowels  F0med  F0p90st  s      CI95            F2n    disp  hull   s-peak  s-cog  edge  SNR   conf
   1272   M    72     493    117    7.71 0.888 [0.878,0.901] -0.104 0.361 0.381   6219   5633  0.07  26.9 0.51
   2078   M    51     626    152   13.38 1.010 [0.991,1.026]  0.031 0.349 0.368   4413   4844  0.04  21.0 0.65
   3000   M    47     555    104    9.01 0.902 [0.889,0.975] -0.058 0.413 0.522   4847   5055  0.01  32.2 0.60
   5338   F    59     597    201   17.23 1.099 [1.082,1.117]  0.075 0.407 0.475   6458   6071  0.16  30.3 0.57
   6345   F    76     591    213   17.74 1.141 [1.125,1.156]  0.117 0.330 0.332   6461   6103  0.05  31.9 0.59
FAILED utterance: no vowel token long enough for the formant tracker x3
```

The three failures are utterances with no vowel token of at least 80 ms. Sex in the table is the corpus label (not used by any measurement): the 3 M speakers have s 0.89 to 1.01 and F0 104 to 152 Hz, the 2 F speakers s 1.10 and 1.14 and F0 201 and 213 Hz.

Speed (4-core dev box, release build): 1.8 s per minute of audio on one thread (80 utterances, 9.3 min, utterance and speaker passes both included, 100 bootstrap draws each); 5 speakers on 4 threads: 34 s for 40.1 min = 0.85 s wall per minute of audio. Output is byte-identical for 1 and 4 threads. A LibriSpeech speaker is about 8 min, so one speaker costs about 15 s of one core.

## Common Voice (Mozilla Data Collective, version 26.0)

Adapter `adapters/commonvoice.py` (mock tests: `python3 -I adapters/test_commonvoice.py`), fetch `tools/mdc_fetch.py` + `.github/workflows/cv-fetch.yml`.
No full English release exists on the Data Collective, so nine "MDC Curators" subsets of Common Voice Scripted Speech 26.0 (CC0, validated clips only, each archive a
tar.gz of `train.tsv`, `dev.tsv`, `test.tsv` and `clips/*.mp3`) are used; slug = `common-voice-scripted-speech-26-0-<s>`, s = americ-079c33be (American, female only),
americ-34c3c133 (American, male only), britis-0fe481c3, south-9d6029b6 (South Asian), austra-c6a1c1a1, scotti-2e8071cc, irish-857fe3eb, malays-80cb1833, southe-d50b474b.

- **Two steps, MDC is touched once per dataset.** (1) `cv-fetch.yml` (input: slug; secrets `MDC_API_KEY`, `DATA_REPO_TOKEN`, each checked first with a plain
  "... not set" failure, neither ever printed) streams the one MDC download into parts of 2000 MiB, uploads each to the release tagged `<slug>` of the private repo
  `vocalotl/vocalotl-data` and deletes it (about 2 GiB of runner disk), then uploads `SHA256SUMS` (sha256 of every part and `ALL` = sha256 and size of the whole archive).
  A release without `SHA256SUMS` is incomplete. **Quota guard:** before any MDC call the job exits if the release already has a SHA256SUMS whose parts all exist; a
  per-slug concurrency group stops two parallel fetches of one slug. (2) `extract-cues.yml` with `corpus=commonvoice`, `datasets=<slug>`, any `shards` (hash of the speaker id mod
  shards) reads the archive from the release part by part (`gh release download`, each part verified against SHA256SUMS, read, deleted), never from MDC.
- **MDC limit: 7 downloads a day on the Free plan** (20 on Pro): HTTP 429 "Daily download limit reached". A first attempt that dispatched 56 sharded jobs, each downloading
  from MDC, spent the day's quota in seconds. A 429 fetch costs nothing; the reset time is not in the response body (the fetch now prints any retry/rate-limit headers).
  Fetch order: American female, American male, British, South Asian, Australian, Scottish, Irish on day 1; Malaysian and Southern American on day 2. To resume: dispatch cv-fetch for the
  slugs whose release is missing (a complete release is skipped without a download), then extract.
- **No Common Voice audio in artifacts, caches or the public repo.** Artifacts hold the cue JSONL only; the audio lives only in the private data repo (MDC terms).
- **Per-speaker cap (v2 tables): 350 clips** (`--cap-clips`, default), the clips with the smallest sha256 of the clip file name, never chosen by quality. Derivation: the mean Common
  Voice utterance is 5.15 s (188,742 utterances of the first run), so 350 clips are 30 min, the largest per-speaker speech in LibriSpeech and VCTK (99th percentile 30.2 and 28.7 min). The
  first, uncapped run had speakers with up to 4505 clips (7 h) pooled into one recording (median 32 clips, 104 of 2022 speakers above 350) and three shards were killed by the runner; a cap
  keeps the per-speaker precision comparable across corpora. The earlier `--clip-budget` rule (cap from a job budget) is off (default 0).
- **Speakers:** modal self-reported gender label; clients whose label changes between clips, undeclared and "do_not_wish_to_say" are dropped. At least 60 s of validated speech is
  checked after conversion on the real audio (`drop_short`; the archives carry no durations). `meta.sex` is F (female_feminine), M (male_masculine) or O (another self-described
  category, kept as `meta.gender_cv`); `meta.cv_split` is the archive's own speaker-disjoint split, `meta.dataset` the subset. Speaker id = first 16 hex digits of sha256(client_id).
  The same client in two subsets is kept once at merge time (the line with more usable utterances).

### Sessions (per-session pass, `--sessions`)

Supplies the data of `docs/research/prereg-pitch-sdc-alerts-DRAFT.md`: one record per recording session of each listed Common Voice speaker, with the app's own pitch estimator and the method-2 scale.

- **Session rule** = Amendment 6 of `bench/PREREGISTRATION_v3.md`: a speaker's clips sorted by the number N of `common_voice_<locale>_<N>.mp3`; a gap of more than 50,000 starts a new session (`adapters/sessions.py`; `adapters/test_sessions.py` checks it gives the same sessions as `split_sessions` of `bench/real/cv_m3b_test.py`, the code of the v3 draw).
- **Clips**: `adapters/commonvoice.py --sessions --speaker-list FILE` takes, per session, the first 12 + 8 spare clips in clip order (no hash order, no per-speaker cap, no 60 s rule) and writes `session=<index>;session_clips=<clips of the session in the tables>` in the manifest meta. `vocalotl-cues --sessions 12 --scale-method 2` processes a session's clips in clip-number order until 12 are usable (aligned and measured; unusable clips are counted and skipped) and pools them exactly like a speaker line (0.5 s gaps, one F0 track per pool, aligner speech gate, hum removal, F0 blank under 2 s of uncensored voice, one fuse fit on all tokens). Only `"kind":"session"` lines are written, no utterance lines.
- **Session line** = a speaker line (`cues`, `quality`, `dsp` as above; pitch = `cues.f0g_median_hz` and `f0g_median_st_re100`, scale = `cues.scale` with `scale_ci95`, `cues.scale_m0avg`) plus `session` (index in clip order), `n_clips` (usable clips pooled, at most 12), `complete` (n_clips = 12), `n_clips_table`, `n_clips_fetched`, `n_failed`, `voiced_s` (uncensored gated F0 seconds, the quantity of the 2 s rule), `native_rate_min`/`native_rate_max` (Hz of the decoded mp3 before resampling: a device-change proxy). `speaker` is the hashed id; no clip name or client id is written. A session with fewer than 12 usable clips is kept (`complete` false, `n_clips` says how many); the analysis drops it by rule. A session with no usable clip is a `failed` line with the same counts.
- **Lists**: `tools/cv_session_lists.py` builds `dev` (eligible speakers of folds 0-3) and `locked` (eligible fold 4 minus the speakers of `bench/real/m3b_test_list_v3_commonvoice.json`) from the private session table, which `commonvoice.py --sessions-table OUT --datasets SLUGS` writes from the archive tables only (no audio converted). Eligible = labelled F or M, not excluded, not on the R3 list, at least 2 sessions of at least 12 clips (the v3 draw rule). Lists hold hashed ids and the subset name; table, lists and outputs stay in release `cv-sessions` of the private data repo.
- **Files**: dev output `sessions_dev_<subset>_<k>of<n>.jsonl`, locked output `sessions_<subset>_<k>of<n>.locked.jsonl` (`<subset>` = the `datasets` slug without the `common-voice-scripted-speech-26-0-` prefix, so shards of different subsets never replace each other) (the `.locked.jsonl` suffix is for guards in later code); the two never share a file.
- **Workflow**: `extract-cues.yml` with `sessions=true` (default `false`, which leaves the usual extraction unchanged), `corpus=commonvoice`, `session_set=dev|locked`. It reads the list from release `cv-sessions`, forces `--scale-method 2`, uploads the JSONL only to that private release and writes no artifact and no output to the log.
- **Tests**: `cargo test --release --test sessions`, `python3 -I adapters/test_sessions.py`, `python3 -I tools/test_cv_session_lists.py` (synthetic clips and a fake table).
