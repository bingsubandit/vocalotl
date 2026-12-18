# crates/align: robust forced aligner for read passages

Successor of the M0 spike (`spikes/alignment/`, unchanged). Dependency-free Rust (native and `wasm32` with simd128): log-mel front-end, int8 dilated
residual CNN phone classifier, word-graph Viterbi with skips, repeats and garbage, per-phone confidence, checkpointed traceback.

## What is new against M0
- Training: LibriSpeech train-clean-100 with our own MFA phone labels (release `mfa-labels-v1`, CC BY 4.0; Montreal Forced Aligner 3.4.5 with the english_us_arpa v3.0.0
  model and dictionary, `.github/workflows/mfa-labels.yml`) and augmentation: real, simulated and synthetic RIRs, additive noise (SNR 0-30 dB), microphone EQ and
  phone band limiting, gain and clipping, speed/pitch change (0.85-1.2, labels rescaled), 25% of segments pre-rendered through mp3, opus, gsm, g722, mulaw.
  Front-end: Whisper-style 80 dB range clamp + per-band mean removal (dead bands from band limiting stay neutral) and one fitted global scale.
- Decoding graph (`src/decode.rs`): per word all CMUdict pronunciations; skip any number of words (cost per word), repeat/restart (jump back up to 12 words,
  also from the silence after a word), garbage state (free phone loop) between and instead of words. Output: phone segments, word visits (a repeated word has
  two visits, a skipped word none), and per phone `conf` (mean CNN posterior of the aligned phone) and `gop` (mean log posterior minus the best class).
- Memory: no T x S backpointer table. DP vectors are stored every sqrt(T) frames and one block of backpointers is recomputed in the traceback: 2.0-2.5 MB for 62 s (M0: 67 MB), 2x forward time.
- Rainbow Passage: `data/rainbow.txt`, `data/rainbow.graph` (98 words, 135 pronunciation variants from CMUdict; regenerate with `train/make_rainbow_graph.py`). `tests/rainbow.rs` aligns it with variants, a skipped sentence and a restart.

## Layout
`src/` engine (`ffi.rs` is the C ABI), `web/align.js` JS wrapper, `web/bench.*` Playwright bench, `models/` shipped model (`align.bin` 1.06 MB, `vocalotl_align.wasm` 75 KB),
`train/` data, training and evaluation scripts, `results/` every printed number, `DATA_LICENCES.md`, workflow `.github/workflows/train-align.yml`
(`gh workflow run train-align.yml -f minutes=45 -f width=256 -f dil=1,2,4,8,16 -f final=true`; `final=true` scores the test speakers once).
Check: `cargo test`; rebuild wasm: `cargo build --release --target wasm32-unknown-unknown --lib`.

## Honest evaluation
- Test speakers = the M0 test speakers (`data/eval_utterances_m0.json`), never in training or selection. Training uses train-clean-100 only.
- Dev speakers (the M0 dev speakers) chose: width/dilations (2 configs), alpha and min phone length d, and the decoder penalties (coordinate search).
  Dev, 256/1,2,4,8,16 vs 192/1,2,4,8 (`results/configs/`): clean <=20 ms 89.8 vs 89.7%, phone chain 81.6 vs 79.8%, robust objective 0.850 vs 0.836: the wider net was kept.
- Chosen: alpha 0.5, d 4; skip 16, repeat 12 (max 12 words back), garbage 2 per frame, garbage entry 12.
- Configuration and decoder settings were chosen in run 48915156302 (labels then: a third-party MFA set without a licence). The shipped model is the retrain of that configuration on our own labels, `mfa-labels.yml` run 50268958667 (4822 steps in 45 min; the runner now has 4 cores, the first had 2), decoder settings kept; pre-registration `docs/research/prereg-mfa-labels.md`, results `docs/research/mfa-labels-results.md`. Its LibriSpeech test speakers were scored once in that run, against our new test labels.
- Test conditions use held-out kinds: noise = DEMAND (17 environments; training noise is MUSAN free-sound), reverb = simulated large rooms (30-50 m) + Aachen AIR real RIRs (training: small/medium rooms + RWCP), codec for "phone" = aac, vorbis, speex (training: mp3, opus, gsm, g722, mulaw).
- Reference here is MFA (our labels), not hand labels. Against hand labels (TIMIT sample, Hillenbrand; `eval_human/`): vowel midpoint in the right slot 95.4% [94.5, 96.3], boundaries within 20 ms 84.6% (`docs/research/mfa-labels-results.md`).

## Accuracy: test speakers, strict forced alignment (known phone string, as M0)
Full per-sex and F0 tables: `results/test/accuracy_test_strict.md`. Reference: our MFA labels of test-clean (the numbers before the retrain used other MFA labels and are not comparable).

| condition | boundaries | <=20 ms | <=40 ms | vowel mid-in |
|---|---|---|---|---|
| clean | 13286 | 91.9% | 97.6% | 98.1% |
| noise 20 dB (DEMAND) | 13286 | 91.7% | 97.4% | 97.8% |
| noise 10 dB | 13286 | 89.8% | 96.7% | 97.2% |
| noise 5 dB | 13286 | 88.7% | 96.4% | 97.0% |
| noise 0 dB | 13286 | 82.8% | 92.9% | 94.0% |
| reverb (unseen rooms) | 13286 | 86.0% | 95.3% | 96.4% |
| phone chain (EQ, room, noise 10-25 dB, unseen codec) | 13286 | 79.7% | 92.1% | 94.0% |
| quiet (-40 dB) | 13286 | 91.3% | 97.5% | 98.0% |
| clipped | 13286 | 90.5% | 97.1% | 97.5% |

## Misreads, skips, repeats (test, word level, conditions clean + phone chain + noise 10 dB pooled)
Word correct = present word found with start and end within 40 ms, or absent word not found. Script edits are made on the script (extra, missing, substituted words) or audio (repeat). `results/test/robust_test.md`.

| scenario | decoder | found | <=40 ms | absent words rejected | other | word accuracy |
|---|---|---|---|---|---|---|
| faithful read | strict / robust | 100 / 99.1% | 86.7 / 85.2% | | | 86.7 / 85.2% |
| 10% extra words in script | strict / robust | 100 / 98.8% | 72.0 / 84.3% | 0 / 98.7% | | 66.3 / 85.4% |
| 10% words not in script (spoken) | strict / robust | 100 / 99.2% | 75.7 / 83.3% | | garbage covers 76.5% of the unscripted speech | 75.7 / 83.3% |
| 10% words misread (substituted) | strict / robust | 100 / 99.0% | 80.7 / 82.1% | 0 / 98.1% | | 73.8 / 83.5% |
| 2-4 word phrase repeated | strict / robust | 100 / 99.1% | 78.0 / 85.4% | | repeat seen twice 89.6% | 78.0 / 85.4% |

The robust graph costs 1.5 points on a faithful read (0.9% of words falsely skipped). Word-level <=40 ms is lower than phone-level because a word start and end must both be within 40 ms and the degraded conditions are pooled.

## Per-phone confidence
`conf` (mean posterior) and `gop`. Measured on the model before the retrain (not re-run). On the clean test conditions: AUROC for "vowel midpoint correct" 0.80 (conf) / 0.81 (gop), for "phone boundaries within 40 ms" 0.61 / 0.64.
Vowel midpoint correct: 99.2% in the 80% most confident vowels, 94.4% in the 20% least confident (all 98.3%). It flags doubtful vowels usefully, boundary quality poorly. A forward-backward posterior was not tried.

## Real crowd-sourced recordings (FLEURS en_us test, CC BY 4.0, 120 sentences, own devices)
No reference, so no accuracy: `results/test/real_fleurs.json`. 2482 words found for 2510 script words (variants/repeats counted per visit), garbage share 1.2% of frames, mean word confidence 0.52 (before the retrain: 2527, 0.85%, 0.46).
Stability of the alignment when the same recording is further degraded (unseen RIR, 15 dB noise, unseen codec), boundaries within 20 / 40 ms of its own alignment of the original: new 89.1 / 94.4%, M0 71.1 / 82.5%.
New vs M0 on the same phone string: within 20 / 40 ms 88.7 / 95.9%. This shows robustness, not correctness. FLEURS is the only openly licensed real-device speech found that has transcripts; no openly licensed Rainbow Passage recording was found.

## Speed and memory (headless Chromium via Playwright, this 4-core box, 62.2 s clip, 653 phones / 108 words; `results/bench_x*.json`)
| | normal | 4x CPU throttle |
|---|---|---|
| features + CNN | 0.83-1.03 s | 3.4-4.1 s |
| Viterbi strict phone graph (3920 states) | 0.25-0.27 s | 1.03-1.10 s |
| Viterbi word graph, robust (3238 states) | 0.19 s | 0.75-0.83 s |
| decode working set | 2.5 / 2.0 MB | same |
| wasm memory / JS heap | 31.6 MB / 10 MB | same |
| peak RSS all Chromium processes (idle 377-396 MB) | 502 MB | 526 MB |

Size: model 1,057,408 B (int8, 1.06 M weights), wasm 75 KB. Bench accuracy on the clip (strict, vs the earlier MFA labels, model before the retrain): 88.6% <=20 ms, 97.7% <=40 ms; all 108 words found.
Note: the shipped CNN is 2.4x the compute of M0 (features+CNN 0.6 s -> 0.85 s here), the memory is far lower.

## Open
- Confidence for boundaries is weak; hand-labelled reference and real Rainbow recordings still missing.
- Test numbers come from one training run and one seed; the dev gap between the two configs is small.
- Training sees ~4800 steps of 24 x 4 s in 45 min on the 4-core runner; longer training was not tried.
