import { describe, expect, it } from 'vitest';
import { medianF0Ci } from './bootstrap';

// AR(1) log-pitch around 200 Hz, 10 ms frames, 30% unvoiced: a slowly gliding series like speech.
function series(n: number, seed: number, phi = 0.97, sd = 0.01) {
  let a = seed;
  const rnd = () => (a = (a * 1664525 + 1013904223) >>> 0) / 4294967296;
  const gauss = () =>
    Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
  let x = 0;
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    x = phi * x + sd * gauss();
    out[i] = rnd() < 0.3 ? 0 : 200 * Math.exp(x);
  }
  return out;
}
const med = (t: Float32Array) => {
  const v = Array.from(t)
    .filter((x) => x > 0)
    .sort((a, b) => a - b);
  return v[v.length >> 1];
};

describe('moving-block bootstrap for the median F0', () => {
  it('brackets the median, is repeatable, and is wider than a frame-wise bootstrap (blocks of 1 frame)', () => {
    const t = series(3000, 5);
    const ci = medianF0Ci(t)!;
    expect(ci[0]).toBeLessThan(med(t));
    expect(ci[1]).toBeGreaterThan(med(t));
    expect(medianF0Ci(t)).toEqual(ci);
    const iid = medianF0Ci(t, { blockS: 0.01 })!;
    expect(ci[1] - ci[0]).toBeGreaterThan(1.5 * (iid[1] - iid[0]));
  });
  it('covers the true centre (200 Hz) at roughly the nominal rate over many series', () => {
    let hit = 0;
    const R = 60;
    for (let r = 0; r < R; r++) {
      const ci = medianF0Ci(series(3000, 100 + r), { n: 300, seed: r + 1 })!;
      if (ci[0] <= 200 * 1.0 && ci[1] >= 200) hit++;
    }
    expect(hit / R).toBeGreaterThan(0.8); // nominal 0.95; a short test with an autocorrelated series is allowed some slack
  });
  it('gives no interval for a short or unvoiced track', () => {
    expect(medianF0Ci(new Float32Array(50).fill(200))).toBeNull();
    expect(medianF0Ci(new Float32Array(3000))).toBeNull();
  });
});

describe('censored frames', () => {
  it('leaves floor-locked frames out of the interval', () => {
    const track = Array.from({ length: 600 }, (_, i) =>
      i % 3 === 0 ? 62 : 200,
    );
    const ci = medianF0Ci(track)!;
    expect(ci[0]).toBeGreaterThan(190);
  });
});
