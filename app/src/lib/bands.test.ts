import { describe, expect, it } from 'vitest';
import { bands, groupBands, groupSpread } from './bands';
import type { Reference } from './reference';

describe('bands', () => {
  it('percentiles of 1..101 are 11, 26, 51, 76, 91', () => {
    const b = bands(Array.from({ length: 101 }, (_, i) => i + 1))!;
    expect([b.p10, b.p25, b.p50, b.p75, b.p90]).toEqual([11, 26, 51, 76, 91]);
    expect(b.n).toBe(101);
  });
  it('is null for fewer than 10 values', () => {
    expect(bands([1, 2, 3])).toBeNull();
  });
  it('groups by label', () => {
    const ref: Reference = {
      n: 24,
      f0: [...Array(12).fill(200), ...Array(12).fill(110)],
      scale: Array(24).fill(1),
      lo: [],
      hi: [],
      label: [...Array(12).fill('F'), ...Array(12).fill('M')],
      corpus: [],
    };
    expect(groupBands(ref, 'F', 'f0')!.p50).toBe(200);
    expect(groupBands(ref, 'M', 'f0')!.p50).toBe(110);
    expect(groupBands(null, 'M', 'f0')).toBeNull();
  });
  it('the margin spread of a group: 5th, 25th, 75th and 95th percentile', () => {
    const ref: Reference = {
      n: 202,
      f0: [
        ...Array.from({ length: 101 }, (_, i) => i + 1),
        ...Array(101).fill(5),
      ],
      scale: Array(202).fill(1),
      lo: [],
      hi: [],
      label: [...Array(101).fill('F'), ...Array(101).fill('M')],
      corpus: [],
    };
    const g = groupSpread(ref, 'F', 'f0')!;
    expect([g.p05, g.p25, g.p75, g.p95]).toEqual([6, 26, 76, 96]);
    expect(groupSpread(null, 'F', 'f0')).toBeNull();
  });
});
