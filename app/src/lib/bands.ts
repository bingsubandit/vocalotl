// Distribution bands of the reference table for the range strips on the result screen: for one group (label 'F' or
// 'M'), the 10th, 25th, 50th, 75th and 90th percentile of pitch or scale. Percentiles by linear interpolation
// (d3-array's quantile, the R-7 definition).
import { quantile } from 'd3-array';
import type { Reference } from './reference';

export interface Bands {
  n: number;
  p10: number;
  p25: number;
  p50: number;
  p75: number;
  p90: number;
}

export function bands(values: number[]): Bands | null {
  const v = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (v.length < 10) return null;
  const q = (p: number) => quantile(v, p) as number;
  return {
    n: v.length,
    p10: q(0.1),
    p25: q(0.25),
    p50: q(0.5),
    p75: q(0.75),
    p90: q(0.9),
  };
}

export function groupBands(
  ref: Reference | null,
  label: 'F' | 'M',
  key: 'f0' | 'scale',
): Bands | null {
  if (!ref) return null;
  return bands(ref[key].filter((_, i) => ref.label[i] === label));
}

export interface Spread {
  p05: number;
  p25: number;
  p75: number;
  p95: number;
}

/// The typical range of a group for the time charts' margin: the middle half (thick) and the 5th to 95th percentile (thin).
export function groupSpread(
  ref: Reference | null,
  label: 'F' | 'M',
  key: 'f0' | 'scale',
): Spread | null {
  if (!ref) return null;
  const v = ref[key]
    .filter((x, i) => ref.label[i] === label && Number.isFinite(x))
    .sort((a, b) => a - b);
  if (v.length < 20) return null;
  const q = (p: number) => quantile(v, p) as number;
  return { p05: q(0.05), p25: q(0.25), p75: q(0.75), p95: q(0.95) };
}
