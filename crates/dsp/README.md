# vocalotl-dsp: measurement core

Dependency-free Rust crate (native and `wasm32-unknown-unknown`). Ported from the M0 spikes
(`spikes/formants/estimators.py`, `spikes/formants-real/`), with parity tests against them.

| Module            | Content                                                                                                                                                                                                                                                                |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `resample`        | rational polyphase resampler, bit-for-bit scipy `resample_poly` (Kaiser 5)                                                                                                                                                                                             |
| `lpc`             | Hann/Praat-Gaussian windows, autocorrelation LP, Burg, DAP (order 10, EM-IS), Aberth root solver, poles to F/BW                                                                                                                                                        |
| `formants`        | per-token tracker: 2 x ceiling resampling, 50 Hz pre-emphasis, 25 ms / 10 ms frames, middle 70% of the token; ceiling grid 4500..6500                                                                                                                                  |
| `hum`             | mains hum (50/60 Hz and harmonics 1 to 4): Thomson multitaper harmonic F-test in the pauses, multitaper line removal (`docs/research/f0-gating-hum.md`)                                                                                                                |
| `f0`              | pYIN-style tracker (8 kHz, 60..500 Hz, 0.2 st bins, Viterbi with unvoiced state); median, p90 and SD of F0 **in semitones re 100 Hz** (`12 log2(f/100)`), plus median in Hz and voiced fraction                                                                        |
| `scale`           | Huber pooling (k = 1.345, MAD), speaker scale `s` (log F_ijv = log s + log mu_i(v) + e), bootstrap CI over tokens                                                                                                                                                      |
| `ceiling`         | `CeilingCriterion` trait (score per ceiling, weights over ceilings, frozen CI inflation). Default `AveragedFitCriterion` = M1 v2 `m0avg`; `FitCriterion` = the spike's "fit" argmin (benchmark `m0fit`). Swap by passing another implementation to `analysis::analyze` |
| `estimate`        | scale from the ceiling weights (`log s = sum w(c) log s(c)`), token bootstrap in log space, frozen inflation, effective number of ceilings                                                                                                                             |
| `norms`           | shipped ARPA vowel norms (`data/arpa_norms_m1v2.json`), used when a request has no `norms`                                                                                                                                                                             |
| `harmonics`       | H1, H2, H4, A3 at multiples of the tracked F0 and the Iseli-Alwan correction (z-domain and analog readings)                                                                                                                                                            |
| `cpps`            | Praat-compatible CPPS (`Get CPPS...` defaults), streamed                                                                                                                                                                                                               |
| `weight`          | per-token frames of H1*-H2*, H2*-H4*, H1*-A3*, plus the short-token Hillenbrand CPPS (`cpps_db`, kept, not Praat's)                                                                                                                                                    |
| `analysis`, `ffi` | one entry point: PCM + intervals + norms -> JSON                                                                                                                                                                                                                       |

## API

Rust: `analysis::analyze(pcm: &[f32], sample_rate, &Request, &dyn CeilingCriterion) -> Analysis`, or
`analysis::analyze_json(pcm, sample_rate, request_json) -> String`.

WASM (plain C ABI, no wasm-bindgen): `vl_alloc(n)`, `vl_free(p, n)`, `vl_analyze(pcm_ptr, n_samples, sample_rate,
req_ptr, req_len) -> result_ptr`, `vl_free_result(p)`. The result is `[u32 LE length][UTF-8 JSON]`. See
`bench/bench.mjs` for a complete JS caller.

Request JSON (`norms` may be omitted: the shipped ARPA norms are used and interval labels are matched case- and stress-insensitively, `ih1` = `IH`): `{"intervals":[{"label":"iy","start":1.20,"end":1.31}], "norms":{"iy":[F1,F2,F3 in Hz], ...},
"method":"dap"|"lp"|"burg", "order":10, "ceilings":[4500,...], "bootstrap":100, "seed":1, "min_dur":0.08}`.
Result: `f0{median_hz, median_st_re100, p90_st_re100, sd_st, voiced_frac}`, `formants{method, criterion, ceilings,
scores, ceiling_weights, n_eff_ceilings, ceiling (largest weight), scale, scale_ci95 (inflated, the default), scale_ci95_raw,
ci_inflation, norms ("request" or the shipped set), tokens_used, ...}`, `weight{...}` (see "Weight measures"). Extra request keys: `cpps` (default true), `cpps_fit` (`robust` default, `slow`, `ls`), `weight_frames` (list every frame).

## The speaker-scale method (M1 v2, frozen)

Pre-registered and scored in `bench/PREREGISTRATION_v2.md` and `bench/RESULTS_v2.md`; this crate runs exactly that method
(`bench/m1v2.py`, config `all|m0avg`). Do not change it without a new pre-registration.

- DAP order 10 at ceilings 4500 to 6500 Hz (the M0 grid, step 500), all vowels, log-linear scale model `log F = log s + log mu_v + e`.
- Averaged ceiling (`AveragedFitCriterion`): sigma(c) is the M0 fit score at ceiling c (1.4826 MAD of the residuals + 0.5 x missing share), N the
  token count, `w(c) = exp(-(N/2) log sigma(c)^2)` normalised, `log s = sum_c w(c) log s(c)` with `s(c)` the Huber pool at c. The reported
  ceiling is the one of largest weight. `FitCriterion` (argmin, `m0fit`) is kept.
- Interval: 95% percentile bootstrap over tokens (default 100 draws, as in the benchmark that calibrated the inflation factor), each draw refits the whole estimator (weights
  included), taken in log space and widened about `log s` by the frozen factor 1.95: `[s - k (s - lo), s + k (hi - s)]`. Both intervals are in
  the result: `scale_ci95_raw` and `scale_ci95` (inflated, the default). The factor is `infl["all|m0avg"]` of `bench/m1v2_frozen_params.json`
  (sha256 `447f2ee22858f4c58b80a62337605de75a11da6556ea9dcf175f51b8e00eea5b`), frozen by `bench/m1v2_freeze_params.py` in bench commit `e713b62` from
  dev cross-validation (smallest k giving 95% coverage); constant `FROZEN_INFLATION` in `src/ceiling.rs`.
- Diagnostics: `ceiling_weights` and `n_eff_ceilings = 1 / sum w^2` (dev median 1.02 to 1.10: the weights usually collapse onto one ceiling).
- Norms: `data/arpa_norms_m1v2.json`, ARPA vowels AA AE AH AO EH ER IH IY UH UW, from `mu_real["all|m0avg"]` of the same params file,
  fitted on the real DEV speakers only (bench-real run 48898000873, 72 speakers); provenance and the params sha256 are in the file. Norms are never
  derived from test speakers. Regenerate with `tools/gen_norms.py`.

Benchmark results (`bench/RESULTS_v2.md`, scored once on the v2 test seeds): synthetic slope 0.92 [0.88, 0.96], RMSE 0.037 [0.034, 0.040],
coverage 0.69 raw and 0.94 inflated; LibriSpeech smallest detectable change (SDC) 3.0% for one reading (the whole recording) and 2.1% for two readings
(within-sex ICC 0.96). The fixed 5500 Hz ceiling has slope 0.11 and RMSE 0.098.

Known limits: close vowels (IY, UW, UH and the synthetic i u o U e) lose F1/F2 in the tracker, which biases `s`
(dropping them, variant (b), was more accurate but less repeatable; not chosen); the truth the benchmark scores against is closed-glottis, so the
F1 raise of an open glottis is not in it; the measurement can only detect changes of about 3% per reading (2.1% with two), so smaller changes are noise.
F0 statistics are computed over the frames inside speech only (`F0Track::summary_gated`): `creak_frac` is the share of floor-locked voiced frames in speech, `hum_frac` the share of pause frames locked at the floor. The mains line found in the pauses is removed before the tracker runs (`hum::remove`); request fields `speech`, `pauses`, `gate_f0`, `f0_track`, result blocks `f0_variants` and `hum`.

### Parity with the benchmark

`tools/gen_m1v2_fixtures.py BENCH_DIR SHARD_DIR REAL_DEV_PKL tests/fixtures/m1v2.json` runs `bench/m1v2.py` on dev units only (synthetic dev records and the
real dev artifact; no v2 test data) and stores the log-F frames, the reference s, weights, scores, bootstrap draws and intervals.
`cargo test --release --test m1v2_parity -- --nocapture` checks s_hat within 0.2%, inflated CI bounds within 0.5% and weights within 1e-3, on the
same bootstrap index draws (numpy's generator is not reproduced; the crate's own SplitMix64 draws are used in the app). The test feeds the estimator the
benchmark's tracks, so it tests the averaging, pooling, bootstrap and inflation; the tracker itself is covered by `tests/parity.rs`.

## Parity fixtures

`python3 tools/gen_fixtures.py tests/fixtures CLIP.f32 CLIP.json` regenerates them from the spikes (numpy, scipy,
praat-parselmouth): the synthetic dev set (seed 1001, 3 speakers, F0 bands 0/2/4, 45 tokens) and 19 vowel tokens of a
15 s LibriSpeech clip (CC BY 4.0; MFA intervals, Praat F0). Audio is stored as float32 and the reference is computed
from those exact values. `cargo test --release -- --nocapture` prints the parity numbers.

## Build and bench

```
cargo test --release
cargo build --release --target wasm32-unknown-unknown     # simd128 via .cargo/config.toml
node bench/bench.mjs                                       # time per 10 ms frame in WASM (Node)
```

Known limits: Burg follows Praat's conventions (Gaussian window, 10 poles) but uses the crate's own resampler, so it
agrees with Praat only to about 0.2 to 0.5% (not exactly); F0 is offline (whole-utterance Viterbi), not streaming;
no Kalman smoother (the spike's recommendation was DAP without it).

WASM time (Node 22, `bench/bench.mjs`, 15 s clip, 19 tokens, 5 ceilings, DAP, m0avg, no bootstrap): 0.081 ms per 10 ms frame of audio
(121 ms in all); the 100-draw default bootstrap adds about 110 ms (500 draws: about 540 ms) (the averaged estimator refits all ceilings per draw; `fit` took 214 ms in total).

## Weight measures (H1*-H2*, H2*-H4*, CPPS)

Method. Per formant-tracker frame (25 ms every 10 ms, middle 70% of each vowel token; frames with a tracked F0 of 60..500 Hz) a Hann
window of max(25 ms, 3 periods), 4x zero padding; H1, H2, H4 are the highest peaks within k F0 +- 0.1 F0 (parabolic interpolation in dB),
with F0 refined from the H1 and H2 peaks; A3 is the highest peak within F3 +- F0/2. Iseli-Alwan correction (Iseli, Shue and Alwan 2007,
JASA 121:2283): the gain that each of F1..F3 (frequency and bandwidth from the DAP poles of the same frame, at the ceiling the scale
estimator chose) adds at the harmonic, relative to 0 Hz, is subtracted. Default reading: two-pole z-domain resonance at the formant sample
rate (`iseli-alwan-2007-z`); the s-domain reading is implemented too and differs by at most 0.3 dB here (it cancels mostly in H1*-H2*).
The formulas are written from the paper's resonance model; I did not have the paper or VoiceSauce here to compare coefficients.
Result `weight`: `h1h2_star_db`, `h2h4_star_db`, `h1a3_star_db` (medians over all voiced vowel frames), `h1h2_db_uncorrected` (kept; now the
frame median), `h2h4_db_uncorrected`, `n_frames`, `n_frames_corrected`, `formant_ceiling_hz`, `correction`; per frame with `weight_frames`.

Validation, synthetic (`tests/weight_synth.rs`, 5 vowels x F0 100..300 x source H1-H2 of 3 and 9 dB, H2-H4 4 dB; analog resonator
cascade F1..F3 plus F4, F5 unknown to the correction). Worst |error| of H1-H2 against the source: uncorrected 24.4 dB; corrected with the
true formants 0.18 dB (analog reading 0.32; H2-H4 0.73); corrected with the crate's tracked formants 0.71 dB at F0 100 Hz, 4.1 at 150,
5.0 at 200, 9.9 at 250, 8.2 at 300. The correction itself meets the 1 dB target; the formant tracker does not at F0 >= 150 Hz (the lowest
three poles include spurious wide ones, and LP bandwidths are biased: the same limit as the formant measurement). Real-speech reference values (VoiceSauce) could not be run here.

CPPS (`cpps.rs`) follows Praat 6.4 `To PowerCepstrogram` (60 Hz, 2 ms, 5000 Hz, 50 Hz) and `Get CPPS` defaults (trend before smoothing,
20 ms, 0.5 ms, 60..330 Hz, parabolic, trend 1..50 ms, exponential decay, fit "Robust slow") from Praat's source/manual: Gaussian 100 ms window,
power cepstrum of the log spectrum, per-frame trend subtracted and clipped at 0 dB, interpolated moving averages in power, trend refit,
peak above trend. Note Praat's trend range 0.001-0.05 and the 100 ms window: it cannot run on a single short vowel.
Result: `cpps_praat_vowels_db` (mean over the frames centred in the vowel tokens, the only frames computed: `cpps::cpps_within`, bit-identical to the full run on those frames), `cpps_praat_vowels_frames` (the finite 2 ms frames behind it), `cpps_praat_fit` (the whole-recording value, Praat's own number, is no longer in the result; `cpps::cpps` still computes it); `n_frames_h2h4_star` and `n_frames_h1a3_star` count the frames behind the other two weight measures (H1*-A3* needs a peak near F3);
`cpps_db` is the old per-token Hillenbrand value, not comparable to Praat. The fit defaults to Praat's fast "Robust" (Praat's own
"Robust" and "Robust slow" differ by about 0.6 dB, so the label matters); `cpps_fit: "slow"` is Praat's default.
Agreement with Praat (`tests/cpps_praat.rs`, LibriSpeech clip, 3 s pieces): median |diff| 0.033 (robust), 0.047 (slow), 0.028 (ls) dB,
max 0.073. Wider check, 24 LibriSpeech dev-clean utterances (8 speakers, `tools/validate_cpps.py`): crate minus Praat, median diff +0.02 dB (all three fits), median |diff| 0.03, r = 0.985 to 0.988, max |diff| 1.0 to 1.2 dB, all from one 2.1 s utterance (84-121123-0000: 4.97 vs Praat 6.14; short clips are the least stable; cause not isolated, probably frame layout at the edges); the other 23 are within 0.4 dB.
Native/browser parity: `examples/parity_dump.rs` runs every WASM entry point natively on `app/tests/fixtures/fixture.wav` (16 kHz and a 48 kHz copy); `tests/parity_golden.rs` keeps the committed reference `app/tests/fixtures/parity/golden.json` equal to the native output, and `app/src/lib/parity.test.ts` compares the built WASM with it field by field (tolerances in `app/src/lib/paritycompare.ts`; numbers in `docs/research/m1b-measurement-integration.md`). Regenerate with `app/scripts/update-parity.sh`.
Remaining gap: the crate resampler vs Praat's. Cost (WASM, Node, 15 s): no CPPS 128 ms; with CPPS robust 667 ms; robust slow 8.3 s. H1*/H2*/H4* add about 7 ms.

Limits. Absolute H1*-H2* and CPPS depend on device and processing (phones high-pass and compress; Penney et al. 2021): compare only against
the user's own baseline at matched F0 and level (`docs/research/voice-quality.md`); no clinical cut-offs. Correction accuracy is bounded by the
formant tracker (above). Praat's CPPS needs >= 100 ms and is meant for running speech or sustained vowels.
Data: LibriSpeech dev-clean (CC BY 4.0, speakers 84, 777, 1673, 1988, 2035, 2086, 2277, 7976) for validation, the existing fixture clip for tests.

## Audio checks (`src/checks.rs`, WASM `vl_check`, `vl_quality`, `vl_resample`)

Ported from the M0 mic-test page: level, clipping, noise floor and SNR, gate, gain pumping in pauses, band limit and the iOS Voice Isolation signature, with tests including the stored real-device spectra. The limits marked PROVISIONAL in the file are not yet derived from the benchmark; every report carries `thresholds.provisional`.
