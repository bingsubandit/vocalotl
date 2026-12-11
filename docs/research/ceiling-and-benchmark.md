# Formant ceiling selection and the realistic benchmark (M1 research, 2026-12-11)

This is the researcher's conclusion, adopted by the lead as the M1 plan. Sources are listed at the end.

## 1. Ceiling method

### Why the current criterion is noisy
- The M0 criterion is the argmin of the residual MAD over 5 ceilings (`spikes/formants/run.py:47-66`). It is not a likelihood.
  - The data change with the ceiling: the audio is resampled to 2c, and different poles get labelled F1 to F3.
  - So the scores at different ceilings are not comparable.
- Over a nearly flat objective, the argmin follows noise. That fits the real-voice result: selected ceilings spread over 4500 to 6500 Hz, and fixed ceilings were as consistent or more.

### Method A (recommended): the ceiling scales with the speaker
- Ceiling: `c = c_ref * kappa_v * s_hat`.
  - `kappa_v` is a per-vowel factor; vowel identity comes from alignment.
  - The ceiling is never driven by F0 or gender.
- Derivation (scale equivariance):
  - If a voice is the reference tract with every formant scaled by s, analysis at ceiling `c_ref * s` on audio resampled to `2 * c_ref * s` reproduces the reference's normalised pole pattern. Only the harmonic sampling differs.
  - So `s_hat(x_s) = s * s_hat(x_ref)`, and the s-dependent bias of a fixed ceiling goes away to first order. This is the minimum-risk equivariant (Pitman) argument for a scale family.
  - A fixed ceiling changes how many formants fall under it as s changes. That is a consistent bias, which consistency checks cannot see.
- Algorithm (fixed-point iteration):
  1. Start from `s0 = 1`.
  2. Set `c = c_ref * kappa_v * s_k`, refit, and take the Huber-pooled `s_{k+1}`.
  3. Stop when the change is below 0.2%, usually after 2 to 4 iterations.
  - Also run from `s0 = 0.85` and `1.15`, and report any disagreement: there may be several fixed points at high F0, and an F0-driven overestimate of s raises the ceiling (feedback).
- Literature support:
  - Escudero et al. 2009 chose ceilings per speaker and per vowel. Median ceilings were 1.186 times higher for women than men, which matches a ceiling proportional to s: our VCTK M/F ratio of s is 0.86, i.e. 1.16 times.
  - The vowel effect was as large as the sex effect: /i/ over /u/ was 1.22 times. Hence `kappa_v`.
  - Praat's 5000 / 5500 / 8000 Hz for men / women / children is the same scaling done by hand.

### Method B (challenger): hierarchical model averaging
- Prior: `log c = log(c_ref * kappa_v * s_hat) + eta`, with `eta ~ N(0, tau^2)`, and `tau` fitted on dev data (empirical Bayes).
- Pseudo-likelihood per ceiling: `-(N/2) * log sigma_hat^2_within-vowel(c)` (Escudero).
- `s_hat` is the posterior-weighted average of `s_hat(c)` over a log grid of plus or minus 20% in 4% steps.
- With `tau = 0`, B is the same as A. Choose A unless the dev data give a `tau_hat` clearly above 0.

### Expected effects
- A: about the variance of a fixed ceiling, with the bias slope (`s_hat` against `s_true`) near 1.
- Free argmin: low bias on all-pole data but high variance on real voices.
- B lies between the two.

### Rejected
- AIC/MDL order selection: speech is not an AR process, and the data change with the order.
- Any prior on s or the ceiling that depends on F0 or sex: it would push trans users towards cis norms.
- Smoothness-based choice per token (Fast Track, FormantPath): no likelihood derivation, and the same noise problem.

## 2. Realistic generator: VocalTractLab, via its tube interface

### Feasibility
- `pip install vocaltractlab-cython==0.0.17` gives VTL API 2.4.2 (GPL-3.0) with the JD3 speaker bundled. It runs headless on Linux.
- Speed: 0.5 s of 44.1 kHz audio takes 0.2 to 0.9 s of CPU.
- The GPL is acceptable because the benchmark code never ships in the app. Keep it under `bench/`, with a licence note.

### What it simulates
- Time-domain transmission-line synthesis of the vocal tract plus nasal cavity, sinuses and subglottal system, with the geometric glottis.
- So source-tract interaction comes from the simulation itself, and velum opening adds nasal coupling.

### Use the tube route, not the anatomy route
- `set_anatomy_from_age` deletes the stored vowel shapes, and the reused shapes then close the tract.
- Instead:
  - Take the JD3 vowel tubes from `tract_state_to_tube_state`.
  - Scale the section lengths with a pharynx factor `k_p` and an oral factor `k_o`. Mean tract length 13 to 19 cm; `log(k_p/k_o)` with an sd of about 5% (Fitch & Giedd 1999).
  - Synthesise with `synthesis_add_tube`.

### Truth
- CHANGED 2026-12-11 (lead): the oral chain-matrix truth failed its 1% gate against VTL's own transfer function (worst 10.7%, `bench/vtlgen/GATE-NOTES.md`). Truth is now measured on the TDS model that synthesises the audio, because the estimator must recover the resonances present in the audio, including glottal and subglottal coupling; the chain matrix remains only the labelling prior. Gate A was redefined to test the measurement (pulse-train prediction and an independent noise method), since TDS and VTL's transfer function differ by 1 to 5% internally. Details and results: `bench/README.md`.
- Original text:
- Use a frequency-domain chain-matrix transfer function (Sondhi & Schroeter 1987) for the oral tract with the velum closed.
- Gate: it must match VTL's `tract_state_to_transfer_function` on JD3 at k = 1 within 1% for F1 to F3. If it does not, stop and report.
- `s_true` is the geometric mean of (true F / reference F). Also report against tract length.

### Fallback
- A Kelly-Lochbaum tube model with an LF source.

## 3. Benchmark design and metrics

### Design
- Fully crossed factors: tract length in 6 bins over 13 to 19 cm, and five F0 bands from 100–150 up to 300–350 Hz. Each tract is reused in every F0 band.

### Nuisance factors
- F0 contour: declination plus accents of 2 to 4 semitones.
- Lung pressure: 6000 to 12000 dPa.
- Voice quality from pressed to breathy, and aspiration from -40 to -10 dB.
- Velum opening of 0.1 to 0.4 cm² on 30% of tokens.
- Coarticulated CVC transitions.
- Channel factor: resampling to 16 kHz, a room impulse response, and 15 to 40 dB SNR.

### Metrics
Let `e = log s_hat - log s_true`. All metrics get bootstrap confidence intervals over speakers.
- Bias: mean e per cell, and the slope of e on `log s_true`. The slope is the consistent-bias detector.
- Spread: sd of e per cell, and RMSE.
- Test-retest: ICC(2,1) and the median `|s_A / s_B - 1|` over disjoint token halves.
- F0 slope: `log s_hat` on `log F0` with the tract fixed. Here the ideal really is 0.
- Coverage of the 95% bootstrap interval.

### Norms and real-voice bias check
- Estimate the vowel norms from the synthetic dev speakers, not from an oracle.
- Real-voice bias check with WORLD:
  - Warp each test voice's spectral envelope by alpha in {0.9, 0.95, 1.05, 1.1} with F0 kept, and expect `s_hat_warped / s_hat ≈ alpha`.
  - Shift F0 with the envelope kept, and expect `s_hat` not to move.

## 4. Evaluation protocol

### Synthetic
- Dev and test are disjoint in vowels, seeds and draws of the non-uniform scaling.
- Use JD2 as the test base speaker if it can be obtained.

### Locked before any test scoring
- The generator, the truth code, the metric script and the manifest hash.

### Real data
- The M0 real test speakers (28 VCTK, 32 LibriSpeech) helped choose DAP and the M0 criterion, so they are no longer held out. They become M1 dev data, together with the 12 VCTK norm speakers.
- Draw a fresh locked test set before any computation, with a seed and a committed list: about 30 of the unused VCTK speakers, plus about 30 speakers from LibriSpeech dev-clean or test-other.

### Tuning and scoring
- `c_ref`, `kappa_v` and `tau` are tuned on dev only.
- Pre-register the expectations before scoring. For example:
  - the bias slope of A is closer to 1 than that of fixed 5000 Hz;
  - the ICC of A is at least that of a fixed ceiling.
- Score the test set once per change.

## 5. Implementation order

1. `bench/vtlgen/`: pin `vocaltractlab-cython==0.0.17`, extract the tubes, scale them, schedule the glottis parameters, synthesise, and write WAV plus truth JSON.
2. The chain-matrix truth and the 1% gate against VTL at k = 1. Stop if the gate fails.
3. The design manifest: the factorial cells, dev and test seeds, the vowel split and the JD2 check.
4. Freeze and commit, then generate on GitHub Actions (about 18k s of audio, roughly 2 CPU-hours).
5. Methods in the harness, all with DAP order 10:
   - fixed 5000 and 5500 Hz;
   - the M0 "fit" argmin;
   - Escudero's within-vowel log variance;
   - method A;
   - method B.
6. Tune on dev, and pre-register the expectations.
7. Draw and commit the fresh real test list.
8. Score once: the synthetic test, the real test, and the WORLD warp and F0-shift checks.
9. Report, then port the winning method into `crates/dsp/`.

## Open questions
- Whether JD2 is obtainable.
- The nasal and sinus cavities do not scale with the speaker.
- Whether `s_true` should be acoustic (from the transfer function) or geometric (tract length).
- How trustworthy WORLD warping is as ground truth.

## Sources
- Escudero et al. 2009, https://www.fon.hum.uva.nl/paul/papers/BPEP_vowels53_pic.pdf
- Shadle, Nam & Whalen 2016, https://pmc.ncbi.nlm.nih.gov/articles/PMC4752539
- Weenink 2015, https://www.fon.hum.uva.nl/archive/2015/icphs/2015-icphs-Weenink.pdf
- Praat FormantPath, https://www.fon.hum.uva.nl/praat/manual/Sound__To_FormantPath__burg____.html
- Barreda 2021 (Fast Track), doi:10.1515/lingvan-2020-0051
- vocaltractlab-cython, https://github.com/paul-krug/vocaltractlab-cython
- Sondhi & Schroeter 1987 (chain-matrix tube model); Fitch & Giedd 1999 (vocal-tract growth)
