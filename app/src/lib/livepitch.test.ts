// Live pitch: the classifier (flags, octave jumps, range) on frame sequences, and the stream on synthetic voices with the real dsp WASM.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { loadDsp, type Dsp } from './dsp';
import {
  Classifier,
  FLOOR_HZ,
  HOP_S,
  HOLD_JUMP,
  HOLD_OCT,
  PitchStream,
  reading,
  type Frame,
} from './livepitch';

const run = (fs: number[]) => {
  const c = new Classifier();
  const rev = fs.map((f) => c.push(f));
  return { c, rev, states: c.frames.map((x) => x.st) };
};
const steady = (f: number, n: number) => Array<number>(n).fill(f);

describe('Classifier', () => {
  it('counts a steady voice and marks silence as a gap', () => {
    const { states } = run([...steady(190, 10), ...steady(0, 5), ...steady(191, 5)]);
    expect(states.slice(0, 10)).toEqual(Array(10).fill('ok'));
    expect(states.slice(10, 15)).toEqual(Array(5).fill('gap'));
    expect(states.slice(15)).toEqual(Array(5).fill('ok'));
  });
  it('flags a single octave error and does not count it', () => {
    const { states } = run([...steady(190, 10), 95, ...steady(190, 5)]);
    expect(states[10]).toBe('oct');
    expect(states[11]).toBe('ok');
    const { states: up } = run([...steady(190, 10), 380, 190]);
    expect(up[10]).toBe('oct');
  });
  it('flags a sudden jump that does not hold', () => {
    const { states } = run([...steady(190, 10), 240, 243, ...steady(190, 5)]);
    expect(states.slice(10, 12)).toEqual(['unsure', 'unsure']);
    expect(states[12]).toBe('ok');
  });
  it('accepts a real move once it holds, counting the held frames', () => {
    const { c, rev } = run([...steady(190, 10), ...steady(240, HOLD_JUMP + 2)]);
    expect(c.frames.slice(10).every((f) => f.st === 'ok')).toBe(true);
    expect(rev[10 + HOLD_JUMP - 1]).toBe(10);
  });
  it('holds an octave leap to a longer test than an ordinary jump', () => {
    const { c } = run([...steady(190, 10), ...steady(95, HOLD_OCT - 1)]);
    expect(c.frames.slice(10).every((f) => f.st === 'oct')).toBe(true);
    const { c: d } = run([...steady(190, 10), ...steady(95, HOLD_OCT)]);
    expect(d.frames.slice(10).every((f) => f.st === 'ok')).toBe(true);
  });
  it('flags creak and the tracker floor', () => {
    const { states } = run([...steady(190, 5), FLOOR_HZ - 1, 190]);
    expect(states[5]).toBe('unsure');
  });
  it('takes any pitch as the start of a new phrase after a pause', () => {
    const { states } = run([...steady(190, 10), ...steady(0, 50), ...steady(120, 3)]);
    expect(states.slice(-3)).toEqual(['ok', 'ok', 'ok']);
  });
  it('a first frame has no level to compare with', () => {
    expect(run([300]).states).toEqual(['ok']);
  });
});

describe('reading', () => {
  const fr = (fs: number[]): Frame[] => run(fs).c.frames;
  it('smooths the newest counted frames and reports a voiced input', () => {
    const r = reading(fr(steady(190, 8)));
    expect(r.hz).toBeCloseTo(190, 5);
    expect(r.voiced).toBe(true);
  });
  it('shows no number while the newest frame is flagged', () => {
    const r = reading(fr([...steady(190, 8), 95]));
    expect(r.hz).toBeNull();
    expect(r.unsure).toBe(true);
    expect(r.voiced).toBe(true);
  });
  it('reports silence after 300 ms of gaps and counts the quiet time', () => {
    const r = reading(fr([...steady(190, 8), ...steady(0, 320 / 10)]));
    expect(r.voiced).toBe(false);
    expect(r.quietS).toBeCloseTo(0.32, 5);
    expect(reading([]).quietS).toBe(Infinity);
  });
});

// A harmonic voice with a given F0 track (Hz per 10 ms, 0 = silence) at `rate`.
function voice(f0: number[], rate: number, noise = 0): Float32Array {
  const n = Math.round(f0.length * HOP_S * rate);
  const x = new Float32Array(n);
  let ph = 0;
  let seed = 1;
  for (let i = 0; i < n; i++) {
    const f = f0[Math.min(f0.length - 1, Math.floor(i / rate / HOP_S))];
    ph += (2 * Math.PI * f) / rate;
    let v = 0;
    if (f > 0) for (let k = 1; k <= 8; k++) v += Math.sin(k * ph) / k;
    seed = (seed * 1664525 + 1013904223) >>> 0;
    x[i] = 0.12 * v + noise * ((seed / 2 ** 32) * 2 - 1);
  }
  return x;
}
let dsp: Dsp;
beforeAll(async () => {
  const b = readFileSync(resolve(process.cwd(), 'public/data/dsp.wasm'));
  dsp = await loadDsp(b);
});
const feed = (x: Float32Array, rate: number, block = 128) => {
  const s = new PitchStream((p, r) => dsp.f0Track(p, r), rate);
  for (let i = 0; i < x.length; i += block) s.push(x.subarray(i, i + block));
  return s;
};

describe('PitchStream on synthetic voices (real dsp WASM)', () => {
  it.each([16000, 44100, 48000])('tracks a steady 190 Hz voice at %i Hz', (rate) => {
    const s = feed(voice(steady(190, 150), rate), rate);
    const ok = s.cls.frames.filter((f) => f.st === 'ok');
    expect(ok.length).toBeGreaterThan(100);
    for (const f of ok.slice(5)) expect(Math.abs(f.f - 190)).toBeLessThan(3);
    // the first frames after the start may be flagged; none of the later ones is
    expect(s.cls.frames.slice(10, 100).every((f) => f.st === 'ok')).toBe(true);
  });
  it('follows a slide and keeps counting it (no false jumps)', () => {
    const f0 = Array.from({ length: 200 }, (_, i) => 150 * 2 ** (i / 200)); // one octave in 2 s
    const s = feed(voice(f0, 48000), 48000);
    const bad = s.cls.frames.slice(10, 180).filter((f) => f.st !== 'ok');
    expect(bad.length).toBeLessThanOrEqual(2);
  });
  it('emits the same frame numbers once, in order, whatever the block size', () => {
    const x = voice(steady(200, 100), 48000);
    for (const b of [64, 128, 480, 4800]) {
      const s = feed(x, 48000, b);
      s.cls.frames.forEach((f, k) => expect(f.i).toBe(k));
      expect(s.cls.frames.length).toBeGreaterThan(90);
    }
  });
  it('marks silence and noise as gaps, not pitch', () => {
    const silent = feed(new Float32Array(48000), 48000);
    expect(silent.cls.frames.every((f) => f.st === 'gap')).toBe(true);
    const noise = feed(voice(steady(0, 100), 48000, 0.2), 48000);
    const counted = noise.cls.frames.filter((f) => f.st === 'ok').length;
    expect(counted / noise.cls.frames.length).toBeLessThan(0.2);
  });
  it('finds the voice again after a pause', () => {
    const f0 = [...steady(180, 60), ...steady(0, 80), ...steady(180, 60)];
    const s = feed(voice(f0, 48000), 48000);
    const fr = s.cls.frames;
    expect(fr.slice(70, 130).filter((f) => f.st === 'gap').length).toBeGreaterThan(40);
    expect(fr.slice(150, 190).filter((f) => f.st === 'ok').length).toBeGreaterThan(25);
  });
});

describe('live latency (Node, real dsp WASM)', () => {
  it('a reading is ready within about 100 ms of the sound, and one update costs a few ms', () => {
    const rate = 48000;
    const x = voice(Array.from({ length: 400 }, (_, i) => 150 + 40 * Math.sin(i / 60)), rate); // 4 s of a moving voice
    const s = new PitchStream((p, r) => dsp.f0Track(p, r), rate);
    const cost: number[] = [];
    const age: number[] = [];
    for (let i = 0; i < x.length; i += 128) {
      const t = performance.now();
      const u = s.push(x.subarray(i, i + 128));
      if (u) {
        cost.push(performance.now() - t);
        // the newest frame is centred at its number times 10 ms; the audio heard so far ends at (i + 128) / rate
        age.push(((i + 128) / rate - u.frames[u.frames.length - 1].i * HOP_S) * 1000);
      }
    }
    const q = (v: number[], p: number) => [...v].sort((a, b) => a - b)[Math.floor(v.length * p)];
    console.log(
      `live latency (Node, 128-sample blocks at 48 kHz): ${cost.length} updates; one update median ${q(cost, 0.5).toFixed(2)} ms, p95 ${q(cost, 0.95).toFixed(2)} ms, max ${Math.max(...cost).toFixed(2)} ms; age of the newest frame when it is ready (sound to reading, before display): median ${q(age, 0.5).toFixed(0)} ms, p95 ${q(age, 0.95).toFixed(0)} ms, max ${Math.max(...age).toFixed(0)} ms`,
    );
    expect(q(cost, 0.95)).toBeLessThan(25);
    expect(q(age, 0.95)).toBeLessThan(110);
  });
});
