// CTC Viterbi forced alignment over a (T x V) log-posterior matrix. Mirrors scripts/ctc_lib.py.
// logp: Float32Array T*V, tokens: Int32Array of label ids, blank = 0. Returns per-frame extended-state path.
export function ctcViterbi(logp, T, V, tokens, blank = 0) {
  const N = tokens.length, S = 2 * N + 1, NEG = -1e30;
  const ext = new Int32Array(S).fill(blank);
  for (let k = 0; k < N; k++) ext[2 * k + 1] = tokens[k];
  const bp = new Uint8Array(T * S);
  let prev = new Float64Array(S).fill(NEG), cur = new Float64Array(S);
  prev[0] = logp[blank]; if (S > 1) prev[1] = logp[ext[1]];
  for (let t = 1; t < T; t++) {
    const row = t * V;
    for (let s = 0; s < S; s++) {
      let best = prev[s], a = 0;
      if (s >= 1 && prev[s - 1] > best) { best = prev[s - 1]; a = 1; }
      if (s >= 3 && (s & 1) && ext[s] !== ext[s - 2] && prev[s - 2] > best) { best = prev[s - 2]; a = 2; }
      cur[s] = best + logp[row + ext[s]]; bp[t * S + s] = a;
    }
    [prev, cur] = [cur, prev];
  }
  let s = (S === 1 || prev[S - 1] >= prev[S - 2]) ? S - 1 : S - 2;
  const path = new Int32Array(T);
  for (let t = T - 1; t >= 0; t--) { path[t] = s; s -= bp[t * S + s]; }
  return path;
}

// Per-token [start,end] in seconds; boundary between adjacent tokens = midpoint of the blank gap.
export function segments(path, nTok, frame = 0.02) {
  const first = new Int32Array(nTok).fill(-1), last = new Int32Array(nTok).fill(-1);
  path.forEach((s, t) => { if (s & 1) { const k = s >> 1; if (first[k] < 0) first[k] = t; last[k] = t; } });
  const st = Array.from(first, (f) => f * frame), en = Array.from(last, (l) => (l + 1) * frame);
  for (let k = 0; k < nTok - 1; k++) { const m = 0.5 * (en[k] + st[k + 1]); en[k] = m; st[k + 1] = m; }
  return { start: st, end: en };
}
