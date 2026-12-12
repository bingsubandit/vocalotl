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
