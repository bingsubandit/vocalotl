# Spike M0.1: forced alignment of a known read passage in the browser

Question: can phone-level forced alignment of a known English passage run in a browser (including a phone-class CPU)
fast and accurately enough to label every vowel token? Result: yes, with a small custom model (candidate b).
Off-the-shelf wav2vec2 phoneme CTC (candidate a) is accurate enough but 244x larger and about 65x slower.

## Candidates

| | (a) wav2vec2-base phoneme CTC, onnxruntime-web | (b) small dilated CNN + HMM Viterbi, custom Rust WASM |
|---|---|---|
| model | `mostafaashahin/wav2vec2-base-timit-phoneme-arpa-39` (95M params, TIMIT 39 ARPAbet, no licence stated on the model card), exported to ONNX, MatMul weights int8 (ORT-web has no ConvInteger kernel, so the conv front-end stays fp32) | 0.49M-param 5-layer dilated conv net on 40 log-mel at 10 ms, trained here for 6 min on MFA frame labels of 34 LibriSpeech dev-clean speakers (4.6 h); int8 weights |
| aligner | CTC lattice Viterbi (JS, `web/ctc.js`); boundary between neighbours = midpoint of the blank gap | HMM Viterbi (Rust, `wasm/src/lib.rs`): phone = 4 states (min 40 ms), optional silence between phones; score = log posterior - 0.5 log prior |
| download | model 122 MB + ORT-web wasm 11.9 MB (3.1 MB gzip) | model 0.50 MB + wasm 0.05 MB |
| code | stock runtime | front-end (FFT, mel), CNN, Viterbi all in `wasm/` (about 200 lines, no dependencies, `+simd128`) |

## Reference, split, metrics

- Reference: Montreal Forced Aligner phone alignments of LibriSpeech from a third-party set that stated no licence (10 ms resolution;
  ARPAbet without stress); `scripts/fetch.sh` now fetches our own MFA labels instead (release `mfa-labels-v1`, CC BY 4.0), so rerunning
  the spike gives slightly different numbers. Audio: OpenSLR LibriSpeech dev-clean and test-clean. MFA is itself automatic, so
  "error" below means disagreement with MFA, not with a human labeller. No open hand-labelled set (TIMIT, Buckeye) could be fetched in this spike.
- The aligner is given the reference phone sequence with silences removed (the MFA lexical choice; the real app will use a
  CMUdict G2P of the Rainbow Passage, untested here).
- Selection split ("dev", used to choose settings): 6 dev-clean speakers (F: 1993, 2277, 5895; M: 6241, 6295, 7976), 48 utterances, 5.0 min.
  The CNN was trained on the other 34 dev-clean speakers. Settings chosen on dev: CTC boundary rule (gap midpoint vs spike, time shift
  -20..+20 ms: gap midpoint, 0 shift) and CNN prior weight alpha in {0, 0.5, 1} and min phone length D in {2..5} (alpha 0.5, D 4).
- Report split ("test", scored once with the chosen settings): 10 test-clean speakers (F: 1284, 1580, 2094, 2961, 3575; M: 672, 4077, 5105, 6930, 7729), 80 utterances, 11.4 min.
  Speakers are chosen to span the F0 range of their sex; F0 from a rough autocorrelation median (males 6930 test and 7976 dev read
  198 and 222 Hz, probably octave errors; F0 bands are therefore approximate). List: `results/eval_utterances.json`.
- Metrics: boundary = start or end of each non-silence phone; "<=20 ms" is the share within 20 ms of the MFA boundary;
  vowel mid-in = share of vowel tokens (AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW) whose aligned midpoint lies inside the reference vowel.
  Candidate (a) has no AO (TIMIT folds it into AA), so AO tokens are aligned as AA.
- Bias warning: candidate (b) was trained to imitate MFA labels (including its 10 ms grid and 30 ms minimum duration); (a) never saw MFA.
  Agreement with MFA therefore favours (b). The wav2vec2 base was pre-trained (unlabelled) on LibriSpeech, so (a) has seen the audio domain.

## Accuracy (test speakers, scored once; dev in brackets)

| | <=20 ms | <=40 ms | median err | vowel mid-in |
|---|---|---|---|---|
| (a) wav2vec2 int8 | 68.4% (66.8%) | 89.6% (89.5%) | 10.0 ms | 94.9% (95.1%) |
| (b) CNN + HMM | 87.5% (90.1%) | 96.6% (97.9%) | 7.5 ms | 97.9% (98.8%) |

Test split by sex / F0 band (`results/accuracy_*.txt`), (a) then (b): female 67.6 / 89.3% <=20 ms, vowels 95.5 / 97.0%; male 68.9 / 86.3%, vowels 94.5 / 98.5%;
F0 >= 200 Hz (284 vowels): 68.2 / 92.4%, vowels 96.8 / 96.1%. No sex or pitch band is clearly worse for either model with this many speakers.
Quantisation: fp32 vs MatMul-int8 on dev: 66.5% vs 66.8% <=20 ms (no loss).

## Browser speed and size (headless Chromium via Playwright, this 4-core box, 62.2 s clip of 3 test speakers, 653 phones)

| | normal | 4x CPU throttle (phone proxy) | peak RSS (all Chromium processes, idle baseline 400 MB) |
|---|---|---|---|
| (a) 1 thread | 39-43 s inference (0.65x real time), Viterbi 26-45 ms, session create 170-680 ms | 174 s inference, session 2.3 s | 2.0 GB (JS heap 139 MB) |
| (a) 4 threads (needs COOP/COEP, not available on GitHub Pages without a service-worker shim) | 11.1-12.7 s | not run | 1.9 GB |
| (b) | 0.45-0.61 s features+CNN, Viterbi 0.10-0.15 s (100x real time) | 2.1-2.7 s + 0.4-0.6 s Viterbi | 0.62 GB (+215 MB over idle; JS heap 10 MB) |

(b) in the browser reproduces the python reference exactly (same posteriors to 4 digits, 85.8% / 97.1% within 20 / 40 ms on the clip).
Clip accuracy is from the `bench` scripts and uses test speakers 1284, 2961, 7729 (no tuning on them).
The Viterbi of (b) keeps a full T x S backpointer table (not optimised), about 6.2k x 2.7k x 4 B = 67 MB; it could shrink to u16 or be windowed.

## Recommendation

Candidate (b): custom WASM engine. 0.55 MB, 87.5% of boundaries within 20 ms of MFA, 97.9% of vowel midpoints correct, 60 s aligned in under 1 s
(under 4 s at 4x throttle). Candidate (a) is usable offline but costs a 134 MB download, 2 GB of memory and 3 minutes on a throttled CPU.
Open risks for (b): trained for only 6 min on 4.6 h of clean read audiobooks; no test on phone-recorded, noisy, or non-LibriSpeech voices, on
the Rainbow Passage with a CMUdict pronunciation, or on speech that deviates from the script (misreads, repeats). Next steps: add noise/device augmentation and
more training data (LibriSpeech 100 h is free; MFA labels exist for it), check the Rainbow Passage with a few recordings, add a confidence/likelihood-per-phone output so bad alignments are flagged.

## Reproduce

```
sh scripts/fetch.sh            # downloads LibriSpeech, MFA reference, w2v2 weights (not committed)
python3 scripts/prep_eval.py ...   # see fetch.sh footer; deterministic (seed 0)
python3 scripts/export_w2v.py model_w2v && python3 scripts/run_ort.py model_w2v/w2v_int8.onnx data/eval_test post_test.npz
python3 scripts/eval_ctc.py post_test.npz data/eval_test results/w2v_vocab.json gap 0
python3 scripts/train_cnn.py --libri data/dev/LibriSpeech/dev-clean --parquet data/ref/dev.parquet --exclude 2277 5895 1993 6295 6241 7976 --out model_cnn --minutes 6
python3 scripts/eval_cnn.py model_cnn data/eval_test 0.5 4
cd wasm && RUSTFLAGS="-C target-feature=+simd128" cargo build --release --target wasm32-unknown-unknown
cd web && npm install && python3 ../scripts/make_clip.py data/eval_test ../results/w2v_vocab.json clip60 60 1284 2961 7729
node bench.mjs MODEL.onnx clip60 THREADS THROTTLE RUNS ; node bench_cnn.mjs ../model_cnn clip60 THROTTLE RUNS   (copy align_wasm.wasm next to cnn.bin)
```
Committed artefacts: `model_cnn/` (0.5 MB model, wasm, classes, prior, dequantised reference weights), `results/` (printed numbers, logs, utterance list).
Not committed: `model_w2v/`, `data/`, `node_modules/`, `wasm/target/`.
