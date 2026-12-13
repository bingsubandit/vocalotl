# Reference clips (playable voices on the app's map)

The map's reference speakers can be played: tap or click a dot (or press Enter on a dot selected with the arrow keys), or use
"Voices near you" (the five nearest speakers with a clip). One clip per speaker (one or several joined utterances), **LibriSpeech and VCTK only** (CC BY 4.0).
Common Voice is never playable (Mozilla Data Collective terms forbid re-hosting). Credit: `ATTRIBUTION.md` and the app's
"How are these measured?" disclosure.

## Which speakers, which clip (clips v2, owner decisions of 2026-12-13)

- Speakers: exactly those of the app's reference table (`app/scripts/prepare-data.mjs`: dev folds of `data/splits/m3_speakers.json`,
  `data/validation/exclusions.json` applied, status ok, finite F0 and scale). `select.py` rebuilds that set. Every one of the 2023
  speakers gets a clip (v1: 2008; there were VCTK exclusions and a 3 to 8 s duration window).
- Rule, the same for everyone, no hand picking (`select.py`, tests in `test_select.py`):
  1. A candidate utterance is clean: status ok, no clipped samples (`clip_frac` 0), SNR known (cue table, release `cues-v1`).
  2. Acceptable: SNR at least the speaker's median clean SNR minus 3.01 dB (10 log10 2), i.e. at most twice the noise power of the
     speaker's typical utterance. Why the median: the SNR estimate has outliers of up to 100 dB at the top, so "within x dB of the
     best" would leave most speakers with a handful of utterances (tried: median 13.9 s but a quarter of speakers under 8 s); the
     median is a robust level of the speaker's recording setup. Why a factor 2 of noise power: the 3 dB half-power convention, the
     smallest step that is a change in noise level you can plausibly hear rather than estimator scatter.
  3. A clip is a run of consecutive acceptable utterances of one speaker, in order (LibriSpeech: same chapter, consecutive
     utterance numbers; VCTK: consecutive numbers), joined with a 0.3 s gap, at most 15 s in total (target length: longer is
     better when the voice quality is good). Among all such runs the longest wins (lengths within one second count as equal),
     then the higher mean SNR, then the lower id. One utterance alone qualifies; several are joined only when this gives a
     longer clip, which the rule finds by itself.
  4. VCTK: the Rainbow Passage first. Its sentences are utterances 006 to 024 of every speaker (001 to 005 are the "Please call
     Stella" paragraph); the pool is those sentences, the band is taken inside the pool, and among equally long runs the
     earliest wins, so the clip starts at the first sentence if it can. Any wording of the passage is fine (p310 and p340 read
     "strikes the raindrops"). Only if a speaker has no clean passage sentence do other utterances count (none needed in the current table).
  5. If every acceptable utterance is longer than 15 s, the shortest one is used (not needed in the current table). A speaker with
     no clean utterance at all would have no clip; there is none (0 of 2023).
- Result: `selection.v2.json` (per clip: `parts`, `snr_db` per part, `dur_s` including gaps, `how`). Re-run:
  `python3 -I data/clips/select.py LS.utterances.v1.jsonl.gz VCTK.utterances.v1.jsonl.gz data/clips/selection.v2.json`.
  Tests: `python3 -I data/clips/test_select.py`.
- Numbers (2023 clips): duration median 14.6 s, quartiles 14.3 and 14.8 (v1: LibriSpeech median 5.0 s, quartiles 4.5 and 5.5; VCTK
  one 3 to 4 s sentence). 1645 clips are one utterance, 238 two, 112 three, 27 four, 1 five. A LibriSpeech clip is a stretch of a
  book, not the Rainbow Passage; only the VCTK clips share the user's text (in VCTK the joined sentences are the passage in order).

## Audio

Joined parts are normalised together: two-pass EBU R128 `loudnorm` (ffmpeg, linear mode): integrated loudness -18 LUFS, true peak -1.5 dBTP, LRA 11. Mono. Two formats
(`build.py`): Opus in WebM at 24 kbit/s and AAC-LC in MP4 at 24 kbit/s with `faststart`. The app uses `canPlayType('audio/webm; codecs="opus"')`
to choose; a load error of the Opus file retries once with AAC. Opus is the smaller and better format, but Safari plays Opus-in-WebM
only from 17.4 (iOS 17.4 for iPhone, documentation, not tested here) and older Safari must get AAC. Each format is one full clip set
(sizes in the release's `clips.json`).

## Build and hosting

`.github/workflows/clips.yml` (manual, about 14 jobs) downloads the parquet shards of LibriSpeech and the VCTK zip, extracts the selected
utterances (raw), joins and encodes them in 12 shards, and publishes the release `clips-v2` (`clips-webm.tar`, `clips-m4a.tar`, `clips.json`). `pages.yml` unpacks it
into `app/public/clips/` before the build, so the clips are deployed with the site and never committed. They are fetched only when played.
