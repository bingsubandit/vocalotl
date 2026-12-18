# Pre-registration: same-day repeat noise bands for weight and breathiness (2026-12-18)

Registered before any weight, breathiness, pitch or resonance value of the takes below was analysed. Asked for by `docs/research/voice-quality.md` §3.2 ("Show a change only above the MDC95 (1.96·√2·SEM from same-day repeats)"). Code: `bench/vq_sameday/` (analysis `analyze.py`, synthetic test `test_analyze.py`, LibriSpeech takes `libri_halves.py`, workflow `.github/workflows/vq-sameday.yml`).

Question: how far do two readings of one voice differ when the same person reads comparable text twice, on the same day, on the same setup? Today the app's noise band for weight (H1\*-H2\*) and breathiness (CPPS, vowels) is the cross-session SDC of Common Voice (`voice-quality-comparison-results.md`, confirm: H1\*-H2\* F 6.23, M 10.90 dB; CPPS F 2.18, M 2.74 dB), labelled provisional in `app/src/lib/voicequality.ts` (10.9 and 2.74 dB). Common Voice sessions mix devices and sentences, so that band is too wide for the app's case (one setup, one passage).

## Data: what is valid, what is not used

| Source | Same day, same setup? | Same text? | Use |
|---|---|---|---|
| **VCTK 0.92, mic1**, dev folds 0-4 of `data/splits/m3_speakers.json` (105 speakers; 4 test-fold speakers not read) | yes: one studio session per speaker, one microphone | comparable: two adjacent paragraphs of the Rainbow Passage | **corpus A** |
| **LibriSpeech** dev-clean, dev-other, test-clean, test-other: speakers in dev folds 0-4 of the same split, not on the M3b locked test list (`bench/real/m3b_test_list_v3.json`); 131 speakers (70 F, 61 M) | yes, very likely: consecutive stretches of one chapter, which is one recording sitting on a home microphone | comparable: consecutive text of one book chapter | **corpus B** |
| EARS (Rainbow Passage in 7 styles, one session) | yes | yes | **not used**: a locked whole-dataset test set (`docs/research/datasets.md`), unscored |
| Common Voice, clips of one session split in two | probably (one sitting, one device) | no | **not used**: the private session pass pools 12 clips and keeps no per-half value; it needs a new adapter mode and a private re-run. Later work |
| Any locked set (CV fold 4, M3b test lists, `test` folds, `bench/m3/FROZEN.json` inputs' test speakers) | | | never read |

Corpus A uses the per-speaker cue lines of the passage-shift run (`docs/research/passage-shift-results.md`, made with `bench/passages/`: `vocalotl-cues --scale-method 2` at commit ed43a46, file sha256 `daa68854e7b11d259f3dc4b343610c61023f8981c9cd897bcdf19bbbd7426b97`). No file under `crates/` changed between ed43a46 and this registration, so these are the values the current app code gives. The two takes' speaker lines, trimmed to the fields used, are committed unread as `bench/vq_sameday/vctk_rainbow_takes.jsonl` (209 lines). Takes: `rainbow_app` (sentences 006-011, the app's text, median 34 s) = take a; `rainbow_rest` (012-018, median 37 s) = take b. 104 speakers (60 F, 44 M) have both takes with status ok (counted before registration; no measure value read).

Corpus B: per speaker the chapter with the most audio; take a = its utterances in reading order from the first until at least 34 s; take b = the following utterances until at least 34 s (`libri_halves.py`). Measured once on GitHub Actions with the same pipeline and `--scale-method 2`. Each take is pooled into one recording (0.5 s gaps), as the pipeline's speaker line.

Disclosed look: one VCTK utterance line (not a take) was printed while checking the file format. Nothing else.

## Measures and usable takes (the app's own rules)
- Weight: `dsp.weight.h1h2_star_db`; usable if finite, `n_frames_corrected` at least 150 and a tracked pitch (`VOICE_LIMITS`, `voice.ts`).
- Breathiness: `dsp.weight.cpps_praat_vowels_db`; usable if finite and `cpps_praat_vowels_frames` at least 1000.
- As the app: a weight or breathiness pair is compared only if the two takes' median F0 (`cues.f0g_median_st_re100`, gated) are within 3.8 st (`VQ_F0_RANGE_ST`); dropped pairs are counted.
- Pitch (report only): `cues.f0g_median_st_re100`, usable with at least 200 uncensored frames. Resonance (report only): 100·ln `cues.scale` (%, as `change.ts`).

## Statistic (per corpus, measure and sex)
- d = take b minus take a, one per speaker with both takes usable.
- SEM = SD(d)/√2; **SDC = 1.96·√2·SEM = 1.96·SD(d)**. Interval: speaker bootstrap, 2,000 draws, percentile 95%, seed 20261218.
- Also: mean d with interval (text and order effect; a fixed offset does not enter SD(d), and in the app the text is the same), a robust SDC (1.96·1.4826·MAD), the 95th percentile of |d|, takes suppressed, pairs dropped by the pitch gate.
- A cell (corpus × sex) is **scorable** with at least 30 pairs.
- Note: the app compares one recording with the mean of 3 baseline recordings; the SDC of a single pair (√2) is about 22% wider than that case (√(4/3)). The pair SDC is used, as the registered statistic of the parent work; the margin counts against same-day underestimating day-to-day change.

## Decision rule (weight and breathiness separately)
1. If a sex has no scorable cell in either corpus: no change; the band stays the cross-session value, provisional.
2. Otherwise the same-day band **B = the largest upper 95% interval end over all scorable cells** (both corpora, both sexes; the app does not know sex), rounded up to 0.1 dB. The upper end, as for the pitch and resonance thresholds (`change.ts`).
3. If B is smaller than the current band, `VQ_BAND_DB` becomes B. If B is at least the current band, the band does not change, and the result is reported as unexpected.
4. **"Provisional" is dropped** (`VQ_BAND_PROVISIONAL = false`, the "provisional" sentence goes) only if all four cells are scorable and, in each sex, the larger corpus SDC is at most 1.5 times the smaller one (studio and home microphone agree, so the band is not strongly setup-dependent). Otherwise the new band ships still labelled provisional.
5. Nothing else changes: card states, baseline of 3, the pitch gate, wording other than the band numbers and the provisional sentence. Pitch and resonance thresholds in `change.ts` are registered elsewhere and are not changed; their same-day figures are reported only.

What a change means in the app: a smaller band marks more changes as "higher" or "lower" (outside the band) and narrows the chart's shaded band and scale (`spanFor`); a band that grew is not applied (rule 3).

## Predictions
- Usable: weight takes suppressed (under 150 corrected frames in about 35 s) 5-30% per cell; CPPS under 5%. Pitch-gated pairs under 3%. All four cells scorable for both measures.
- SDC, H1\*-H2\* (dB): VCTK F 2.5-5.5, M 3-7; LibriSpeech F 3-6, M 3.5-8. M larger than F in both corpora.
- SDC, CPPS (dB): VCTK 0.8-1.8; LibriSpeech 1.0-2.0.
- Same-day SDC below the cross-session SDC of the same sex for both measures in every cell (ratio 0.3-0.8).
- Band B: weight 4-8 dB (shrinks from 10.9), breathiness 1.2-2.2 dB (shrinks from 2.74).
- Corpora agree within 1.5x: 60% likely for each measure; so "provisional" goes for at most one measure, more likely neither.
- Mean d: |mean| under 1 dB (H1\*-H2\*) and under 0.5 dB (CPPS) in VCTK; LibriSpeech near 0.
- Pitch same-day SDC: VCTK 0.6-1.2 st, LibriSpeech 0.8-1.8 st (cross-session 3.32 st). Resonance: VCTK 3.0-4.0% (the passage-shift run gave SD of d 1.8 points for this pair, so about 3.5%: already known), LibriSpeech 3-6% (cross-session 6.88%).
Missed predictions are reported as missed.

## Threats
- Neither corpus is a phone: studio (A) and home audiobook microphones with editing (B). Phone processing (AGC, noise suppression; voice-quality.md §3.1) can add same-day noise; the agreement rule and the upper interval end are the guard; it is not a measurement of phones.
- Same day is not different days: voice changes from day to day (health, effort, time of day) are not in the band, which the app applies across days. Same-day is what §3.2 asks for; this is stated where the band is explained.
- The texts differ between takes (adjacent paragraphs), which adds variance (conservative); LibriSpeech readers may re-record or edit within a chapter.
- VCTK reads sentence by sentence with pauses; the takes are pooled from sentences with 0.5 s gaps, not read continuously.
- Few M in VCTK (44 with both takes before suppression).
- Volunteers are not training their voices; a trainee's own variation may be larger.

## Reported
Aggregates only in `docs/research/vq-sameday-results.md` (both corpora are public; no restricted data is read): the tables of `analyze.py`, the rule inputs, the decision, predictions next to outcomes. Computed once.
