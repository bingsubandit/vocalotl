# Spike: finalist formant estimators on real voices (consistency checks)

Follow-up to `../formants/` (synthetic benchmark). Real data has no ground-truth formants, so each estimator is
scored on properties that must hold if it works. Estimators, settings (`dev_choice.json` of the synthetic dev set) and
the ceiling grid (4500..6500, step 500, 'fit' criterion) are imported unchanged from `../formants/estimators.py`:
Burg (Praat) +selected ceiling, SWLP (order 10, M=16), AME (order 12, DQ 0.2), DAP (order 10); each with and without
the (simplified, per-vowel-token) Kalman smoother (KS). Baselines: Burg with fixed 5000 / 5500 Hz.

## Reproduce

```
pip install numpy scipy praat-parselmouth soundfile remotezip     # plus micromamba env with montreal-forced-aligner 3.4
python3 fetch.py DATA                  # VCTK 0.92 (HTTP ranges out of the 11 GB zip, 40 spk x 24 utt x 2 mics) + LibriSpeech test-clean (32 spk x 24 utt)
python3 align.py DATA WORK english_us_arpa.zip english_us_arpa.dict   # inside the MFA env; writes vowels.tsv.gz (committed, 174 kB)
python3 compute.py DATA vowels.tsv.gz OUT      # about 2 min on 4 cores (no GitHub Actions run was needed)
python3 analyze.py DATA OUT                    # about 40 s; writes results.md
```
VCTK zip: `https://datashare.ed.ac.uk/server/api/core/bitstreams/535f4286-e54c-4038-838c-a02285e32cb2/content` (the
`bitstream/handle/...zip` URL serves an HTML page now). MFA models: GitHub release assets `acoustic-english_us_arpa-v3.0.0`
and `dictionary-english_us_arpa-v3.0.0` (`mfa model download` uses the GitHub API, which the sandbox blocks; the direct
release URLs work). No audio is committed.

## Design

- Vowel tokens: MFA intervals of the 10 ARPA monophthongs (AA AE AH AO EH ER IH IY UH UW; no stress digits in this
  dictionary), duration >= 80 ms, voiced. Middle 70% of each token, 25 ms windows, 10 ms hop (as in the synthetic spike).
  VCTK alignment is done on mic1 and reused for mic2 (same recording, same clock).
- F0: Praat `to_pitch_ac` (60..500 Hz) per utterance and mic; per-token median (binning) and per-sample interpolation (AME, DAP).
- Scale model: `log F_ijv = log s + log mu_i(v) + e`, F1..F3, Huber pooling. Norms `mu_i(v)` are fitted per variant on the
  12 VCTK dev speakers only (alternating Huber fits, mean dev log s = 0; for 'sel' the dev ceilings are re-selected in between).
  Ceiling per speaker (or per half, per mic, per call) by the synthetic spike's 'fit' score: robust spread of the model residuals.
- Split (seed 20261211, drawn in `fetch.py` before any result): VCTK dev 12 speakers (6 F, 6 M, norms only, never scored);
  VCTK test 28 (14 F, 14 M); LibriSpeech test-clean 32 (16 F, 16 M, all test, norms taken from VCTK dev). Lists in `results.md`.
  Subsample: 24 random sentences per speaker (12 + 12 for the halves), which leaves about 62 tokens per VCTK speaker and mic
  (VCTK sentences are short; 4936 tokens over both mics) and about 237 per LibriSpeech speaker (7578 tokens).
- Check 1: random disjoint sentence halves, whole pipeline incl. ceiling selection per half. ICC(2,1) of log s; "within-sex"
  ICC removes the sex means first (the all-speaker ICC is inflated by the sex difference). Median |s_A/s_B - 1| in %.
- Check 2: per speaker, tokens in own F0 terciles, s per tercile with the speaker's ceiling from all tokens; slope of
  log s on log median F0 (3 points); mean over speakers, low/high = below/above the corpus median of speaker median F0.
  Caveat: F0 rises with stress and phrase position, which also move formants, so 0 is not guaranteed even for a perfect estimator.
- Check 3: s from mic1 against s from mic2, same utterances, ceiling selected independently (p280 has no mic2, not in the sample).
- Check 4: ratio of arithmetic mean s male / female (s scales formants, so < 1). Sanity only, never used for choices.
- CIs: percentile bootstrap over speakers, 2000 draws (ratio: resampled within sex).
- The analysis ran twice on the same shards: once as a debugging pass (identical output, `diff` clean), then as the reported run.
  No setting was changed after seeing test numbers.

## Results and limits

See `results.md` (all numbers) and the report in the commit message. Limits: Kalman smoothing here runs on 3 to 7 frames
per vowel token, so it can do little; no hand labels (check 5): the VTR-Formants labels (UCLA/Microsoft page, "(c) Portions
hereof copyright UC Regents", no licence text) annotate 538 TIMIT sentences and need the LDC-licensed TIMIT audio (LDC93S1),
which is not open, so it was not used. Norms come from UK (VCTK) speakers and are applied to US read speech (LibriSpeech).

## Recommendation (this spike)

Ship DAP (order 10) + selected ceiling, without Kalman smoothing, as the default: best or tied-best on test-retest
stability (VCTK within-sex ICC 0.82, LibriSpeech 0.72 among selected-ceiling variants), smallest F0 slope on LibriSpeech
(0.053), near-zero on VCTK, female/male ratio in the expected range. The differences between estimators are inside
the CIs on most checks, so this is a weak preference; two cautions: on LibriSpeech the fixed 5000/5500 Hz Burg ceilings
were MORE stable than any selected ceiling (within-sex ICC 0.92 / 0.95 against 0.32 to 0.72), so ceiling selection did not help
stability on that corpus; and AME has the best microphone agreement (VCTK mic1 vs mic2 median 0.40 to 0.72%) but the worst
LibriSpeech stability.
