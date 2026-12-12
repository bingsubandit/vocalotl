// Motion helpers for the map: the design token easing as a function, and token durations read from CSS.

/// A CSS cubic-bezier(x1, y1, x2, y2) timing function as t -> eased t, both in 0..1 (bisection on x; exact enough
/// for 60 fps). `cubicBezier(.2, .8, .2, 1)` is the `--ease` token.
export function cubicBezier(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
): (t: number) => number {
  const ax = 1 - 3 * x2 + 3 * x1;
  const bx = 3 * x2 - 6 * x1;
  const cx = 3 * x1;
  const ay = 1 - 3 * y2 + 3 * y1;
  const by = 3 * y2 - 6 * y1;
  const cy = 3 * y1;
  const x = (s: number) => ((ax * s + bx) * s + cx) * s;
  const y = (s: number) => ((ay * s + by) * s + cy) * s;
  return (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    let lo = 0;
    let hi = 1;
    let s = t;
    for (let i = 0; i < 32; i++) {
      const v = x(s);
      if (Math.abs(v - t) < 1e-6) break;
      if (v < t) lo = s;
      else hi = s;
      s = (lo + hi) / 2;
    }
    return y(s);
  };
}

/// The `--ease` token.
export const ease = cubicBezier(0.2, 0.8, 0.2, 1);

/// Milliseconds of a CSS duration such as "320ms" or "0.2s" (NaN when it is neither).
export function parseMs(v: string): number {
  const s = v.trim();
  if (s.endsWith('ms')) return parseFloat(s);
  if (s.endsWith('s')) return parseFloat(s) * 1000;
  return NaN;
}
