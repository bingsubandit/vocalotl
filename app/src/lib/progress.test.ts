import { describe, expect, it } from 'vitest';
import {
  baselineF0,
  calendar,
  methodBreaks,
  parseBand,
  semitones,
  series,
  timeDomain,
  TARGETS_KEY,
  loadTargets,
  saveTargets,
  trends,
  summaryCards,
  inRange,
  hzTicks,
  timeAxis,
  validBand,
  yScale,
} from './progress';
import { effectiveMethod, METHOD_VERSION } from './method';
import { compare } from './sessionview';
import { mkSession } from './testkit';

const S = (id: string, d: string, o = {}) => mkSession(id, `${d}T12:00:00Z`, o);

describe('F0 baseline and series', () => {
  it('semitones: an octave is 12', () => {
    expect(semitones(400, 200)).toBeCloseTo(12, 10);
  });
  it('the baseline pitch is the first measured one', () => {
    const l = [
      S('a', '2026-01-01', { f0MedianHz: NaN }),
      S('b', '2026-01-02', { f0MedianHz: 180 }),
    ];
    expect(baselineF0(l)).toBe(180);
  });
  it('series leaves unmeasured pitch out of the pitch chart', () => {
    const l = [
      S('a', '2026-01-01', { f0MedianHz: 200 }),
      S('b', '2026-01-08', { f0MedianHz: 260 }),
      S('c', '2026-01-15', { f0MedianHz: NaN }),
    ];
    // a pitch rise of more than 2 semitones no longer marks the resonance point: those sessions count
    expect(series(l, 'scale').every((p) => !('flag' in p))).toBe(true);
    expect(series(l, 'scale')).toHaveLength(3);
    expect(series(l, 'pitch').map((p) => p.id)).toEqual(['a', 'b']);
    expect(series(l, 'scale')[1].f0St).toBeCloseTo(semitones(260, 200), 10);
  });
});

describe('scales', () => {
  const l = [
    S('a', '2026-01-01'),
    S('b', '2026-01-31', { f0MedianHz: 240, f0MedianCi: [230, 250] }),
  ];
  it('the shared time domain is padded and ordered', () => {
    const t = l.map((s) => Date.parse(s.createdAt));
    const [a, b] = timeDomain(t);
    expect(a).toBeLessThan(t[0]);
    expect(b).toBeGreaterThan(t[1]);
    expect(timeDomain([5, 5])[1] - timeDomain([5, 5])[0]).toBeGreaterThan(0);
  });
  it('the pitch scale is logarithmic and holds bands, baseline and target', () => {
    const y = yScale('pitch', series(l, 'pitch'), [200, 150, 300], 150);
    const [d0, d1] = y.scale.domain();
    expect(d0).toBeLessThanOrEqual(150);
    expect(d1).toBeGreaterThanOrEqual(300);
    // equal ratios are equal distances
    expect(y.scale(200) - y.scale(400)).toBeCloseTo(
      y.scale(100) - y.scale(200),
      6,
    );
    expect(y.ticks.length).toBeGreaterThanOrEqual(2);
    expect(y.ticks.length).toBeLessThanOrEqual(5);
  });
  it('the resonance scale is linear and includes the target', () => {
    const y = yScale('scale', series(l, 'scale'), [1.2, 1.3], 150);
    const [d0, d1] = y.scale.domain();
    expect(d0).toBeLessThanOrEqual(0.98);
    expect(d1).toBeGreaterThanOrEqual(1.3);
    expect(y.scale(1.0)).toBeGreaterThan(y.scale(1.1));
  });
});

describe('method breaks', () => {
  it('marks where the method version changes', () => {
    const l = [
      S('a', '2026-01-01', { methodVersion: 1 }),
      S('b', '2026-01-03', { methodVersion: 1 }),
      S('c', '2026-01-05', { methodVersion: 2, scaleCriterion: 'fuse' }),
    ];
    const br = methodBreaks(series(l, 'scale'));
    expect(br).toHaveLength(1);
    expect(br[0]).toBe(
      (Date.parse(l[1].createdAt) + Date.parse(l[2].createdAt)) / 2,
    );
  });
});

describe('trend sentence', () => {
  const up = [
    S('a', '2026-01-01', { scale: 1.0, scaleCi: [0.98, 1.02] }),
    S('b', '2026-02-01', { scale: 1.12, scaleCi: [1.1, 1.14] }),
  ];
  it('appears only when the reliable-change rule says so', () => {
    const t = trends(up);
    expect(t).toHaveLength(1);
    expect(t[0].kind).toBe('scale');
    expect(t[0].dir).toBe('up');
    expect(Math.round(t[0].change.rel * 100)).toBe(12);
    const small = [
      up[0],
      S('c', '2026-02-01', { scale: 1.03, scaleCi: [1.01, 1.05] }),
    ];
    expect(trends(small)).toEqual([]);
  });
  it('is silent with a single session or when the method changed between the two', () => {
    expect(trends([up[0]])).toEqual([]);
    expect(
      trends([up[0], { ...up[1], methodVersion: 2, scaleCriterion: 'fuse' }]),
    ).toEqual([]);
  });
  it('pitch is reported when a pitch SDC exists (none yet in the app)', () => {
    const l = [
      S('a', '2026-01-01', { f0MedianHz: 200, f0MedianCi: [198, 202] }),
      S('b', '2026-02-01', { f0MedianHz: 240, f0MedianCi: [238, 242] }),
    ];
    expect(trends(l).some((t) => t.kind === 'pitch')).toBe(false);
    const t = trends(l, { scale: 0.05, f0: 0.05 }).find(
      (x) => x.kind === 'pitch',
    )!;
    expect(t.dir).toBe('up');
    expect(Math.round(t.change.rel * 100)).toBe(20);
  });
});

describe('targets', () => {
  it('validates bands', () => {
    expect(validBand([150, 200])).toBe(true);
    expect(validBand([200, 150])).toBe(false);
    expect(validBand([0, 5])).toBe(false);
    expect(validBand(null)).toBe(false);
  });
  it('parses the dialog fields with plain error sentences', () => {
    expect(parseBand('', '', 'Pitch')).toEqual({ band: null });
    expect(parseBand('150', '200,5', 'Pitch').band).toEqual([150, 200.5]);
    expect(parseBand('150', '', 'Pitch').error).toMatch(/enter both numbers/);
    expect(parseBand('210', '200', 'Pitch').error).toMatch(
      /lower number must be below/,
    );
    expect(parseBand('a', '2', 'Resonance').error).toMatch(/^Resonance:/);
  });
  it('round-trips through storage and ignores damaged values', () => {
    const mem = new Map<string, string>();
    const store = {
      getItem: (k: string) => mem.get(k) ?? null,
      setItem: (k: string, v: string) => void mem.set(k, v),
    };
    expect(loadTargets(store)).toEqual({ pitch: null, scale: null });
    saveTargets({ pitch: [160, 220], scale: null }, store);
    expect(loadTargets(store)).toEqual({ pitch: [160, 220], scale: null });
    mem.set(TARGETS_KEY, '{"pitch":[5,1],"scale":"x"}');
    expect(loadTargets(store)).toEqual({ pitch: null, scale: null });
    mem.set(TARGETS_KEY, 'not json');
    expect(loadTargets(store)).toEqual({ pitch: null, scale: null });
  });
});

describe('calendar strip', () => {
  it('12 weeks of 7 days, Monday first, last column holds today, counts sessions per day', () => {
    const now = new Date(2026, 11, 12, 15); // Saturday 12 Dec 2026
    const cal = calendar(
      [
        new Date(2026, 11, 12, 9).getTime(),
        new Date(2026, 11, 12, 20).getTime(),
        new Date(2026, 10, 2).getTime(),
      ],
      now,
      12,
    );
    expect(cal).toHaveLength(12);
    expect(cal.every((w) => w.length === 7)).toBe(true);
    expect(cal[11][0].date.getDay()).toBe(1);
    const today = cal[11][5];
    expect(today.date.getDate()).toBe(12);
    expect(today.n).toBe(2);
    expect(cal[11][6].future).toBe(true);
    expect(cal.flat().reduce((a, c) => a + c.n, 0)).toBe(3);
  });
});

describe('summary cards', () => {
  const a = S('a', '2026-01-01', {
    f0MedianHz: 168,
    f0MedianCi: [160, 176],
    scale: 0.94,
    scaleCi: [0.9, 0.98],
  });
  it('pitch is a plain difference, resonance a verdict only when reliable', () => {
    const near = S('b', '2026-02-01', {
      f0MedianHz: 193,
      f0MedianCi: [185, 201],
      scale: 0.99,
      scaleCi: [0.95, 1.03],
    });
    const c = summaryCards([a, near])!;
    expect(c.pitch.diff).toBe(25);
    expect(c.pitch.st).toBeCloseTo(12 * Math.log2(193 / 168), 6);
    expect(c.scale.dir).toBe('none');
    const far = S('c', '2026-02-01', { scale: 1.2, scaleCi: [1.18, 1.22] });
    expect(summaryCards([a, far])!.scale.dir).toBe('up');
  });
  it('is null with one session, and flags a method difference', () => {
    expect(summaryCards([a])).toBeNull();
    expect(
      summaryCards([
        a,
        { ...a, id: 'z', methodVersion: 2, scaleCriterion: 'fuse' },
      ])!.scale.methodDiffers,
    ).toBe(true);
  });
  it('method 2 that fell back to m0avg counts as method 1; only fuse is method 2', () => {
    const m1 = { ...a, methodVersion: 1 };
    const fuse = { ...a, id: 'f', methodVersion: 2, scaleCriterion: 'fuse' };
    const fb = { ...a, id: 'g', methodVersion: 2, scaleCriterion: 'm0avg' };
    const unk = { ...a, id: 'h', methodVersion: 2 };
    expect(summaryCards([m1, fuse])!.scale.methodDiffers).toBe(true);
    expect(summaryCards([m1, fb])!.scale.methodDiffers).toBe(false);
    expect(summaryCards([m1, unk])!.scale.methodDiffers).toBe(false);
    expect(summaryCards([fuse, fb])!.scale.methodDiffers).toBe(true);
    expect(series([m1, fb, fuse], 'scale').map((p) => p.method)).toEqual([
      1, 1, 2,
    ]);
  });
});

describe('time range and axes', () => {
  const now = Date.parse('2026-12-13T12:00:00Z');
  it('1M, 3M and All keep sessions by age', () => {
    const l = [
      S('a', '2026-06-01'),
      S('b', '2026-10-20'),
      S('c', '2026-12-10'),
    ];
    expect(inRange(l, '1m', now).map((s) => s.id)).toEqual(['c']);
    expect(inRange(l, '3m', now).map((s) => s.id)).toEqual(['b', 'c']);
    expect(inRange(l, 'all', now)).toHaveLength(3);
  });
  it('Hz ticks are round values, at most five', () => {
    expect(hzTicks(140, 240)).toEqual([150, 175, 200, 225]);
    expect(hzTicks(90, 330).length).toBeLessThanOrEqual(5);
  });
  it('a long span is labelled by month, a short one by day', () => {
    const d = (s: string) => Date.parse(s);
    const long = timeAxis([d('2026-10-14'), d('2026-12-16')], 800);
    expect(long.filter((t) => t.line)).toHaveLength(2); // Nov and Dec
    expect(long[0].line).toBe(false); // the left edge month, no line
    const short = timeAxis([d('2026-12-01'), d('2026-12-13')], 800);
    expect(short.every((t) => !t.line)).toBe(true);
  });
});

describe('effective method', () => {
  it('is 2 only for a method-2 session whose scale came from fuse', () => {
    expect(effectiveMethod({})).toBe(1);
    expect(effectiveMethod({ methodVersion: 1, scaleCriterion: 'fuse' })).toBe(
      1,
    );
    expect(effectiveMethod({ methodVersion: 2, scaleCriterion: 'fuse' })).toBe(
      2,
    );
    expect(effectiveMethod({ methodVersion: 2, scaleCriterion: 'm0avg' })).toBe(
      1,
    );
    expect(effectiveMethod({ methodVersion: 2 })).toBe(1);
    expect(METHOD_VERSION).toBe(2);
  });
});

describe('session compare across methods', () => {
  it('no verdict when the effective methods differ; fallback pairs with method 1', () => {
    const m1 = S('a', '2026-01-01', { methodVersion: 1, scale: 1.0 });
    const fuse = S('b', '2026-01-08', {
      methodVersion: 2,
      scaleCriterion: 'fuse',
      scale: 1.3,
    });
    const fb = { ...fuse, scaleCriterion: 'm0avg' };
    const x = compare(m1, fuse).scale;
    expect(x.methodDiffers).toBe(true);
    expect(x.change).toBeNull();
    const y = compare(m1, fb).scale;
    expect(y.methodDiffers).toBe(false);
    expect(y.change!.reliable).toBe(true);
  });
});
