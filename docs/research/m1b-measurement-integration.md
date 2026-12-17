# M1b measurement integration: weight and CPPS, Rust to stored session

Status 2026-12-17. Store only: nothing new is shown (no approved mockup). Plan section: "M1b Measurement integration".

## Trace of each measure

| Measure | Rust | WASM JSON field | App | Stored | Shown |
|---|---|---|---|---|---|
| H1\*-H2\*, H2\*-H4\*, H1\*-A3\* (median over voiced vowel frames, Iseli-Alwan corrected) | `weight.rs`, `analysis.rs` | `weight.h1h2_star_db`, `h2h4_star_db`, `h1a3_star_db`, frame counts `n_frames_corrected`, `n_frames_h2h4_star`, `n_frames_h1a3_star` | `voice.ts` `voiceMeasures`, called from `analyzeRecording` (worker) | `Session.result.voice.weight` | no |
| CPPS, Praat 6.4 defaults, "Robust" fit | `cpps.rs` | `weight.cpps_praat_vowels_db`, `cpps_praat_vowels_frames`, `cpps_praat_fit` | same | `Session.result.voice.cpps` | no |

Before this change `analysis.ts` passed `cpps: false`, so CPPS was never computed in the app. The weight measures were always computed by the dsp but dropped by the app. `cpps_db` (the per-token Hillenbrand value) is not stored: it is not Praat's.

CPPS choice: the crate's Praat-compatible implementation (median |diff| to Praat 0.03 dB on LibriSpeech pieces, `crates/dsp/README.md`) with Praat's fast "Robust" fit; "Robust slow" (Praat's default) costs about 6 times more (8.3 s against 0.67 s on 15 s of audio, README). The name and fit go into every result (`voice.cpps.method` = `praat-6.4-compatible`, `voice.cpps.fit` = `robust`). Only the vowel reading exists (lead decision 2026-12-17): the mean CPPS over frames centred in the vowel tokens, the definition of `cpps_praat_vowels_db` in the cue tables and the M3 model (the app and `crates/pipeline` run the same `analysis.rs` code with the same Robust fit). Only those frames and their smoothing neighbours are computed (`cpps_within`), which gives the same frame values bit for bit as the full run (`tests/cpps_praat.rs`); the whole-recording reading (Praat's number) was dropped. On the fixture the new value equals the old full-run vowel value exactly (15.108931691484585 dB).

## What is stored

`Session.result.voice` (`app/src/lib/voice.ts`): per reading `value` (dB, or null), `unit`, `usable` (frames), `tier` (always `measured`), `suppressed` (reason or null); the method names; the formant ceiling of the correction; a stated limit (`trackerWorstErrorDb`: the synthetic worst-case error of the corrected H1-H2 at this pitch, 0.71 dB at 100 Hz up to 9.9 dB from 250 Hz, `crates/dsp/README.md`); the median F0 and the ids of the passage problems of the take (`conditions`).

Rule (measured / interpreted / actionable): every reading is stored as *measured* only. None is interpreted (no listener evidence, `docs/research/voice-quality.md` section 2) or actionable (no evidence yet that it responds reliably to the intended change). A reading is stored without a value, with the reason, when the dsp could not compute it (`not-computed`), when no pitch was tracked (`no-pitch`, harmonics need F0), or when fewer than `VOICE_LIMITS` frames stand behind it (`too-few-frames`: 150 frames of 10 ms for weight, 1000 frames of 2 ms for CPPS). Those two limits are provisional, hand-picked like `PASSAGE_LIMITS`; the Rainbow Passage fixture gives 456 weight frames and 4255 CPPS frames. A retry hint per reason exists in `RETRY_HINT` for the day something is shown.

Not decided here, needs the owner or a pre-registration: no uncertainty interval is stored for the weight measures (the dsp returns medians only), only the stated limit; no pitch above which weight is withheld (the tracker error is a limit, not an unusable condition). Matched pitch, level and vowel, and same device, are conditions for any comparison between two takes; the comparison itself is not built (no `change.ts` rule uses these fields, so no progress claim can come from them).

## Native/browser parity

Test: `app/src/lib/parity.test.ts` (runs in `npm test`, so in the `pages` workflow). The built `dsp.wasm` is run in Node on `app/tests/fixtures/fixture.wav` (synthetic, `make_fixture.py`) with the request the app builds from the aligner's intervals (`request.json`, checked against today's aligner by the test), once at 16 kHz and once as a 48 kHz copy that the app resamples first. Every number of `check`, `analyze` (pitch, resonance with interval, weight, CPPS, per-frame F0 track), `quality`, the F0 track, and the resampler output is compared with `golden.json`, written by `crates/dsp/examples/parity_dump.rs` (native). `crates/dsp/tests/parity_golden.rs` fails if the native code no longer gives the golden, so the chain is native = golden = WASM. Regenerate with `app/scripts/update-parity.sh` after a deliberate dsp change. The test also proves it can fail (0.01 dB in a weight measure or CPPS, one frame fewer).

Tolerances (`app/src/lib/paritycompare.ts`) and the worst difference seen (native x86-64 with glibc libm; WASM with the crate's libm):

| Field | Tolerance | Worst seen |
|---|---|---|
| counts (frames, tokens, voiced frames, sample counts, `n_frames*`, `cpps_praat_*_frames`) | exact | 0 |
| weight and CPPS in dB (`h1h2_star_db`, `h2h4_star_db`, `h1a3_star_db`, uncorrected, `cpps*`) | 1e-6 dB | 4.2e-12 dB (H1\*-A3\*); CPPS 1.4e-14 dB |
| F0 per frame (`f0_track`, f32) | 1e-3 Hz | 1.5e-5 Hz |
| F0 track inside `analyze` (printed with one decimal) | 0.1 Hz | 0 |
| resampled samples (f32) | 1e-6 abs + 1e-6 rel | 2.3e-9 |
| everything else (pitch statistics, scale, intervals, ceiling weights, check and quality values) | 1e-9 abs + 1e-8 rel | 5.7e-11 relative (ceiling weights) |

Measured differences are a few units in the last place, grown to 1e-10 by long chains (formant tracker, bootstrap). All four weight and CPPS values and their frame counts are present and finite on the fixture, so equality is not two NaNs.

## Cost of CPPS in the analysis path

Node 22, 4-core dev box (not a phone), the 44.1 s fixture, WASM `analyze` call, median of 5 runs after one alignment (the aligner took 1.1 s):

| | median | min | max |
|---|---|---|---|
| `analyze`, `cpps: false` (weight measures included, always computed) | 865 ms | 839 ms | 1050 ms |
| `analyze`, `cpps: true`, "Robust" fit, vowel frames only | 1111 ms | 1076 ms | 1191 ms |
| first version, CPPS over the whole recording (replaced) | 2265 ms | 2220 ms | 2653 ms |

Vowel-only CPPS adds about 0.25 s (alignment 1.1 s plus analysis 1.0 s to 1.3 s, +12%); the first version, over the whole recording, added 1.28 s (+61%). Weight adds about 7 ms (README). The two sets of numbers were measured in separate runs, so the baseline moved a little (985 against 865 ms). Phones are slower than this box by an unmeasured factor; measure on a real device before release.

## Not done

- No UI, no change to what any screen shows.
- No cross-device or same-device repeat data: the "two matched takes" test covers the same input natively and in the browser. That changing microphone, missing pitch overlap, too few corrected frames or missing historical fields cannot produce a progress claim holds today because nothing reads `voice` for change; a later rule must read `usable`, `suppressed` and `conditions` before it claims anything.
- The comparison with other voices is pre-registered: `prereg-voice-quality-comparison.md` (registered by the lead 2026-12-17).
