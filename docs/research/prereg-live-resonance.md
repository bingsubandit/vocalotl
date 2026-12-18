# Pre-registration: can resonance be shown live? (M4c, 2026-12-18)

Written and committed before any candidate was run on the data below. Plan M4c: "Live resonance only after a pre-registered check against the saved-take scale on fresh recordings; forced passage alignment is not reused as a live estimator."

## What the saved-take scale needs, and a live one lacks

The saved-take scale (method 2, `fuse`, `docs/method-v2.md`) is the BLUE blend of `m0avg` and HSTW over every aligned vowel token of the passage:
- `m0avg`: DAP formants of each token at five ceilings (4.5-6.5 kHz), residuals ln F - ln mu(vowel), ceilings weighted by fit, Huber pool.
- HSTW: harmonic amplitudes of each frame warped against the template of the token's vowel; no ceiling.
- Both need the **vowel identity of every token**, which comes from forced alignment against the known text. Without it, vowel choice reads as size. Live speech has no transcript.

The live pitch pipeline (`app/src/lib/livepitch.ts`) gives voiced 10 ms frames 47 ms after the sound (pYIN, 45 ms look-ahead), about 2 ms per update.

## Candidates (`crates/dsp/src/live.rs`, nothing wired into the app)

Common front end: frames voiced by the same F0 tracker and within 25 dB of the loudest frame of the last 3 s; runs cut into chunks of 0.05-0.15 s; each chunk measured once when it closes (frames in its middle 70 %, as the saved take). A reading fits the chunks of the last *W* seconds, every 0.1 s. Frozen models: the saved-take fuse models (`data/m3b/models_real_dev.json`); nothing is fitted except one calibration constant per candidate (below).

| | Candidate | Vowel | Window *W* | Reading needs |
|---|---|---|---|---|
| L1 | Free-vowel HSTW: each frame's cost at a warp is the mixture (soft minimum) over the 10 vowel templates | unknown | 3 s and 6 s | 40 frames, 3 chunks |
| L2 | Pooled-formant `m0avg`: every chunk is one pseudo-vowel whose norm is the log-mean of the 10 vowel norms (a long-term formant scale) | unknown | 3 s and 6 s | 40 frames, 3 chunks |
| L3 | Held vowel: the drill names the vowel ("heed" /IY/, "who'd" /UW/); ½ `m0avg` + ½ HSTW with that vowel's norm and template | known | 1 s | 20 frames, 3 chunks |

Latency from sound to reading: at most 150 ms (chunk) + 45 ms (F0 look-ahead) + the update cost. Response to a change: the window (1, 3 or 6 s).

## Data (development only, fresh)

- LibriSpeech train-clean-360 (CC BY 4.0), M3 dev folds 0-4, not touched or disputed, and in **no list under `bench/real/`** (so neither in the M3b fit that made the frozen models nor in any locked set). Per sex ordered by sha256("20261218:live:<speaker>"): first 10 **explore**, next 30 **confirm**. List: `bench/live/speakers.json` (`bench/live/pick_speakers.py`).
- Per speaker one chapter, 12 utterances (`bench/live/fetch.py`): take **A** = first 4 (about a check-in's length), take **B** = other 8 (the live session).
- WORLD copies of B's first 4 utterances, as in M1: envelope warped by 0.90, 0.95, 1.05, 1.10 (F0 kept); F0 × 0.70 and × 1.40 (envelope kept).
- Run on GitHub Actions (`.github/workflows/live-resonance.yml`, `vocalotl-live`). Audio from the Hugging Face parquet copy of LibriSpeech (same files; the OpenSLR tarball stream was too slow, run 50257127344).

Streams: L1 and L2 run on B's utterances joined with 0.3 s of silence. L3 runs on the aligned /IY/ (or /UW/) intervals of B joined with 50 ms gaps: the alignment only cuts the test material, the estimator gets audio and the vowel name. This is a stand-in for a held vowel (see Limits).

## Reference and calibration

- Reference *R* = saved-take fuse of take B (same audio, pooled, aligned). Secondary, not decisional: fuse of take A.
- Calibration constant per candidate and window = median over explore speakers of (mean live reading − *R*). Subtracted on confirm. Nothing else is set on explore.

## Criteria (confirm, 60 speakers; each must hold; ln units, 0.0733 = 7.6 %)

| # | Quantity | Pass |
|---|---|---|
| 1 | Bias: mean over speakers of (mean live − *R*) | \|bias\| ≤ 0.02 |
| 2 | Sex difference of that bias (F − M) | ≤ 0.03 in size |
| 3 | Within-sex correlation of mean live with *R* (deviations from sex means, pooled) | r ≥ 0.80 |
| 4 | Limits of agreement of single readings, speakers equally weighted: bias ± 1.96 √(between-speaker var + mean within-speaker var) | both inside ± 0.0733 |
| 5 | Repeatability: SD of non-overlapping readings within a speaker (≥ 3 readings), median over speakers | ≤ 0.03 |
| 6 | Coverage: updates with a reading / updates whose window holds ≥ *W*/3 s of voiced frames (L3: 0.5 s) | ≥ 0.90 |
| 7 | Warp slope: live response (copy − original, same utterances) on ln α, through 0 | 0.80-1.20 and ≥ fuse slope − 0.10 |
| 8 | F0 copies (× 0.70, × 1.40): mean (live response − fuse response) | each ≤ 0.03 in size |
| 9 | Cost: p95 native update cost; latency 150 + 45 + 3 × p95 ms (3 × for WASM) | p95 ≤ 15 ms and latency ≤ 250 ms |

Bias intervals (speaker bootstrap) are reported; decisions use point values. A quantity that cannot be computed fails.

## Decision

- **Ship (running speech):** L1 or L2 passes all 9 at 3 s or 6 s. The shortest passing window, then the narrower limits. A mockup round follows.
- **Ship for held vowels only:** no running-speech pass, and L3 passes all 9 for both /IY/ and /UW/. Live resonance then appears only in the resonance drill, after a check on real held vowels from the pilot.
- **Don't ship:** otherwise. Practice stays without live resonance.

## Predictions (before running)

| | Expected | Most likely failing |
|---|---|---|
| L1 | r 0.60-0.85; LoA half-width 8-14 %; warp slope 0.9-1.4 (vowel and scale trade off; overshoot on a synthetic test) | 4, maybe 7 |
| L2 | r 0.40-0.75; sex bias difference 0.02-0.06 (F0 pulls formants of high voices); LoA 10-18 %; warp slope 0.7-0.95 | 2, 4, 5 |
| L3 | /IY/ r 0.60-0.85, LoA 8-12 %; /UW/ worse (fronted /UW/ varies by speaker) and short streams | 4, 5 or 6 for /UW/ |

Overall: don't ship 70 %, held vowels only 20 %, ship 10 %. Cost passes for all (2-6 ms natively in a smoke run on the synthetic fixture).

## Procedure

1. Commit this file, the code and the speaker list. Run the workflow once.
2. `bench/live/score.py speakers.json explore …`: the calibration constants and an explore table (may be rerun; a code bug found here is fixed, committed and reported).
3. `bench/live/score.py speakers.json confirm …` once. Results in `docs/research/live-resonance-results.md`, predictions next to outcomes.

## Limits

- LibriSpeech is read audiobook speech, mostly good microphones; phones are worse. A pass needs a phone check (Common Voice or the pilot) before the build.
- The F0 track is computed over the whole stream with the same tracker; live pitch runs it on sliding windows (25 frames of overlap), so frames can differ slightly at window edges.
- L3's stand-in is short coarticulated vowels from reading, not held vowels; a held vowel is longer and steadier, so the stand-in is likely pessimistic for noise and says nothing about how people hold vowels in drills.
- Same audio for live and reference (B): this tests the estimator, not take-to-take change; take A is reported for that.
