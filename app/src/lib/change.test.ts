import { describe, expect, it } from 'vitest';
import {
  direction,
  logSe,
  reliableChange,
  SDC_SCALE_REL,
  SDC_SCALE_REL_FUSE,
  SDC_SCALE_REL_M0AVG,
  sdcScaleFor,
} from './change';

const rd = (value: number, lo: number, hi: number) => ({
  value,
  ci: [lo, hi] as [number, number],
});

describe('reliableChange', () => {
  it('log standard error from a 95% range', () => {
    const se = logSe(rd(1, Math.exp(-0.196), Math.exp(0.196)));
    expect(se).toBeCloseTo(0.1, 10);
    expect(logSe({ value: 1, ci: null })).toBeNaN();
  });
  it('a change below the SDC is not reliable even with a tight range', () => {
    const c = reliableChange(
      rd(1.0, 0.995, 1.005),
      rd(1.04, 1.035, 1.045),
      SDC_SCALE_REL,
    )!;
    expect(c.reliable).toBe(false);
    expect(direction(c)).toBe('none');
  });
  it('a change above the SDC but inside the readings noise is not reliable', () => {
    const c = reliableChange(
      rd(1.0, 0.9, 1.1),
      rd(1.1, 1.0, 1.2),
      SDC_SCALE_REL,
    )!;
    expect(c.logRatio).toBeGreaterThan(Math.log1p(SDC_SCALE_REL));
    expect(c.threshold).toBeGreaterThan(c.logRatio);
    expect(c.reliable).toBe(false);
  });
  it('a change above both is reliable, up or down', () => {
    const up = reliableChange(
      rd(1.0, 0.98, 1.02),
      rd(1.12, 1.1, 1.14),
      SDC_SCALE_REL,
    )!;
    expect(up.reliable).toBe(true);
    expect(direction(up)).toBe('up');
    expect(up.rel).toBeCloseTo(0.12, 10);
    const down = reliableChange(
      rd(1.12, 1.1, 1.14),
      rd(1.0, 0.98, 1.02),
      SDC_SCALE_REL,
    )!;
    expect(direction(down)).toBe('down');
  });
  it('the threshold is exactly the larger of the two', () => {
    const a = rd(1, 0.99, 1.01);
    const b = rd(1, 0.99, 1.01);
    const noise = 1.96 * Math.hypot(logSe(a), logSe(b));
    const c = reliableChange(a, b, 0.2)!;
    expect(c.threshold).toBeCloseTo(Math.log(1.2), 12);
    expect(c.threshold).toBeGreaterThan(noise);
    expect(reliableChange(a, b, 0.0001)!.threshold).toBeCloseTo(noise, 12);
  });
  it('makes no claim without a range, without an SDC, or with a non-positive value', () => {
    expect(
      reliableChange({ value: 1, ci: null }, rd(2, 1.9, 2.1), 0.05)!.reliable,
    ).toBe(false);
    expect(
      reliableChange(rd(1, 0.99, 1.01), rd(2, 1.9, 2.1), null)!.reliable,
    ).toBe(false);
    expect(reliableChange(rd(0, 0, 1), rd(2, 1.9, 2.1), 0.05)).toBeNull();
    expect(reliableChange(rd(1, 0.9, 1.1), rd(NaN, 1, 2), 0.05)).toBeNull();
  });
});

describe('SDC by effective method', () => {
  it('fuse 5.08%, m0avg (method 1 and the fallback) 5.65%', () => {
    expect(SDC_SCALE_REL_FUSE).toBe(0.0508);
    expect(SDC_SCALE_REL_M0AVG).toBe(0.0565);
    expect(SDC_SCALE_REL).toBe(SDC_SCALE_REL_FUSE);
    expect(sdcScaleFor(2)).toBe(0.0508);
    expect(sdcScaleFor(1)).toBe(0.0565);
  });
});
