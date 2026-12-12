// Benchmark of the WASM build in Node: node bench/bench.mjs [path/to/vocalotl_dsp.wasm]
// Runs the full pipeline (pYIN F0, formants at 5 ceilings for every vowel token, scale fit, H1-H2, CPPS) on the
// 15 s real clip of the parity fixtures and reports the time per 10 ms of audio and per formant frame.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const wasmPath =
  process.argv[2] ??
  path.join(here, '../target/wasm32-unknown-unknown/release/vocalotl_dsp.wasm');
const fx = path.join(here, '../tests/fixtures');
const { instance } = await WebAssembly.instantiate(
  fs.readFileSync(wasmPath),
  {},
);
const w = instance.exports;

function analyze(pcm, sampleRate, request) {
  const req = new TextEncoder().encode(JSON.stringify(request));
  const p = w.vl_alloc(pcm.length * 4);
  new Float32Array(w.memory.buffer, p, pcm.length).set(pcm);
  const q = w.vl_alloc(req.length);
  new Uint8Array(w.memory.buffer, q, req.length).set(req);
  const r = w.vl_analyze(p, pcm.length, sampleRate, q, req.length);
  const len = new DataView(w.memory.buffer).getUint32(r, true);
  const out = JSON.parse(
    new TextDecoder().decode(new Uint8Array(w.memory.buffer, r + 4, len)),
  );
  w.vl_free(p, pcm.length * 4);
  w.vl_free(q, req.length);
  w.vl_free_result(r);
  return out;
}

const raw = fs.readFileSync(path.join(fx, 'real_clip.f32'));
const pcm = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4);
const meta = JSON.parse(fs.readFileSync(path.join(fx, 'real.json'), 'utf8'));
const intervals = meta.tokens.map((t) => ({
  label: t.vowel,
  start: t.start,
  end: t.end,
}));
const base = { intervals, norms: meta.norms, bootstrap: 0 };
const seconds = pcm.length / 16000;

for (const method of ['dap', 'lp', 'burg']) {
  const req = { ...base, method };
  analyze(pcm, 16000, req); // warm-up
  const n = 5;
  const t0 = performance.now();
  let res;
  for (let i = 0; i < n; i++) res = analyze(pcm, 16000, req);
  const ms = (performance.now() - t0) / n;
  const f = res.formants;
  console.log(
    `${method.padEnd(5)} full pipeline: ${ms.toFixed(1)} ms for ${seconds} s audio = ` +
      `${(ms / (seconds * 100)).toFixed(3)} ms per 10 ms frame (${(ms / (seconds * 1000)).toFixed(4)} x real time); ` +
      `${f.frames_tracked} formant frames (5 ceilings, ${f.tokens_used} tokens): ${((ms / f.frames_tracked) * 1000).toFixed(0)} us each incl. F0 share; ` +
      `s=${f.scale.toFixed(4)} ceiling=${f.ceiling}`,
  );
}
for (const [label, extra] of [
  ['no CPPS', { cpps: false }],
  ['CPPS robust', {}],
  ['CPPS robust slow', { cpps_fit: 'slow' }],
  ['CPPS robust, frames listed', { weight_frames: true }],
]) {
  const req = { ...base, method: 'dap', ...extra };
  analyze(pcm, 16000, req);
  const t = performance.now();
  for (let i = 0; i < 3; i++) analyze(pcm, 16000, req);
  const ms = (performance.now() - t) / 3;
  console.log(
    `dap, ${label}: ${ms.toFixed(1)} ms for ${seconds} s (${(ms / (seconds * 100)).toFixed(3)} ms per 10 ms frame)`,
  );
}
const t0 = performance.now();
const rb = analyze(pcm, 16000, { ...base, method: 'dap', bootstrap: 500 });
console.log(
  `dap with 500-draw bootstrap: ${(performance.now() - t0).toFixed(1)} ms; s=${rb.formants.scale.toFixed(4)} [${rb.formants.scale_ci95.map((v) => v.toFixed(4)).join(', ')}]`,
);
console.log(JSON.stringify(rb));
