import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  CHECK_S,
  LEAD_S,
  LevelTracker,
  VOWEL_S,
  checkPhase,
  clock,
  expectedReadingS,
  meterPos,
  phaseFrac,
  zoneOf,
} from './level';
import { loadDsp } from './dsp';
import type { Thresholds } from './thresholds';
import { readDspThresholds } from '../../scripts/dsp-thresholds.mjs';

const T: Thresholds = { quietDbfs: -60, clipFracLimit: 5e-4, fullScale: 0.999 };
const amp = (db: number) => 10 ** (db / 20);

describe('thresholds come from the dsp crate', () => {
  it('match what the compiled WASM reports', async () => {
    const root = resolve(process.cwd(), '../');
    const t = readDspThresholds(root);
    const dsp = await loadDsp(
      readFileSync(resolve(process.cwd(), 'public/data/dsp.wasm')),
    );
    const noise = new Float32Array(16000).map(
      (_, i) => 0.1 * Math.sin(i * 0.3),
    );
    const r = dsp.check(noise, 16000);
    expect(r.thresholds.quiet_dbfs).toBe(t.quietDbfs);
    expect(r.thresholds.clip_frac).toBe(t.clipFracLimit);
    // the full-scale level: 0.999 counts as clipped, 0.998 does not
    const clip = (v: number) =>
      dsp.check(new Float32Array(16000).fill(v), 16000).clip_frac;
    expect(clip(t.fullScale)).toBe(1);
    expect(clip(t.fullScale - 0.001)).toBe(0);
  });
});

describe('level meter', () => {
  it('maps dB from the quiet limit (0) to full scale (1)', () => {
    expect(meterPos(0, T)).toBe(0);
    expect(meterPos(amp(-60), T)).toBeCloseTo(0, 6);
    expect(meterPos(amp(-30), T)).toBeCloseTo(0.5, 6);
    expect(meterPos(1, T)).toBe(1);
    expect(meterPos(10, T)).toBe(1);
  });
  it('words: the check limits decide too quiet and too loud', () => {
    expect(zoneOf(amp(-61), 0, T)).toBe('quiet');
    expect(zoneOf(amp(-45), 0, T)).toBe('bit-quiet'); // above the check limit: the check would pass
    expect(zoneOf(amp(-20), 0, T)).toBe('good');
    expect(zoneOf(amp(-5), 0, T)).toBe('bit-loud');
    expect(zoneOf(amp(-20), 5e-4, T)).toBe('good'); // at the limit, not above
    expect(zoneOf(amp(-20), 6e-4, T)).toBe('loud');
  });
  it('tracks the loud frames of the last second and the clipped share', () => {
    const tr = new LevelTracker(1000, 1);
    for (let i = 0; i < 100; i++) tr.push(i % 10 === 0 ? 0.1 : 0.0001, 0, 10);
    expect(tr.loud()).toBe(0.1); // a pause between words does not count
    for (let i = 0; i < 200; i++) tr.push(0.0001, 0, 10); // a second of silence: the voice has left the window
    expect(tr.loud()).toBe(0.0001);
    tr.push(0.5, 10, 10);
    expect(tr.clipShare()).toBeCloseTo(10 / 3010, 6);
  });
});

describe('sound check timing', () => {
  it('walks quiet, vowel, quiet over 5 s', () => {
    expect(CHECK_S).toBe(5);
    expect(checkPhase(0)).toBe(0);
    expect(checkPhase(LEAD_S)).toBe(1);
    expect(checkPhase(LEAD_S + VOWEL_S)).toBe(2);
    expect(phaseFrac(LEAD_S + VOWEL_S / 2)).toBeCloseTo(0.5, 6);
  });
});

describe('reading timing', () => {
  it('estimates from the word count', () => {
    expect(expectedReadingS('word '.repeat(150))).toBeCloseTo(60, 6);
    expect(clock(61.9)).toBe('1:01');
    expect(clock(-1)).toBe('0:00');
  });
});
