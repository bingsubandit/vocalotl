# Reference clips (playable voices on the app's map)

The map's reference speakers can be played: tap or click a dot (or press Enter on a dot selected with the arrow keys), or use
"Voices near you" (the five nearest speakers with a clip). One clip per speaker, **LibriSpeech and VCTK only** (CC BY 4.0).
Common Voice is never playable (Mozilla Data Collective terms forbid re-hosting). Credit: `ATTRIBUTION.md` and the app's
"How are these measured?" disclosure.

## Which speakers, which clip

- Speakers: exactly those of the app's reference table (`app/scripts/prepare-data.mjs`: dev folds of `data/splits/m3_speakers.json`,
  `data/validation/exclusions.json` applied, status ok, finite F0 and scale). `select.py` rebuilds that set.
- **VCTK**: the corpus has the Rainbow Passage: its sentences are utterances 006 to 024 of every speaker (001 to 005 are the
  "Please call Stella" elicitation paragraph). Clip = utterance `_006`, "When the sunlight strikes raindrops in the air, they act as a
  prism and form a rainbow.", the first sentence of the passage the user reads. The text of every clip is compared with that sentence
  when the clip is built (`vctk_text_mismatch` in `clips.json`). Speakers without a `_006` (p253, p292, p362) and the two whose corpus text reads "strikes the raindrops" (p310, p340) have no clip.
- **LibriSpeech**: from the per-utterance cue table (release `cues-v1`): status ok, no clipped samples, SNR known; tier 1 = duration
  4 to 6 s; the utterance with the highest `snr_db` (ties: lowest utterance id). Speakers with no tier 1 utterance (61) use tier 2,
  3 to 8 s, same rule. 10 speakers have neither and no clip. No manual picking.
- Result: `selection.v1.json` (2008 of 2023 reference speakers). Re-run: `python3 -I data/clips/select.py LS.utterances.jsonl.gz VCTK.utterances.jsonl.gz data/clips/selection.v1.json`.
- A LibriSpeech clip is some sentence of a book, not the Rainbow Passage; only the VCTK clips share the user's text.

## Audio

Two-pass EBU R128 `loudnorm` (ffmpeg, linear mode): integrated loudness -18 LUFS, true peak -1.5 dBTP, LRA 11. Mono. Two formats
(`build.py`): Opus in WebM at 24 kbit/s and AAC-LC in MP4 at 24 kbit/s with `faststart`. The app uses `canPlayType('audio/webm; codecs="opus"')`
to choose; a load error of the Opus file retries once with AAC. Opus is the smaller and better format, but Safari plays Opus-in-WebM
only from 17.4 (iOS 17.4 for iPhone, documentation, not tested here) and older Safari must get AAC. Each format is one full clip set
(sizes in the release's `clips.json`).

## Build and hosting

`.github/workflows/clips.yml` (manual, about 14 jobs) downloads the parquet shards of LibriSpeech and the VCTK zip, picks the selected
utterances, encodes them, and publishes the release `clips-v1` (`clips-webm.tar`, `clips-m4a.tar`, `clips.json`). `pages.yml` unpacks it
into `app/public/clips/` before the build, so the clips are deployed with the site and never committed. They are fetched only when played.
