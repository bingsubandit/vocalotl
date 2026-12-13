# Label and hum rules (pre-registration; lead decision 2026-12-13)

Decided by the lead from the researcher's analysis of **dev data only**. This file is committed before any further use of a test fold. No test-fold cue, label comparison or alignment was read for these rules.

## Evidence (dev only)

- **Gender fields are one source.** LibriTTS, LibriTTS-R and LibriTTS-P copy the LibriSpeech `SPEAKERS.TXT` gender (0 of 2,455 differ). They are not independent labels.
- **Listener disagreement.** LibriTTS-P listener majority disagrees with the corpus label for 37 LibriSpeech speakers (36 dev, 0 test, 1 train-clean-100) plus 3 ties.
- **Multi-voice ids.** 9 LibriTTS-P multi-voice ids are not yet excluded: dev 4455, 6032, 3546, 2262, 8097, 1734, 3793, 8295; test 157.
- **Low pitch is mains hum.** F0 below 75 Hz is mains hum tracked in pauses: 8 of 9 dev map speakers below 75 Hz carry a 24 to 37 dB mains line; creak_frac vs mains-line strength Spearman 0.71 over the 115-speaker F0-refresh set. Cause: the pYIN summary runs over all frames with no speech gating (`crates/dsp/src/analysis.rs` about lines 187 and 314).

## Rules

- **R1 labels.** `label_corpus` stays the fit target and the label-evaluation target. Add `perceived_ltp` (LibriTTS-P listener sum) and `perceived_owner` (blinded listening, dev only; empty until done) per speaker. The fit target is never relabelled from listeners. The M3 label-flip term epsilon gets a Beta prior centred on the LibriTTS-P disagreement rate (Frenay and Verleysen 2014), plus a sensitivity fit without the 37 disputed speakers.
- **R2 multi-voice.** Exclude the 9 ids everywhere, test fold included (cue-free evidence, same category as validation decision 2, `exclusions.json`, reason "LibriTTS-P multi-voice"). Splits regenerate deterministically.
- **R3 Common Voice.** Drop client_ids whose gender label changes, and clients present in both gender-filtered subsets. Report the counts before the CV M3b draw.
- **R4 hum.** Detection: Thomson multitaper harmonic F-test at 50 and 60 Hz, harmonics 1 to 4, on the aligner's pause intervals, Bonferroni over the 8 tests, alpha 0.01. Effect-size threshold: derived by injecting recorded-shape hum into hum-free VCTK dev speech at graded levels; the threshold is the level where the F0 median or p90 shift exceeds the split-half noise. Handling: speech-gated F0 statistics plus line removal (Mitra and Pesaran 1999) or an adaptive notch (Widrow 1975). Store `hum_hz` and `hum_db` as covariates, no exclusion. Split `creak_frac` into speech (creak) and pause (hum).
- **R5 creak.** Kane, Drugman and Gobl 2013 detector, CREPE cross-check after gating.

## Order of work

1. This file and Amendment 3 of `bench/PREREGISTRATION_v3.md` (committed first).
2. R2 and the R1 data fields (cue-free).
3. R3 counts (metadata only).
4. R4 hum detection flags (cue-free: pause intervals, no cue value).
5. R4 effect-size derivation on VCTK dev, handling, R5, then re-extraction with the other v2 table changes.
6. M3 fit with the R1 prior; M3b scoring as pre-registered.

All rules were decided on dev evidence only.
