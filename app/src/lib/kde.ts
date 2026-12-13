// Gaussian kernel density estimate on a grid, for the distribution strips on Home. Bandwidth by Silverman's rule of
// thumb, h = 0.9 min(sd, IQR / 1.34) n^(-1/5) (Silverman 1986), the standard default for a one-dimensional density.
import { deviation, quantile } from 'd3-array';

export function silverman(v: number[]): number {
  const s = [...v].sort((a, b) => a - b);
  const sd = deviation(s) ?? 0;
  const iqr = ((quantile(s, 0.75) ?? 0) - (quantile(s, 0.25) ?? 0)) / 1.34;
  const a = Math.min(sd, iqr > 0 ? iqr : sd);
  return 0.9 * a * Math.pow(s.length, -0.2);
}

/// Density of `values` at each grid point (unnormalised to a peak of 1 is the caller's choice: this is a true density).
export function kde(values: number[], grid: number[]): number[] {
  const v = values.filter(Number.isFinite);
  if (v.length < 2) return grid.map(() => 0);
  const h = silverman(v) || 1e-6;
  const c = 1 / (v.length * h * Math.sqrt(2 * Math.PI));
  return grid.map((g) => {
    let s = 0;
    for (const x of v) {
      const u = (g - x) / h;
      s += Math.exp(-0.5 * u * u);
    }
    return c * s;
  });
}
