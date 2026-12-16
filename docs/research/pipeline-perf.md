# Cue extraction performance (vocalotl-cues)

Goal: make `crates/pipeline` (`vocalotl-cues`, using `crates/dsp` and `crates/align`) much faster without changing outputs.

## Benchmark

- 22 clips, 6 speakers, 3.2 min of audio: five LibriSpeech dev-clean speakers (2277, 2035, 2086, 7976, 1988; 20 clips) plus two copies of the app fixture (`app/tests/fixtures/fixture.wav`, speaker `rb`). Real CMUdict (sha256 pinned as in the workflow). Audio is kept outside the repo.
- `--boot 100 --seed 1`, `--scale-method` 1 and 2, `--threads` 1 and 4.
- The machine is noisy (about 10 %). Single numbers below are min of 1-3 runs; per-change deltas on the quick set were taken as min of 6 interleaved runs of CPU time.
- The original binary was kept and every build was compared against it.

## Result

| config | before | after (all commits) | speed-up |
|---|---|---|---|
| sm1, 1 thread (cpu = wall) | 24.8 s | 14.2 s | 1.7x |
| sm2, 1 thread | 36.7-40 s | 15.5 s | 2.4-2.6x |
| sm1, 4 threads (wall) | 13.4-15.0 s | 7.0-8.0 s | about 1.9-2.1x |
| sm2, 4 threads (wall) | 20-21.5 s | 7.5-7.8 s | about 2.7-2.9x |

At 4 threads the wall time is limited by the tail: each speaker's pooled line is one serial task, and the set has only 6 speakers. On the real shards (many more speakers) the 4-thread scaling should be closer to the 1-thread ratio. A real shard run on GitHub Actions has not been timed.

## Profile (before)

Per clip `align_one` (CNN posteriors, decode, hum detect) then `analyze`; per speaker the pooled line runs `analyze` again on the concatenated clips. `analyze` dominates (about 80 %): CPPS about 60 % of the total (about 48 us per frame: two FFTs, three logs, two robust trend fits, quefrency smoothing), F0 about 10 %, formants 6 %, bootstrap 4 %. At `--scale-method 2` the fuse reading re-extracted tokens and re-ran formant tracking and F0 and re-ran the whole bootstrap with unchanged per-draw inputs, which cost another 40 %.

## Changes

All commits except the last are byte-identical on all four configs (`cmp` against the original output).

1. `ef4e342` share work inside `analyze` and the fuse reading. The fuse reading reuses the F0 track and the already-computed DAP formants instead of redoing them; the clean F0 track is reused when hum removal left the audio bit-identical; per-token residuals and per-frame HSTW costs on the fixed theta grid are computed once instead of per bootstrap draw (`Models::full_fuse`, `GridCosts`); the weighted estimators that `fuse_reading` never reads are skipped; `median` and `percentile` use `select_nth_unstable_by` (same values as sorting). A test asserts `full_fuse == full` bit for bit on every field fuse uses. sm2 36.7 to 22.4 s, sm1 23.7 to 21.2 s.
2. `944cfb5` FFT stages over contiguous per-stage twiddles and split slices, so the loop vectorises with identical arithmetic. About 4 s of 21 s.
3. `7876781` CPPS and F0 tracker: buffers hoisted, no per-frame allocation, `exp` skipped when the difference is exactly 0, quefrency smoothing in independent chains, four-lag dot products and four-lane first-argmax in the F0 tracker, tabulated troughs. About 1 s. Checked against the old code with a differential harness: 260 FFTs, 558 F0 tracks and 1116 CPPS runs (real, synthetic, short, odd-length, pooled signals), all bit-identical.
4. `d0a57ca` work queue over utterances (clips in manifest order; a speaker's pooled task is taken as soon as its clips finish) instead of static per-speaker splitting; the aligner convolution uses register tiles over output channels (same summation order). Output order is unchanged. `--sessions` mode checked identical. 4-thread wall 9.5 to 7.0 s; posteriors 2.47 to 2.21 s.
5. The `ln`-based dB commit (the last code commit). `db()` in `cpps.rs` is `ln(v) * (10/ln 10)` instead of `10*log10(v)`. NOT byte-identical: 52 float fields differ, max absolute difference 7.1e-15 (about 4.5e-16 relative), no status, criterion or count changes, in all four configs. About 5 % faster. It is its own commit so it can be dropped; if the byte-identical standard is preferred, revert that commit alone.
6. Workflow: `extract-cues.yml` builds with `RUSTFLAGS="-C target-cpu=x86-64-v3"` when `/proc/cpuinfo` shows avx2, fma and bmi2. Output was byte-identical on all four configs with that build (Rust does not fuse multiply-adds), about 5 % faster. The workflow was not run.

## Not landed

- Speaker pooling reuse of per-clip frames (idea 1). Not exact: the pooled signal puts clip k at offset sum(len+8000); the 160-sample F0 hop grid and the 16k to 8k decimation parity depend on that offset (clip lengths are arbitrary), the F0 Viterbi path is global (clip edges are forced unvoiced at the gaps in the pool but free in the clip), the CPPS frame grid is anchored on total duration and the 16k to 10k resample phase depends on the offset, and interval boundaries are float `start+offs` values whose truncation can differ by a sample. Any reuse would be an approximation; not attempted.
- Real-input FFT for CPPS (idea 4). Fails the 1e-9 relative bound: max relative difference 1e-8 on pooled, gap and burst signals, 5e-7 on DC and 1.4e-5 on a pure tone (4e-10 on real wavs). Using it only for the cepstrum FFT gave 7.9e-10 at frame level on real wavs, too close to the limit for little gain.
- Integer-key selection (about 2 %), SIMD log/exp (no gain at baseline SSE2), memo of all-zero CPPS frames (about 3 % of pooled CPPS), the Hann window cache (about 1-2 %), lockstep resampling (about 2 %), threading inside `analyze` (only helps the tail and `std::thread` is not usable in the wasm build of `dsp`).

## Common Voice adapter

`common.Manifest` already converts with ffmpeg on a `ThreadPoolExecutor(os.cpu_count())` with at most 64 pending jobs, so the conversion is parallel. Measured on 200 synthetic 5 s mp3 clips: 1 worker 11.5 s, 4 workers 3.1 s (3.7x), about 58 ms CPU per clip; ffmpeg `-threads 1` makes no difference and 8 workers gave 2.8 s. The 1000-1600 s per Common Voice shard is therefore dominated by the serial tar.gz stream (every shard downloads and gunzips the whole archive, reading members in the main thread). There is no simple fix; no change made.
