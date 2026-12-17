import { describe, expect, it } from 'vitest';
import {
  BASELINE_N,
  VQ_BAND_DB,
  VQ_F0_RANGE_ST,
  chartCaption,
  lastTwoOut,
  limitText,
  signedDb,
  spanFor,
  verdictOf,
  voiceQualityMeasure,
} from './voicequality';

const DAY = 86_400_000;
interface S {
  id: string;
  w?: number | null;
  c?: number | null;
  f0?: number | null;
  dev?: string;
}
const reading = (v: number | null | undefined) => ({
  value: v ?? null,
  unit: 'dB' as const,
  usable: v == null ? 0 : 500,
  tier: 'measured' as const,
  suppressed: v == null ? ('not-computed' as const) : null,
});
function sess(list: S[]) {
  return list.map((s, i) => ({
    id: s.id,
    createdAt: new Date(Date.UTC(2026, 9, 1) + i * 7 * DAY).toISOString(),
    source: 'microphone' as const,
    device: {
      userAgent: 'ua',
      label: s.dev ?? 'mic A',
      sampleRate: 16000,
    },
    result: {
      voice: {
        weight: { h1h2Star: reading(s.w) },
        cpps: { vowels: reading(s.c) },
        conditions: { f0MedianHz: s.f0 === undefined ? 190 : s.f0 },
      },
    } as never,
  }));
}
const W = (l: S[]) => voiceQualityMeasure(sess(l), 'weight');

describe('baseline', () => {
  it('uses the registered cross-session SDCs, the larger for H1*-H2*', () => {
    expect(VQ_BAND_DB).toEqual({ weight: 10.9, breath: 2.74 });
    expect(BASELINE_N).toBe(3);
  });

  it('first recordings show only the plain value, with how many are on this setup', () => {
    const m = W([{ id: 'a', w: 4 }, { id: 'b', w: 6 }]);
    expect(m.baseline).toBeNull();
    expect(m.points.map((p) => p.state)).toEqual(['nobase', 'nobase']);
    expect(m.points[1]).toMatchObject({ value: 6, change: null, nOnSetup: 2 });
  });

  it('the baseline is the mean of the first 3 usable recordings; they are marked and later ones are compared', () => {
    const m = W([
      { id: 'a', w: 4 },
      { id: 'q', w: null },
      { id: 'b', w: 6 },
      { id: 'c', w: 8 },
      { id: 'd', w: 20 },
      { id: 'e', w: 7 },
    ]);
    expect(m.baseline?.mean).toBe(6);
    expect(m.points.map((p) => p.inBaseline)).toEqual([true, false, true, true, false, false]);
    expect(m.points[1].state).toBe('quiet');
    const d = m.points[4];
    expect(d).toMatchObject({ state: 'compared', change: 14, out: true });
    expect(verdictOf(d)).toBe('higher');
    expect(m.points[5]).toMatchObject({ change: 1, out: false });
    expect(verdictOf(m.points[5])).toBe('within');
    expect(verdictOf(m.points[0])).toBeNull();
  });

  it('a change of exactly the band is within noise; below the baseline is lower', () => {
    const m = W([
      { id: 'a', w: 0 },
      { id: 'b', w: 0 },
      { id: 'c', w: 0 },
      { id: 'd', w: 10.9 },
      { id: 'e', w: -10.91 },
    ]);
    expect(m.points[3].out).toBe(false);
    expect(verdictOf(m.points[4])).toBe('lower');
  });

  it('a recording on another microphone is not compared, and does not count towards the baseline', () => {
    const m = W([
      { id: 'a', w: 1 },
      { id: 'b', w: 2, dev: 'mic B' },
      { id: 'c', w: 3 },
      { id: 'd', w: 3 },
      { id: 'e', w: 40, dev: 'mic B' },
      { id: 'f', w: 5 },
    ]);
    expect(m.baseline?.mean).toBeCloseTo(7 / 3);
    expect(m.points[4]).toMatchObject({ state: 'device', change: null });
    expect(m.points[5].state).toBe('compared');
    // the early recording on mic B was before any baseline existed: it is not part of it
    expect(m.points[1]).toMatchObject({ inBaseline: false, state: 'device' });
  });

  it('pitch outside the baseline range gives no comparison; inside it does', () => {
    expect(VQ_F0_RANGE_ST).toBeCloseTo(3.8, 6);
    const m = W([
      { id: 'a', w: 1, f0: 190 },
      { id: 'b', w: 1, f0: 190 },
      { id: 'c', w: 1, f0: 190 },
      { id: 'd', w: 2, f0: 190 * 2 ** (3.7 / 12) },
      { id: 'e', w: 2, f0: 190 * 2 ** (3.9 / 12) },
      { id: 'g', w: 2, f0: null },
    ]);
    expect(m.points.map((p) => p.state).slice(3)).toEqual(['compared', 'f0', 'compared']);
  });

  it('a session stored without voice measures is not measured', () => {
    const l = sess([{ id: 'a', w: 1 }]);
    (l[0].result as { voice?: unknown }).voice = undefined;
    expect(voiceQualityMeasure(l, 'breath').points[0].state).toBe('quiet');
  });

  it('breathiness uses CPPS with its own band', () => {
    const m = voiceQualityMeasure(
      sess([
        { id: 'a', c: 14 },
        { id: 'b', c: 14 },
        { id: 'c', c: 14 },
        { id: 'd', c: 17 },
      ]),
      'breath',
    );
    expect(m.bandDb).toBe(2.74);
    expect(m.points[3]).toMatchObject({ change: 3, out: true });
  });
});

describe('wording and scale', () => {
  const mk = (ch: number[]) =>
    W([
      { id: 'a', w: 0 },
      { id: 'b', w: 0 },
      { id: 'c', w: 0 },
      ...ch.map((w, i) => ({ id: `x${i}`, w })),
    ]);
  it('describes the last two recordings only when both are outside on the same side', () => {
    expect(lastTwoOut(mk([1, 12, 13]).points)).toBe('higher');
    expect(lastTwoOut(mk([-12, -13]).points)).toBe('lower');
    expect(lastTwoOut(mk([12, -13]).points)).toBeNull();
    expect(lastTwoOut(mk([12, 1]).points)).toBeNull();
    expect(chartCaption(mk([12, 13]))).toMatch(/last 2 recordings are above the band.*Keep recording/);
    expect(chartCaption(mk([1, -2]))).toMatch(/within noise/);
    expect(chartCaption(mk([12, 1, 2]))).toBe('1 of 3 recordings since your baseline is outside the band.');
    expect(chartCaption(mk([]))).toMatch(/No recordings after/);
  });
  it('picks a round span that holds the band and the changes', () => {
    expect(spanFor(10.9, [3])).toBe(25);
    expect(spanFor(2.74, [1])).toBe(6);
    expect(spanFor(2.74, [9])).toBe(10);
  });
  it('states the limit of a plain reading', () => {
    expect(limitText('weight', 120)).toContain('4.1 dB');
    expect(limitText('weight', null)).not.toContain('off by');
    expect(limitText('breath', 120)).toContain('2.7 dB');
    expect(signedDb(-1.25)).toBe('\u22121.3');
    expect(signedDb(0)).toBe('+0.0');
  });
});
