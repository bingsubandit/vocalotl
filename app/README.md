# app: the vocalotl web app (M4, first step)

A static in-browser app: record the Rainbow Passage, check the audio, measure pitch and resonance, and see yourself on a
pitch x resonance map among reference speakers. No server; recordings and sessions stay in the browser (IndexedDB).
Live: https://bingsubandit.github.io/vocalotl/ (GitHub Pages, deployed from `main` by `.github/workflows/pages.yml`).

## What it does

1. Raw capture (`echoCancellation`, `noiseSuppression`, `autoGainControl` and `voiceIsolation` off), or upload a file.
2. Sound check at the start of a session (about 9 s: silence, a held vowel, silence), then the passage; both are checked
   (`crates/dsp/src/checks.rs`: level, clipping, noise and SNR, gating, gain pumping, band limit, Voice Isolation signature),
   each problem with a plain-language fix and its effect on the numbers.
3. The aligner (`crates/align`, WASM) finds the vowels; `crates/dsp` (WASM) gives F0 median, upper range (p90) and
   variability, and the resonance scale `s` with its 95% range. Numbers are shown with what they mean and how sure we are.
4. Map: reference speakers from `data/cues/` (DEV folds of `data/splits/m3_speakers.json` only, never the locked test
   fold; marker shapes and labels, no gendered colours) and your point with the range of `s`.
5. Sessions in IndexedDB; export and import as a JSON file (audio is not included). No sync yet.
6. Gender prediction: not ready (M3). `src/lib/prediction.ts` holds the `Predictor` interface; the app shows "prediction
   coming soon". The M3 model plugs in with `setPredictor`.

## Uncertainty

- Scale `s`: the dsp bootstrap over vowel tokens, inflated by 1.95 (`bench/RESULTS_v2.md`). With few usable tokens the interval is wide and can be skewed:
  on the synthetic fixture the raw bootstrap was 0.967 to 1.129 around 0.988 (upper tail 7x the lower), inflated to 0.948 to 1.281. The skew comes from the
  data and the estimator, not from the app (a 16 kHz to 48 kHz to 16 kHz round trip gives the same numbers; the real-voice dsp fixture with 6 tokens is skewed too).
- Median F0: a moving-block bootstrap over the F0 track (`src/lib/bootstrap.ts`): 0.5 s blocks (pitch is correlated over about a phrase; stated, not tuned), 1000 resamples,
  95% percentile interval. The track comes from `vl_f0_track`, the same track the dsp summary uses.
- Tokens: the dsp drops vowels shorter than 80 ms (`min_dur`, the value that built the reference tables), so a brisk read keeps a third of the intervals (37 of 105 on the
  fixture; 76 at 50 ms with nearly the same `s`). The app keeps the default for consistency with the reference tables.

## Provisional thresholds

Every audio-check limit (`crates/dsp/src/checks.rs`, `THRESHOLDS_JSON`, shown to the user as "provisional") and the passage
limits (`src/lib/quality.ts`, `PASSAGE_LIMITS`) are spike-level hand choices, not yet derived from how much each problem
shifts the measures (`docs/plan.md`, "check every recording"). Band-limit, digital-zero and tilt bounds have stated
derivations; they are checked on the stored real-device spectra of `spikes/raw-audio/device-results/`.

## Stack (lead decision, Dec 12)

Vite + TypeScript (strict) + Svelte 5 runes, static build. AudioWorklet capture; alignment and analysis in a Web Worker
(`src/lib/worker.ts`). SVG for the map with d3-scale, d3-zoom, d3-delaunay and d3-contour (`docs/design-spec.md`, "Map v2"; frame time measured in `e2e/map.spec.ts`: no canvas needed). `idb` for storage. Vitest (+ Testing Library) and Playwright.
Own small design system in `src/design/` (tokens, light and dark, WCAG AA, Bits UI headless primitives); see its README.

## Build and test

```
(cd ../crates/dsp && cargo build --release --target wasm32-unknown-unknown)   # the dsp WASM is built from source
npm ci
npm run dev            # prepare-data copies WASM, model, passage and the reference table into public/data (gitignored)
npm run check          # svelte-check
npm test               # vitest: unit, component, pipeline on the fixture (needs public/data from prepare-data)
npm run build && npm run e2e   # Playwright against `vite preview`; E2E_BASE_URL=<url> runs it against a deployed page
```

Fixture: `tests/fixtures/fixture.wav` (1.4 MB, synthetic: Piper TTS, LJ Speech voice, public domain, made by
`make_fixture.py`; the one audio file in git, small and not a person's voice). The e2e microphone test plays it through
Chromium's fake capture device. It is 16 kHz, so the band-limit check correctly flags it, and the test expects that.
