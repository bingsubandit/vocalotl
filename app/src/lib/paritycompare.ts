// Comparison of two JSON results with a stated tolerance per field (used by parity.test.ts).
export interface Tol {
  /** Absolute tolerance. */
  abs: number;
  /** Relative tolerance on top (of the larger magnitude). */
  rel: number;
}
export interface Mismatch {
  path: string;
  native: unknown;
  wasm: unknown;
  diff?: number;
  tol?: Tol;
}

/**
 * The tolerance of every field, first match wins (the path has its array indices removed). Native is x86-64 with glibc's libm, WASM
 * uses the crate's own libm: the same IEEE operations, so results differ by a few units in the last place, which a long chain of
 * operations (the formant tracker, the bootstrap) can grow to about 1e-10 relative. Measured on the fixture, worst case per group
 * (docs/research/m1b-measurement-integration.md): doubles 5.7e-11 relative, weight and CPPS dB 4.2e-12 dB, f32-valued fields 5.9e-8 relative.
 * The tolerances below are looser than that by at least three orders of magnitude and tighter than any real change of method.
 */
export const PARITY_TOLERANCE: [RegExp, Tol][] = [
  // Counts and integers (frames, tokens, voiced frames, sample counts): exactly equal.
  [/\.(n_(?!eff)[a-z0-9_]*|tokens_[a-z]+|frames_tracked|sample_rate|[a-z0-9_]*_frames|n|length)$/, { abs: 0, rel: 0 }],
  // Fields that the dsp rounds to f32 or prints with one decimal (F0 per frame in Hz, resampled samples): f32 resolution.
  [/^\.f0_track\[\]$/, { abs: 1e-3, rel: 0 }],
  [/^\.analyze\.f0\.track\[\]$/, { abs: 0.1, rel: 0 }], // printed with one decimal: a tie can round the other way
  [/samples\[\]$/, { abs: 1e-6, rel: 1e-6 }],
  // Weight (H1*-H2*, H2*-H4*, H1*-A3*, uncorrected) and CPPS, all in dB: 1e-6 dB.
  [/\.weight\.(h1h2|h2h4|h1a3|cpps)[a-z0-9_]*_db(_uncorrected)?$/, { abs: 1e-6, rel: 0 }],
  // Everything else numeric (pitch statistics, scale and intervals, check and quality values, resampler sums): 1e-8 relative.
  [/./, { abs: 1e-9, rel: 1e-8 }],
];

export function compareJson(
  native: unknown,
  wasm: unknown,
  table: [RegExp, Tol][],
  out: Mismatch[],
  path = '',
): void {
  if (typeof native === 'number' && typeof wasm === 'number') {
    const key = path.replace(/\[\d+\]/g, '[]');
    const tol = table.find(([re]) => re.test(key))![1];
    const diff = Math.abs(native - wasm);
    if (diff > tol.abs + tol.rel * Math.max(Math.abs(native), Math.abs(wasm)))
      out.push({ path, native, wasm, diff, tol });
  } else if (Array.isArray(native) && Array.isArray(wasm)) {
    if (native.length !== wasm.length)
      out.push({ path: path + '.length', native: native.length, wasm: wasm.length });
    else
      native.forEach((v, i) => compareJson(v, wasm[i], table, out, `${path}[${i}]`));
  } else if (
    native !== null &&
    wasm !== null &&
    typeof native === 'object' &&
    typeof wasm === 'object'
  ) {
    const a = native as Record<string, unknown>;
    const b = wasm as Record<string, unknown>;
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      if (!(k in a) || !(k in b))
        out.push({ path: `${path}.${k}`, native: a[k], wasm: b[k] });
      else compareJson(a[k], b[k], table, out, `${path}.${k}`);
    }
  } else if (native !== wasm) out.push({ path, native, wasm });
}
