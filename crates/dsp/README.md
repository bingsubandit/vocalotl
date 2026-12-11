# vocalotl-dsp: measurement core

Dependency-free Rust crate (native and `wasm32-unknown-unknown`). Ported from the M0 spikes
(`spikes/formants/estimators.py`, `spikes/formants-real/`), with parity tests against them.

| Module | Content |
|---|---|
| `resample` | rational polyphase resampler, bit-for-bit scipy `resample_poly` (Kaiser 5) |
| `lpc` | Hann/Praat-Gaussian windows, autocorrelation LP, Burg, DAP (order 10, EM-IS), Aberth root solver, poles to F/BW |
| `formants` | per-token tracker: 2 x ceiling resampling, 50 Hz pre-emphasis, 25 ms / 10 ms frames, middle 70% of the token; ceiling grid 4500..6500 |
| `f0` | pYIN-style tracker (8 kHz, 60..500 Hz, 0.2 st bins, Viterbi with unvoiced state); median, p90 and SD of F0 **in semitones re 100 Hz** (`12 log2(f/100)`), plus median in Hz and voiced fraction |
| `scale` | Huber pooling (k = 1.345, MAD), speaker scale `s` (log F_ijv = log s + log mu_i(v) + e), bootstrap CI over tokens |
| `ceiling` | `CeilingCriterion` trait; default `FitCriterion` = the spike's "fit" score. Swap by passing another implementation to `analysis::analyze` |
| `weight` | H1-H2 (uncorrected; TODO Iseli/Alwan correction) and CPPS (approximate, not yet checked against Praat) |
| `analysis`, `ffi` | one entry point: PCM + intervals + norms -> JSON |

## API

Rust: `analysis::analyze(pcm: &[f32], sample_rate, &Request, &dyn CeilingCriterion) -> Analysis`, or
`analysis::analyze_json(pcm, sample_rate, request_json) -> String`.

WASM (plain C ABI, no wasm-bindgen): `vl_alloc(n)`, `vl_free(p, n)`, `vl_analyze(pcm_ptr, n_samples, sample_rate,
req_ptr, req_len) -> result_ptr`, `vl_free_result(p)`. The result is `[u32 LE length][UTF-8 JSON]`. See
`bench/bench.mjs` for a complete JS caller.

Request JSON: `{"intervals":[{"label":"iy","start":1.20,"end":1.31}], "norms":{"iy":[F1,F2,F3 in Hz], ...},
"method":"dap"|"lp"|"burg", "order":10, "ceilings":[4500,...], "bootstrap":500, "seed":1, "min_dur":0.08}`.
Result: `f0{median_hz, median_st_re100, p90_st_re100, sd_st, voiced_frac}`, `formants{method, criterion, ceilings,
scores, ceiling, scale, scale_ci95, tokens_used, ...}`, `weight{h1h2_db_uncorrected, cpps_db, n_tokens}`.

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
