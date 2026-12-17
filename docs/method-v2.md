# Method 2: resonance by fuse (lead decision, 2026-12-15)

## Decision
The app's resonance scale switches from m0avg (method 1) to **fuse**, the BLUE blend of m0avg and HSTW (`crates/dsp/src/m3b.rs`). fuse beat m0avg by the pre-registered rule on all three locked test sets: synthetic, LibriSpeech and Common Voice (`bench/RESULTS_v3.md`). HSTW alone passed only on synthetic. Frozen models: `data/m3b/models_real_dev.json` (sha256 `3ca7d2fc…dfe4`), minimum token duration 0.04 s, unweighted fuse (not fusew).

## What changes

### 1. DSP (Rust, wasm)
- Opt-in: `Request.method` (default 1). Every push to main rebuilds the wasm and deploys the site, so method 1 output stays byte-for-byte as today until the app and the pipeline pass `method: 2`. The fuse code sits inside `analyze`, so the wasm path and the cue pipeline (`crates/pipeline/src/process.rs`) run identical code.
- `analyze` keeps its current outputs and adds the fuse scale from the same reading:
  - vowel intervals from the alignment become `TokenIn`s;
  - `tokens::extract_tokens(pcm, fs, tokens, 0.04)`;
  - `Models::full(tokens, 100, seed)` on the embedded models (`include_str!`, as `norms.rs` does).
- `formants.scale` = exp(fuse). `scale_ci95` comes from the bootstrap: the fuse variance from `sd_m0`, `sd_hs`, `corr` and `lam` is `lam^2 sd_m0^2 + (1-lam)^2 sd_hs^2 + 2 lam (1-lam) corr sd_m0 sd_hs`, and the interval is exp(log s ± 1.96 sd).
- `criterion` becomes `"fuse"`. The m0avg value stays in the output as `scale_m0avg`, for diagnostics only.
- Too few usable tokens for HSTW: fall back to m0avg only, with `criterion: "m0avg"`. The app shows that reading as usual; it is never mixed into a fuse trend without the method note.
- Tests:
  - native: fuse on the synthetic speaker matches `m3b apply` on the same tokens to 1e-6;
  - the existing API test bounds (within 4% of truth; CI contains the estimate) still pass;
  - `m0avg_matches_reference` is unchanged.

### 2. App (TypeScript)
- `METHOD_VERSION = 2`. Every new session records it as provenance. There is no recompute flow, no "older method" state and no chart break: there are no real users yet, so nothing is stored from method 1 (AGENTS.md, "No real users yet").
- `SDC_SCALE_REL = 0.0508`: fuse's cross-session SDC on the Common Voice locked test. It is the larger of the two real-corpus values (LibriSpeech 3.54%). Common Voice's mixed home devices are closest to how the app is used, so this choice is conservative.
- Remove the 2-semitone pitch flag (`F0_FLAG_ST`, `f0Flagged`, the note in Progress). Owner, 2026-12-15: "let's allow those sessions". fuse removes most of the pitch bias (synthetic F0 slope +0.004 against +0.037).

### 3. Reference voices
`reference.json` scales come from method 1 (`data/cues/*.speakers.v1.jsonl`, which also carry the v1 F0 floor-lock artefact). Re-extract LibriSpeech and VCTK with `method: 2` on GitHub Actions (`extract-cues.yml`, sharded as for v2) into new **v3 tables** (`*.speakers.v3.jsonl`), and build the map from those. Common Voice v2.1 is re-extracted the same way for the M3 fit. Until that lands, the app does not ship method 2, so the map never mixes methods.

### 4. Downstream
- M3 is fitted on fuse scale (cues v2.1 regenerated with method 2).
- The pitch SDC and multi-session alerts are derived after the switch, on dev Common Voice speakers with at least 2 sessions (not in the v3 draw).

## Order
1. DSP and native tests.
2. Reference re-measure (Actions).
3. App constants and flag removal.
4. One release with all three. Browser parity check: the same fixture gives the same scale natively and in the worker.
