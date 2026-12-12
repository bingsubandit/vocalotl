import { describe, expect, it } from 'vitest';
import {
  CHI2_2_95,
  compareRatio,
  densityRegions,
  hitsYou,
  makePicker,
  makeScales,
  nearestMark,
  OVERLAP_PX,
  pathArea,
  summarize,
  toScreen,
  youEllipse,
  type MapUser,
} from './mapgeom';
import { ALL_ON, chipCounts, visibleMask } from './mapfilter';
import { cubicBezier, ease, parseMs } from './mapmotion';
import type { Reference } from './reference';

// A small deterministic cloud (LCG), so every number here is reproducible.
function cloud(n: number): Reference {
  let s = 12345;
  const u = () => (s = (s * 1664525 + 1013904223) % 2 ** 32) / 2 ** 32;
  const r: Reference = {
    n,
    f0: [],
    scale: [],
    lo: [],
    hi: [],
    label: [],
    corpus: [],
    clip: [],
  };
  for (let i = 0; i < n; i++) {
    const f = i % 2 === 0;
    r.f0.push((f ? 200 : 115) * Math.exp(0.15 * (u() + u() - 1)));
    r.scale.push((f ? 1.12 : 0.95) + 0.06 * (u() + u() - 1));
    r.label.push(f ? 'F' : 'M');
    r.corpus.push(i % 3 === 0 ? 'VCTK' : 'LibriSpeech');
    r.clip!.push(i % 5 === 0 ? `c${i}` : '');
  }
  return r;
}
const ref = cloud(300);
const sc = makeScales(ref);
const bx = (i: number) => sc.x(ref.f0[i]);
const by = (i: number) => sc.y(ref.scale[i]);
const all = Array.from({ length: ref.n }, (_, i) => i);

describe('Delaunay picking', () => {
  const picker = makePicker(all, bx, by);
  it('agrees with a brute-force nearest search at every zoom and pointer position', () => {
    let s = 7;
    const u = () => (s = (s * 1103515245 + 12345) % 2 ** 31) / 2 ** 31;
    for (let t = 0; t < 400; t++) {
      const k = 1 + 11 * u();
      const v = {
        k,
        x: -u() * 300 * (k - 1) * 0.3,
        y: -u() * 200 * (k - 1) * 0.3,
      };
      const px = 60 + u() * 560;
      const py = 14 + u() * 380;
      const radius = u() < 0.5 ? 14 : 24;
      // brute force on zoomed screen coordinates
      let best = -1;
      let bd = Infinity;
      for (const i of all) {
        const [x, y] = toScreen(v, bx(i), by(i));
        const d = Math.hypot(x - px, y - py);
        if (d < bd) {
          bd = d;
          best = i;
        }
      }
      expect(picker.nearest(v, px, py, radius)).toBe(
        bd <= radius ? best : null,
      );
    }
  });
  it('matches the unzoomed nearestMark of the old picker at zoom 1', () => {
    const v = { k: 1, x: 0, y: 0 };
    for (const i of [3, 42, 99, 250]) {
      const old = nearestMark(
        ref,
        undefined,
        sc.x,
        sc.y,
        bx(i) + 3,
        by(i) - 2,
        14,
      );
      expect(picker.nearest(v, bx(i) + 3, by(i) - 2, 14)).toBe(
        old?.index ?? null,
      );
    }
  });
  it('uses the larger radius for touch than for a mouse', () => {
    const v = { k: 1, x: 0, y: 0 };
    expect(picker.nearest(v, bx(5) + 20, by(5), 14)).not.toBe(5);
    expect(picker.nearest(v, bx(5) + 20, by(5), 24)).toBe(5);
  });
  it('lists the voices within 6 px of the picked one (the overlap chooser), and splits them when zoomed in', () => {
    const r: Reference = {
      n: 4,
      f0: [150, 150, 150, 300],
      scale: [1, 1, 1, 1.2],
      lo: [],
      hi: [],
      label: ['F', 'F', 'M', 'M'],
      corpus: [],
    };
    const s2 = makeScales(r);
    // voices 0, 1, 2: 0 and 1 coincide, 2 is 3 px to the right (in screen px)
    const x = (i: number) => s2.x(r.f0[i]) + (i === 2 ? 3 : 0);
    const y = (i: number) => s2.y(r.scale[i]);
    const p = makePicker([0, 1, 2, 3], x, y);
    const v1 = { k: 1, x: 0, y: 0 };
    expect(p.here(v1, 0).sort()).toEqual([0, 1, 2]);
    expect(p.here(v1, 3)).toEqual([3]);
    // at 12x the 3 px become 36 px: two voices are no longer "here"
    const v12 = { k: 12, x: 0, y: 0 };
    expect(p.here(v12, 2)).toEqual([2]);
    expect(OVERLAP_PX).toBe(6);
  });
  it('an empty or filtered set picks nothing', () => {
    const p = makePicker([], bx, by);
    expect(p.nearest({ k: 1, x: 0, y: 0 }, 100, 100, 24)).toBeNull();
    const only = makePicker([3], bx, by);
    expect(only.nearest({ k: 1, x: 0, y: 0 }, bx(3), by(3), 14)).toBe(3);
    expect(only.nearest({ k: 1, x: 0, y: 0 }, bx(4), by(4), 14)).toBeNull();
  });
  it('You wins within 24 px of the zoomed marker', () => {
    const v = { k: 4, x: -100, y: -50 };
    const [x, y] = toScreen(v, 300, 200);
    expect(hitsYou(v, 300, 200, x + 20, y)).toBe(true);
    expect(hitsYou(v, 300, 200, x + 30, y)).toBe(false);
  });
});

describe('You: 95% region', () => {
  const user: MapUser = {
    f0: 180,
    f0Ci: [160, 200],
    scale: 1.05,
    ci: [1.0, 1.12],
  };
  const id = (v: number) => v;
  const pts = youEllipse(user, Math.log, id, 360);
  it('is a polygon around the point whose extremes are the 95% ranges scaled by sqrt(chi2_2(0.95))/1.96', () => {
    const f = Math.sqrt(CHI2_2_95) / 1.96;
    expect(CHI2_2_95).toBeCloseTo(5.9915, 3);
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    expect(Math.max(...xs)).toBeCloseTo(
      Math.log(180) + f * (Math.log(200) - Math.log(180)),
      6,
    );
    expect(Math.min(...xs)).toBeCloseTo(
      Math.log(180) - f * (Math.log(180) - Math.log(160)),
      6,
    );
    expect(Math.max(...ys)).toBeCloseTo(1.05 + f * 0.07, 6);
    expect(Math.min(...ys)).toBeCloseTo(1.05 - f * 0.05, 6);
  });
  it('contains the point, and its area is pi times the product of the semi-axes (half-ellipses of each side)', () => {
    const f = Math.sqrt(CHI2_2_95) / 1.96;
    const ax = [
      Math.log(180) - Math.log(160),
      Math.log(200) - Math.log(180),
    ].map((a) => f * a);
    const ay = [0.05, 0.07].map((a) => f * a);
    const area = (Math.PI / 4) * (ax[0] + ax[1]) * (ay[0] + ay[1]);
    let a = 0;
    for (let i = 0; i < pts.length; i++) {
      const [x1, y1] = pts[i];
      const [x2, y2] = pts[(i + 1) % pts.length];
      a += x1 * y2 - x2 * y1;
    }
    expect(Math.abs(a / 2)).toBeCloseTo(area, 4);
    // winding number around (ln 180, 1.05) is 1: every edge turns the same way
    const cx = Math.log(180);
    let ang = 0;
    for (let i = 0; i < pts.length; i++) {
      const [x1, y1] = pts[i];
      const [x2, y2] = pts[(i + 1) % pts.length];
      ang += Math.atan2(
        (x1 - cx) * (y2 - 1.05) - (y1 - 1.05) * (x2 - cx),
        (x1 - cx) * (x2 - cx) + (y1 - 1.05) * (y2 - 1.05),
      );
    }
    expect(Math.abs(ang)).toBeCloseTo(2 * Math.PI, 6);
  });
});

describe('compare with me', () => {
  it('is 12 log2 r semitones and (r - 1) percent', () => {
    expect(compareRatio(2).semitones).toBeCloseTo(12, 9);
    expect(compareRatio(2).percent).toBeCloseTo(100, 9);
    expect(compareRatio(0.5).semitones).toBeCloseTo(-12, 9);
    expect(compareRatio(0.5).percent).toBeCloseTo(-50, 9);
    expect(compareRatio(1)).toEqual({ semitones: 0, percent: 0 });
    expect(compareRatio(220 / 180).semitones).toBeCloseTo(3.47, 2);
  });
});

describe('density regions', () => {
  it('the 50% region lies inside the 90% region and is smaller; both follow the cloud', () => {
    const pts: [number, number][] = [];
    let s = 99;
    const u = () => (s = (s * 1664525 + 1013904223) % 2 ** 32) / 2 ** 32;
    for (let i = 0; i < 600; i++)
      pts.push([
        300 + 40 * (u() + u() + u() - 1.5),
        200 + 20 * (u() + u() + u() - 1.5),
      ]);
    const [d50, d90] = densityRegions(pts, 640, 440);
    const a50 = pathArea(d50);
    const a90 = pathArea(d90);
    expect(a50).toBeGreaterThan(0);
    expect(a90).toBeGreaterThan(a50 * 1.5);
    // centred on the cloud
    const nums = d90
      .match(/[\d.]+ [\d.]+/g)!
      .map((p) => p.split(' ').map(Number));
    const mx = nums.reduce((a, p) => a + p[0], 0) / nums.length;
    const my = nums.reduce((a, p) => a + p[1], 0) / nums.length;
    expect(Math.abs(mx - 300)).toBeLessThan(15);
    expect(Math.abs(my - 200)).toBeLessThan(10);
  });
  it('holds the stated share of the points (50% region ~ half, 90% region ~ nine tenths)', () => {
    const pts: [number, number][] = [];
    let s = 3;
    const u = () => (s = (s * 1664525 + 1013904223) % 2 ** 32) / 2 ** 32;
    for (let i = 0; i < 1500; i++)
      pts.push([
        320 + 50 * (u() + u() + u() - 1.5),
        220 + 30 * (u() + u() + u() - 1.5),
      ]);
    const [d50, d90] = densityRegions(pts, 640, 440);
    const inside = (d: string, p: [number, number]) => {
      let c = false;
      for (const ring of d.split('M').filter(Boolean)) {
        const q = ring
          .replace('Z', '')
          .split('L')
          .map((t) => t.split(' ').map(Number));
        for (let i = 0, j = q.length - 1; i < q.length; j = i++)
          if (
            q[i][1] > p[1] !== q[j][1] > p[1] &&
            p[0] <
              ((q[j][0] - q[i][0]) * (p[1] - q[i][1])) / (q[j][1] - q[i][1]) +
                q[i][0]
          )
            c = !c;
      }
      return c;
    };
    const f50 = pts.filter((p) => inside(d50, p)).length / pts.length;
    const f90 = pts.filter((p) => inside(d90, p)).length / pts.length;
    expect(f50).toBeGreaterThan(0.38);
    expect(f50).toBeLessThan(0.62);
    expect(f90).toBeGreaterThan(0.8);
    expect(f90).toBeLessThan(0.97);
  });
  it('gives empty paths for fewer than three points', () => {
    expect(densityRegions([[1, 1]], 100, 100)).toEqual(['', '']);
  });
});

describe('filters', () => {
  it('counts each chip over the other chip groups and the table follows the same mask', () => {
    const f = { ...ALL_ON };
    const c = chipCounts(ref, f);
    expect(c.female + c.male).toBe(300);
    expect(c.librispeech + c.vctk).toBe(300);
    expect(c.clip).toBe(60);
    expect(c.shown).toBe(300);
    const noF = { ...f, female: false };
    expect(chipCounts(ref, noF).shown).toBe(c.male);
    const clipOnly = { ...f, clipOnly: true };
    const cc = chipCounts(ref, clipOnly);
    expect(cc.shown).toBe(60);
    expect(cc.female + cc.male).toBe(60); // group chips count what is left after the clip filter
    const m = visibleMask(ref, clipOnly);
    expect(summarize(ref, 'F', m).n + summarize(ref, 'M', m).n).toBe(cc.shown);
    expect(
      visibleMask(ref, { ...f, vctk: false, librispeech: false }).some(Boolean),
    ).toBe(false);
  });
  it('shows a speaker of unknown dataset only when both dataset chips are on', () => {
    const r: Reference = { ...ref, corpus: ref.corpus.map(() => '') };
    expect(visibleMask(r, ALL_ON).every(Boolean)).toBe(true);
    expect(visibleMask(r, { ...ALL_ON, vctk: false }).some(Boolean)).toBe(
      false,
    );
  });
});

describe('motion', () => {
  it('the --ease token is monotone, starts at 0, ends at 1 and is front-loaded', () => {
    expect(ease(0)).toBe(0);
    expect(ease(1)).toBe(1);
    let prev = 0;
    for (let t = 0.05; t <= 1; t += 0.05) {
      expect(ease(t)).toBeGreaterThanOrEqual(prev);
      prev = ease(t);
    }
    expect(ease(0.5)).toBeGreaterThan(0.8);
    expect(cubicBezier(0, 0, 1, 1)(0.3)).toBeCloseTo(0.3, 4); // linear
  });
  it('reads CSS durations', () => {
    expect(parseMs('320ms')).toBe(320);
    expect(parseMs(' 0.2s ')).toBe(200);
    expect(parseMs('x')).toBeNaN();
  });
});
