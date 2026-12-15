# Label and hum rules (pre-registration; lead decision 2026-12-13)

Decided by the lead from the researcher's analysis of **dev data only**. This file is committed before any further use of a test fold. No test-fold cue, label comparison or alignment was read for these rules.

## Evidence (dev only)

- **Gender fields are one source.** LibriTTS, LibriTTS-R and LibriTTS-P copy the LibriSpeech `SPEAKERS.TXT` gender (0 of 2,455 differ). They are not independent labels.
- **Listener disagreement.** LibriTTS-P listener majority disagrees with the corpus label for 37 LibriSpeech speakers (36 dev, 0 test, 1 train-clean-100) plus 3 ties.
- **Multi-voice ids.** 9 LibriTTS-P multi-voice ids are not yet excluded: dev 4455, 6032, 3546, 2262, 8097, 1734, 3793, 8295; test 157.
- **Low pitch is mains hum.** F0 below 75 Hz is mains hum tracked in pauses: 8 of 9 dev map speakers below 75 Hz carry a 24 to 37 dB mains line; creak_frac vs mains-line strength Spearman 0.71 over the 115-speaker F0-refresh set. Cause: the pYIN summary runs over all frames with no speech gating (`crates/dsp/src/analysis.rs` about lines 187 and 314).

## Rules

- **R1 labels (superseded by Amendment 1 below).** `label_corpus` stays the fit target and the label-evaluation target. Add `perceived_ltp` (LibriTTS-P listener sum) and `perceived_owner` (blinded listening, dev only; empty until done) per speaker. The fit target is never relabelled from listeners. The M3 label-flip term epsilon gets a Beta prior centred on the LibriTTS-P disagreement rate (Frenay and Verleysen 2014), plus a sensitivity fit without the 37 disputed speakers.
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

## Amendment 1 (2026-12-13, owner decision; supersedes R1 where they differ; written before any test-fold use)

The first version above (commit 96e0eed) stays as pushed; this amendment changes R1 only. R2 to R5 are unchanged.

- **R1 becomes exclusion, not relabelling.** Every LibriSpeech speaker whose LibriTTS-P listener majority disagrees with the corpus label, and every tie, is excluded from all folds (`exclusions.json`, reasons "LibriTTS-P listeners disagree with corpus label" and "LibriTTS-P tie"). In the split file that is 36 disagreements and 3 ties (the 37th disagreement is in train-clean-100, which the split never contains): all 39 were in dev folds. The speakers whose atypical cues LibriTTS-P confirms are not in this set (their listener majority agrees with the corpus label) and stay; unannotated speakers stay.
- **No `perceived_ltp` or `perceived_owner` speaker fields** (owner: not needed; they were added in commit bde19d0 and are removed). `label` is the corpus label and the only fit target.
- **Owner listening ratings** are audit data under `data/validation/listening/` and are used only to add exclusions, by this fixed rule, applied identically to every rated item, dev speakers only: exclude a speaker when the owner's rating is on the opposite side of the scale midpoint from the corpus label on BOTH ratings of a repeated item, or on the single rating if the item was not repeated.
- **Listening session status (2026-12-15).** The owner's blinded session is done and scored (`data/validation/listening/results/owner-2026-12-15.*`): 0 exclusions proposed. The `#/listen` page and its audio were then removed from the public build: the page is dev-only (like `#/gallery`), the Pages workflow no longer fetches the audio, the release `listening-v1` is kept for a future session.
- **Epsilon prior.** The M3 label-flip term keeps a Beta prior (Frenay and Verleysen 2014), now centred on the residual disagreement rate after exclusion: 0 of 2,148 annotated LibriSpeech speakers still disagree with the listeners, so the prior is Beta(0.5, 2148.5) (Jeffreys posterior for 0 events; mean 2.3e-4). The cue-supported flip rate (about 1%, CI 0.4 to 1.5%, an upper bound because class overlap is not separable from flips) is reported next to it as a sensitivity fit, replacing the earlier "fit without the 37 disputed".
- **Test fold unchanged.** The locked test fold contained none of these 40 speakers (the split keeps disputed speakers out of test, checked: 0 test speakers disputed), so the test speakers and counts do not change (141 F, 162 M LibriSpeech; 3 F, 1 M VCTK).
- **Disclosure.** Excluding listener-disputed voices removes some atypical voices, so reported label accuracy applies to the cleaned population, not to LibriSpeech as released.

## Amendment 2 (2026-12-13, owner): R5 detector choice

Before implementing a creak detector (deferred until creak work starts), compare Kane, Drugman and Gobl 2013 with newer published detectors, neural ones included, on accuracy on creak-annotated data, browser runtime and WASM size, and licence; the choice is made on that comparison, not by default.
