# Blinded listening audit (owner ratings, dev only)

Purpose: the owner rates dev voices blind (no label, speaker id or corpus shown) so that the label audit can add exclusions by a fixed rule
(`docs/research/label-and-hum-plan.md`, Amendment 1). Ratings are audit data; they never relabel a speaker and are never read for the test fold.

## Items (`items.v1.json`, seeded, committed before any rating)

`select_items.py` (stdlib only; needs the release `cues-v1` utterance tables): `python3 -I data/validation/listening/select_items.py LS.utterances.v1.jsonl.gz VCTK.utterances.v1.jsonl.gz data/validation/listening/items.v1.json`.
Pool: the app's reference speakers (dev folds, not excluded, status ok). Groups:

- **cue**: own-label posterior below 0.05 under a logistic regression of the corpus label on (ln F0 median, ln s) fitted on the pool.
- **nolabel**: LibriSpeech speakers with no LibriTTS-P annotation. VCTK speakers are left out of this group: their label comes from VCTK's own speaker-info, not from the LibriSpeech/LibriTTS-P chain.
- **control**: as many speakers as cue and nolabel together, from the remaining pool by seeded hash (sha256 of `listening-v1:<speaker>:control`), so the audit is not only about cue-selected outliers.
- **repeat**: 20% of the unique items (by seeded hash) appear a second time under a new item id with the same audio, for test-retest.

One item per speaker. The clip is a different utterance from the map clip (about 10 s, a run of at most 12 s closest to 10 s; clean and in the SNR band of clips v2; LibriSpeech and VCTK only, never Common Voice).
Counts as printed by the script are in `items.v1.json` (`counts`). Item ids are hashes (`sha256("listening-v1:<speaker>")[:12]`, repeat ids add `:repeat`).

## Audio and page

`.github/workflows/listening.yml` builds the audio with the clips v2 recipe into the release `listening-v1` (`listening-webm.tar`, `listening-m4a.tar`, `listening.json`);
`pages.yml` unpacks it into `app/public/listening/`. `listening.json` holds only item ids and audio ids. The page is `#/listen` (not in the navigation).

Ratings: -3 very masculine, -2 masculine, -1 slightly masculine, 0 gender-neutral, +1 slightly feminine, +2 feminine, +3 very feminine (the LibriTTS-P graded words, `docs/research/datasets.md`),
plus "can't tell (noise)" and "more than one voice". Keys 1 to 7 rate; 8 and 9 give the two special answers. The Export button writes `vocalotl-listening-ratings/1`: seed, and per rating the item hash, value and time.

## Scoring (`score.py`)

`python3 -I data/validation/listening/score.py data/validation/listening/items.v1.json export1.json [export2.json] [--out proposed.json]`. Test-retest ICC(2,1)
(two-way random, absolute agreement, single rating; ICC(3,1) beside it), agreement with the corpus label on the control items (Wilson 95% interval, AUC), and the proposed exclusions by the
pre-registered rule. Tests: `data/validation/tests/test_listening.py` (CI job `listening`).
