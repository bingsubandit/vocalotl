// JS wrapper around wasm/ (custom engine): posteriors + HMM Viterbi. Loaded by index_cnn.html.
export async function loadEngine(wasmUrl, modelUrl) {
  const [w, m] = await Promise.all([fetch(wasmUrl).then((r) => r.arrayBuffer()), fetch(modelUrl).then((r) => r.arrayBuffer())]);
  const { instance } = await WebAssembly.instantiate(w, {});
  const x = instance.exports;
  const put = (bytes) => { const p = x.alloc(bytes.byteLength); new Uint8Array(x.memory.buffer, p, bytes.byteLength).set(new Uint8Array(bytes.buffer ?? bytes, bytes.byteOffset ?? 0, bytes.byteLength)); return p; };
  const p = put(new Uint8Array(m)); const nc = x.load_model(p, m.byteLength);
  if (nc < 0) throw new Error('bad model');
  return {
    nClasses: nc, wasmBytes: w.byteLength, modelBytes: m.byteLength,
    // audio Float32Array 16 kHz -> {T, post: Float32Array T*nc}
    posteriors(audio) {
      const T = x.n_frames(audio.length); const a = put(audio); const o = x.alloc(T * nc * 4);
      x.posteriors(a, audio.length, o); const post = new Float32Array(x.memory.buffer.slice(o, o + T * nc * 4));
      x.dealloc(a, audio.length * 4); x.dealloc(o, T * nc * 4); return { T, post };
    },
    // em = post - alpha*log prior (Float32Array T*nc); labels Uint16Array. returns Int32Array node per frame.
    viterbi(em, T, labels, D, sil = 0) {
      const e = put(em), l = put(labels), o = x.alloc(T * 4);
      x.viterbi(e, T, nc, l, labels.length, D, sil, o); const out = new Int32Array(x.memory.buffer.slice(o, o + T * 4));
      x.dealloc(e, em.byteLength); x.dealloc(l, labels.byteLength); x.dealloc(o, T * 4); return out;
    },
  };
}
// Segment times: frame t's left edge = 7.5 ms + 10 ms * t (frame centre 12.5 + 10 t ms).
export function nodeSegments(node, n) {
  const first = new Int32Array(n).fill(-1), last = new Int32Array(n).fill(-1);
  node.forEach((v, t) => { if (v & 1) { const k = v >> 1; if (first[k] < 0) first[k] = t; last[k] = t; } });
  return { start: Array.from(first, (f) => 0.0075 + 0.01 * f), end: Array.from(last, (l) => 0.0075 + 0.01 * (l + 1)) };
}
