import { describe, expect, it } from 'vitest';
import {
  direction,
  logSe,
  reliableChange,
  SDC_F0_REL,
  SDC_SCALE_REL,
  setupOf,
  whyNotComparable,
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

describe('registered thresholds (docs/research/pitch-sdc-locked-results.md)', () => {
  it('resonance 7.6%, pitch 3.8 st', () => {
    expect(SDC_SCALE_REL).toBe(0.076);
    expect(12 * Math.log2(1 + SDC_F0_REL)).toBeCloseTo(3.8, 10);
    expect(SDC_F0_REL).toBeCloseTo(0.2454, 4);
  });
  it('a 5% resonance change is no longer reliable, a 10% one is', () => {
    const a = rd(1, 0.99, 1.01);
    expect(reliableChange(a, rd(1.05, 1.04, 1.06), SDC_SCALE_REL)!.reliable).toBe(false);
    expect(reliableChange(a, rd(1.1, 1.09, 1.11), SDC_SCALE_REL)!.reliable).toBe(true);
  });
  it('pitch: 2 st is not reliable, 5 st is (tight ranges)', () => {
    const f = (hz: number) => rd(hz, hz * 0.99, hz * 1.01);
    expect(reliableChange(f(200), f(200 * 2 ** (2 / 12)), SDC_F0_REL)!.reliable).toBe(false);
    const up = reliableChange(f(200), f(200 * 2 ** (5 / 12)), SDC_F0_REL)!;
    expect(up.reliable).toBe(true);
    expect(direction(up)).toBe('up');
  });
  it('pitch uses the larger of its range and 3.8 st', () => {
    const wide = (hz: number) => rd(hz, hz * 0.8, hz * 1.25);
    const c = reliableChange(wide(200), wide(200 * 2 ** (5 / 12)), SDC_F0_REL)!;
    expect(c.threshold).toBeGreaterThan(Math.log1p(SDC_F0_REL));
    expect(c.reliable).toBe(false);
  });
});

describe('different microphone or setup', () => {
  const mic = (id: string, rate = 48000, ua = 'ua') =>
    setupOf({
      source: 'microphone',
      device: { userAgent: ua, settings: { deviceId: id }, sampleRate: rate },
    });
  it('the same device, rate and browser give the same key; a change in any of them does not', () => {
    expect(mic('a')).toBe(mic('a'));
    expect(mic('a')).not.toBe(mic('b'));
    expect(mic('a')).not.toBe(mic('a', 44100));
    expect(mic('a')).not.toBe(mic('a', 48000, 'other'));
  });
  it('the label is used when there is no device id; a file is never a microphone session', () => {
    const lab = (l: string) =>
      setupOf({ source: 'microphone', device: { userAgent: 'u', label: l, sampleRate: 48000 } });
    expect(lab('USB')).not.toBe(lab('Built-in'));
    const file = setupOf({ source: 'file', device: { userAgent: 'u', sampleRate: 48000 } });
    expect(file).not.toBe(lab(''));
  });
  it('a large change across two setups is not comparable and makes no claim, for resonance and pitch', () => {
    const a = { ...rd(1.0, 0.99, 1.01), setup: mic('a') };
    const b = { ...rd(1.3, 1.29, 1.31), setup: mic('b') };
    const c = reliableChange(a, b, SDC_SCALE_REL)!;
    expect(c.comparable).toBe(false);
    expect(c.reliable).toBe(false);
    expect(direction(c)).toBe('none');
    const p = reliableChange(
      { ...rd(200, 198, 202), setup: mic('a') },
      { ...rd(300, 297, 303), setup: mic('b') },
      SDC_F0_REL,
    )!;
    expect(p.comparable).toBe(false);
    expect(p.reliable).toBe(false);
    const same = reliableChange({ ...a }, { ...b, setup: mic('a') }, SDC_SCALE_REL)!;
    expect(same.comparable).toBe(true);
    expect(same.reliable).toBe(true);
  });
});

describe('different text', () => {
  const read = (passage?: 'rainbow' | 'wind' | 'bakery' | 'storm', id = 'a') =>
    setupOf({
      passage,
      source: 'microphone',
      device: { userAgent: 'ua', settings: { deviceId: id }, sampleRate: 48000 },
    });
  it('the passage is part of the key; a session without one is Rainbow', () => {
    expect(read(undefined)).toBe(read('rainbow'));
    expect(read('wind')).not.toBe(read('rainbow'));
    expect(read('wind')).toBe(read('wind'));
    expect(read('bakery')).not.toBe(read('storm'));
  });
  it('the reason is the text when only the passage differs, the mic when the setup differs', () => {
    expect(whyNotComparable(read('wind'), read('wind'))).toBeNull();
    expect(whyNotComparable(read('rainbow'), read('wind'))).toBe('text');
    expect(whyNotComparable(read('rainbow', 'a'), read('rainbow', 'b'))).toBe('mic');
    expect(whyNotComparable(read('rainbow', 'a'), read('wind', 'b'))).toBe('mic');
  });
  it('a large change between two texts makes no claim and says why', () => {
    const a = { value: 1.0, ci: [0.99, 1.01] as [number, number], setup: read('rainbow') };
    const b = { value: 1.3, ci: [1.29, 1.31] as [number, number], setup: read('wind') };
    const c = reliableChange(a, b, SDC_SCALE_REL)!;
    expect(c.comparable).toBe(false);
    expect(c.why).toBe('text');
    expect(c.reliable).toBe(false);
    expect(direction(c)).toBe('none');
    expect(reliableChange(a, { ...b, setup: read('rainbow') }, SDC_SCALE_REL)!.why).toBeNull();
  });
});
