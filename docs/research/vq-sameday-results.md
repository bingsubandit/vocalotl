# Results: same-day repeat noise bands (2026-12-18)

Registration: `docs/research/prereg-vq-sameday.md` (commit 0a56917, before any value was analysed). Computed once: `python3 -I bench/vq_sameday/analyze.py --pair VCTK:bench/vq_sameday/vctk_rainbow_takes.jsonl:rainbow_app:rainbow_rest --pair LibriSpeech:vq_sameday_librispeech.jsonl:a:b` at 0a56917.

Data:
- **VCTK** dev folds 0-4: two adjacent Rainbow paragraphs read in one studio session (104 speakers with both takes: 60 F, 44 M).
- **LibriSpeech** dev-fold speakers of dev/test-clean/other, not on the M3b test list: two consecutive stretches of at least 34 s of one chapter (131 speakers: 70 F, 61 M; none too short). Workflow run 50253685017 (`vq-sameday.yml`), 169.8 min of audio, output sha256 `31bcf776ac08c5a50e95a5ad3d89ba9412c537d9de8639b4114cb0f49ef326f2`.
- Not used: EARS (locked), Common Voice halves (needs a new private pass), any locked set.

SDC = 1.96·SD(d), d = take b minus take a; 95% speaker-bootstrap interval. A cell needs 30 pairs.

#### H1*-H2* (dB)

| corpus | sex | speakers with both takes | takes suppressed | pitch-gated | pairs | SDC [95% CI] | robust SDC | mean d [95% CI] | 95th pct of abs d |
|---|---|---|---|---|---|---|---|---|---|
| VCTK | F | 60 | 70 | 0 | 20 (not scorable) | 1.66 [1.15, 1.98] | 1.82 | -0.37 [-0.75, -0.02] | 1.88 |
| VCTK | M | 44 | 77 | 0 | 4 (not scorable) | 0.96 [0.11, 1.07] | 1.11 | -0.13 [-0.54, 0.28] | 0.58 |
| LibriSpeech | F | 70 | 17 | 1 | 57 | 2.73 [2.19, 3.19] | 2.68 | -0.00 [-0.34, 0.37] | 2.70 |
| LibriSpeech | M | 61 | 25 | 0 | 42 | 2.28 [1.58, 2.82] | 1.34 | 0.21 [-0.12, 0.58] | 2.59 |

#### CPPS (vowels) (dB)

| corpus | sex | speakers with both takes | takes suppressed | pitch-gated | pairs | SDC [95% CI] | robust SDC | mean d [95% CI] | 95th pct of abs d |
|---|---|---|---|---|---|---|---|---|---|
| VCTK | F | 60 | 5 | 0 | 55 | 1.28 [0.98, 1.57] | 1.11 | 0.40 [0.23, 0.58] | 1.41 |
| VCTK | M | 44 | 14 | 0 | 36 | 1.78 [1.36, 2.12] | 1.95 | 0.37 [0.08, 0.67] | 1.98 |
| LibriSpeech | F | 70 | 0 | 1 | 69 | 1.63 [1.34, 1.90] | 1.42 | -0.03 [-0.22, 0.16] | 1.65 |
| LibriSpeech | M | 61 | 0 | 0 | 61 | 2.21 [1.69, 2.71] | 2.01 | 0.10 [-0.16, 0.36] | 2.01 |

#### pitch (median F0) (st)

| corpus | sex | speakers with both takes | takes suppressed | pitch-gated | pairs | SDC [95% CI] | robust SDC | mean d [95% CI] | 95th pct of abs d |
|---|---|---|---|---|---|---|---|---|---|
| VCTK | F | 60 | 0 | - | 60 | 0.78 [0.59, 0.97] | 0.65 | -0.23 [-0.33, -0.13] | 0.89 |
| VCTK | M | 44 | 0 | - | 44 | 0.46 [0.35, 0.58] | 0.37 | -0.25 [-0.32, -0.18] | 0.58 |
| LibriSpeech | F | 70 | 0 | - | 70 | 2.07 [1.60, 2.50] | 1.73 | 0.24 [-0.01, 0.48] | 2.00 |
| LibriSpeech | M | 61 | 0 | - | 61 | 1.97 [1.48, 2.39] | 1.53 | 0.17 [-0.09, 0.44] | 2.11 |

#### resonance (ln scale x 100) (%)

| corpus | sex | speakers with both takes | takes suppressed | pitch-gated | pairs | SDC [95% CI] | robust SDC | mean d [95% CI] | 95th pct of abs d |
|---|---|---|---|---|---|---|---|---|---|
| VCTK | F | 60 | 0 | - | 60 | 3.20 [2.61, 3.72] | 2.46 | -2.25 [-2.66, -1.83] | 5.07 |
| VCTK | M | 44 | 0 | - | 44 | 3.79 [2.57, 4.90] | 2.30 | -1.82 [-2.37, -1.27] | 5.39 |
| LibriSpeech | F | 70 | 0 | - | 70 | 3.84 [3.13, 4.36] | 3.72 | -0.08 [-0.56, 0.36] | 3.80 |
| LibriSpeech | M | 61 | 0 | - | 61 | 4.10 [3.26, 4.84] | 4.33 | 0.58 [0.08, 1.12] | 4.22 |

Takes suppressed are of 2 per speaker (the app's frame limits). VCTK weight: 70 of 120 F takes and 77 of 88 M takes have fewer than 150 corrected frames, so VCTK weight is not scorable.

## Decision (registered rule)

| | weight (H1\*-H2\*) | breathiness (CPPS) |
|---|---|---|
| scorable cells | LibriSpeech F, M (VCTK not) | all four |
| band B (largest upper end, rounded up) | **3.2 dB** (LibriSpeech F 3.19) | 2.8 dB (LibriSpeech M 2.71) |
| vs current band | smaller than 10.9 → **replaced: 3.2 dB** | not smaller than 2.74 → **unchanged: 2.74 dB** (unexpected, rule 3) |
| corpora within 1.5x per sex | not testable (VCTK not scorable) | yes: F 1.27x, M 1.24x |
| provisional | **stays** | **dropped** |

Against the cross-session SDCs (Common Voice confirm), same-day is 0.44x (F) and 0.21x (M) for H1\*-H2\* (LibriSpeech), and 0.59-0.81x for CPPS.

Pitch and resonance (report only; `change.ts` unchanged): same-day pitch SDC 0.5-0.8 st (VCTK) and about 2.0 st (LibriSpeech), against the cross-session 3.32 st and the 3.8 st threshold. Resonance 3.2-4.1%, against 6.88% and the 7.6% threshold. VCTK's resonance offset (-2.2% F, -1.8% M) is the text effect already found in `passage-shift-results.md`.

## Predictions next to outcomes

| Prediction | Outcome | Met |
|---|---|---|
| weight takes suppressed 5-30% per cell | VCTK 58% F, 88% M; LibriSpeech 12% F, 20% M | LibriSpeech yes, VCTK no |
| CPPS takes suppressed under 5% | VCTK 4% F, 16% M; LibriSpeech 0% | 3 of 4 |
| pitch-gated pairs under 3% | 0-1 pair per cell | yes |
| all four cells scorable for both measures | VCTK weight not scorable | no |
| H1\*-H2\* SDC: VCTK F 2.5-5.5, M 3-7; LibriSpeech F 3-6, M 3.5-8 dB | VCTK 1.66 (n 20), 0.96 (n 4), not scorable; LibriSpeech 2.73, 2.28 | no (all smaller) |
| M larger than F (H1\*-H2\*) | no, in both corpora | no |
| CPPS SDC: VCTK 0.8-1.8, LibriSpeech 1.0-2.0 dB | VCTK 1.28, 1.78; LibriSpeech 1.63, 2.21 | 3 of 4 (LibriSpeech M above) |
| same-day below cross-session in every cell | yes, every cell | yes |
| ratio to cross-session 0.3-0.8 | H1\*-H2\* 0.09-0.44, CPPS 0.59-0.81 | partly |
| band B: weight 4-8 dB, breathiness 1.2-2.2 dB | 3.2 and 2.8 | no, no |
| "provisional" goes for at most one measure | goes for breathiness only | yes |
| mean d under 1 dB (H1\*-H2\*), 0.5 dB (CPPS) in VCTK; LibriSpeech near 0 | VCTK -0.37/-0.13 and +0.40/+0.37 dB; LibriSpeech within ±0.21 | yes |
| pitch SDC: VCTK 0.6-1.2, LibriSpeech 0.8-1.8 st | VCTK 0.78, 0.46; LibriSpeech 2.07, 1.97 | 1 of 4 |
| resonance SDC: VCTK 3.0-4.0, LibriSpeech 3-6% | 3.20, 3.79; 3.84, 4.10 | yes |

## What changed in the app (superseded by the lead decision below)

`app/src/lib/voicequality.ts`: `VQ_BAND_DB.weight` 10.9 → 3.2 dB; breathiness stays 2.74 dB. `VQ_BAND_PROVISIONAL` is per measure (weight true, breathiness false). The "How this is measured" sentence now says "The weight size is provisional." (`provisionalNote()`). Card states, the baseline of 3 and the pitch gate are unchanged. With a 3.2 dB band, more weight changes read Higher or Lower, and the weight chart's scale narrows.

## Limits
- Neither corpus is a phone. Weight rests on one corpus (LibriSpeech home microphones); the studio check failed for lack of frames, which is why it stays provisional.
- Same day is not different days; the app applies the band across days.
- LibriSpeech M has outlying pairs (robust SDC 1.34 against 2.28 dB); the registered SD-based figure is used.
- VCTK Rainbow takes (about 35 s, read sentence by sentence) rarely reach the app's 150 corrected weight frames. The app fixture's continuous Rainbow read gives 456. Short or choppy reads may often be suppressed in the app too; not tested here.

## Lead decision after scoring (2026-12-18)

The same-day study (commit 4b438a1) was scored correctly under its registration, but it answers the wrong question for the app. The weight and breathiness card compares a recording with a baseline from earlier days on the same setup, so its noise band must include day-to-day variation. Same-day repeats leave that out: for pitch the same-day SDC was 0.5-2.0 st against 3.32 st across sessions, so day-to-day variation is large. Applying the same-day weight band (3.2 dB) would raise false "Higher/Lower" readings.

Decision:
- Weight band goes back to 10.9 dB (the cross-session SDC, which includes device changes and is conservative), provisional.
- Breathiness stays 2.74 dB and goes back to provisional for the same reason.
- `app/src/lib/voicequality.ts` keeps the per-measure provisional mechanism, both on; the "How this is measured" text says "The sizes are provisional."
- The same-day figures above stay as results, not as app bands.

Later work: the correct band (same device, different days) is not measured yet. It needs same-device multi-day data, e.g. the pilot or Common Voice sessions filtered to one device fingerprint via the private tables.
