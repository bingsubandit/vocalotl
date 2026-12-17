// The whole measurement pipeline on the synthetic fixture (tests/fixtures/make_fixture.py): real WASM, real aligner.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import {
  analyzeRecording,
  createEngines,
  extractIntervals,
  parseGraph,
  type Engines,
} from './analysis';
import { parseWav } from './audio';

const data = (f: string) => resolve(process.cwd(), 'public/data', f);
const fixture = resolve(process.cwd(), 'tests/fixtures/fixture.wav');
let eng: Engines;
let rec: { samples: Float32Array; rate: number };

beforeAll(async () => {
  vi.stubGlobal('fetch', async (u: string) => new Response(readFileSync(u)));
  eng = await createEngines({
    dsp: data('dsp.wasm'),
    alignWasm: data('align.wasm'),
    alignModel: data('align.bin'),
    graph: data('rainbow.graph'),
  });
  const b = readFileSync(fixture);
  rec = parseWav(
    b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer,
  )!;
});

describe('pipeline on the fixture', () => {
  it('reads the fixture', () => {
    expect(rec.rate).toBe(16000);
    expect(rec.samples.length / 16000).toBeGreaterThan(40);
  });

  it('measures pitch and resonance with uncertainty, and the passage is found', () => {
    const r = analyzeRecording(eng, rec.samples, rec.rate);
    console.log(
      'fixture result',
      JSON.stringify({ cues: r.cues, passage: r.passage }),
    );
    expect(r.passage.wordsFound / r.passage.wordsInScript).toBeGreaterThan(0.9);
    expect(r.passage.wordsFound).toBeLessThanOrEqual(r.passage.wordsInScript);
    expect(r.cues.f0MedianCi![0]).toBeLessThan(r.cues.f0MedianHz);
    expect(r.cues.f0MedianCi![1]).toBeGreaterThan(r.cues.f0MedianHz);
    expect(r.cues.vowelTokens).toBeGreaterThan(20);
    expect(r.cues.f0MedianHz).toBeGreaterThan(80);
    expect(r.cues.f0MedianHz).toBeLessThan(300);
    expect(r.cues.scaleCi[0]).toBeLessThanOrEqual(r.cues.scale);
    expect(r.cues.scaleCi[1]).toBeGreaterThanOrEqual(r.cues.scale);
    expect(r.cues.scale).toBeGreaterThan(0.7);
    expect(r.cues.scale).toBeLessThan(1.5);
    expect(r.checks.thresholds.provisional).toBe(true);
    expect(r.checks.findings.find((f) => f.id === 'gate')?.status).toBe('pass');
  });

  it('stores weight and CPPS with units, usable counts and method names', () => {
    const r = analyzeRecording(eng, rec.samples, rec.rate);
    const v = r.voice;
    for (const m of [
      v.weight.h1h2Star,
      v.weight.h2h4Star,
      v.weight.h1a3Star,
      v.cpps.vowels,
      v.cpps.all,
    ]) {
      expect(m.suppressed).toBeNull();
      expect(Number.isFinite(m.value)).toBe(true);
      expect(m.unit).toBe('dB');
      expect(m.tier).toBe('measured');
    }
    expect(v.weight.h1h2Star.usable).toBeGreaterThan(100);
    expect(v.cpps.vowels.usable).toBeGreaterThan(1000);
    expect(v.cpps.fit).toBe('robust');
    expect(v.conditions.f0MedianHz).toBeCloseTo(r.cues.f0MedianHz, 0);
    // the result is plain JSON: it survives the worker boundary, IndexedDB and the export file as it is
    expect(JSON.parse(JSON.stringify(r.voice))).toEqual(r.voice);
  });

  it('resamples a 48 kHz copy and still measures about the same', () => {
    const up = eng.dsp.resample(rec.samples, 16000, 48000);
    expect(up.length).toBe(rec.samples.length * 3);
    const a = analyzeRecording(eng, rec.samples, 16000);
    const b = analyzeRecording(eng, up, 48000);
    expect(Math.abs(b.cues.f0MedianHz - a.cues.f0MedianHz)).toBeLessThan(3);
    expect(Math.abs(b.cues.scale - a.cues.scale)).toBeLessThan(0.03);
  });

  it('a recording of only noise is refused with a plain error', () => {
    const noise = new Float32Array(16000 * 40).map(
      (_, i) => 0.001 * Math.sin(i * 12.9898),
    );
    expect(() => analyzeRecording(eng, noise, 16000)).toThrow();
  });
});

/** Mains hum: four harmonics of `mains` Hz, relative amplitudes 1, .7, .5, .35, total rms `db` dBFS, fixed phases. */
function addHum(x: Float32Array, rate: number, mains: number, db: number) {
  const shape = [1, 0.7, 0.5, 0.35];
  const scale =
    10 ** (db / 20) / Math.sqrt(shape.reduce((a, v) => a + (v * v) / 2, 0));
  const y = new Float32Array(x);
  for (let i = 0; i < y.length; i++) {
    let h = 0;
    for (let k = 0; k < 4; k++)
      h +=
        shape[k] *
        Math.sin(2 * Math.PI * mains * (k + 1) * (i / rate) + 0.9 * k);
    y[i] += scale * h;
  }
  return y;
}

describe('mains hum', () => {
  it('a 60 Hz hum in the fixture is found, flagged in plain words, and does not move the pitch', () => {
    const clean = analyzeRecording(eng, rec.samples, rec.rate);
    expect(clean.checks.findings.find((f) => f.id === 'hum')?.status).toBe(
      'pass',
    );
    expect(clean.flags.some((f) => f.id === 'hum')).toBe(false);
    const hum = analyzeRecording(
      eng,
      addHum(rec.samples, rec.rate, 60, -50),
      rec.rate,
    );
    const f = hum.checks.findings.find((f) => f.id === 'hum');
    expect(f?.status).toBe('suspect');
    expect(f?.value).toBe(60);
    const flag = hum.flags.find((f) => f.id === 'hum');
    expect(flag?.title).toBe('There is a steady hum in the background.');
    expect(flag?.fix).toBe('Unplug nearby chargers or move away from them.');
    expect(Math.abs(hum.cues.f0MedianHz - clean.cues.f0MedianHz)).toBeLessThan(
      3,
    );
    expect(hum.passage.creakFrac).toBeLessThan(0.1); // hum in pauses is not creak
  });

  it('the sound check take (quiet, aaah, quiet) with a 50 Hz hum is flagged, without it is not', () => {
    const rate = 16000;
    const take = new Float32Array(rate * 9);
    let seed = 1;
    const noise = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return (seed / 2 ** 32 - 0.5) * 0.0006;
    };
    for (let i = 0; i < take.length; i++) {
      const t = i / rate;
      take[i] = noise();
      if (t >= 3 && t < 6)
        for (let k = 1; k <= 10; k++)
          take[i] += (0.1 / k) * Math.sin(2 * Math.PI * 140 * k * t);
    }
    const quiet = eng.dsp.check(take, rate);
    expect(quiet.findings.find((f) => f.id === 'hum')?.status).toBe('pass');
    const hum = eng.dsp.check(addHum(take, rate, 50, -55), rate);
    const f = hum.findings.find((f) => f.id === 'hum');
    expect(f?.status).toBe('suspect');
    expect(f?.value).toBe(50);
  });
});

describe('interval extraction', () => {
  const graph = parseGraph('36,11,23|16,36,11,23;10,3');
  it('keeps vowels with upper-case labels, silence as noise and counts garbage', () => {
    const segs = [
      {
        kind: 'sil',
        word: 0,
        variant: 0,
        phone: 0,
        start: 0,
        end: 0.5,
        conf: 1,
      },
      {
        kind: 'phone',
        word: 0,
        variant: 0,
        phone: 1,
        start: 0.5,
        end: 0.6,
        conf: 0.9,
      }, // 11 = eh
      {
        kind: 'phone',
        word: 0,
        variant: 0,
        phone: 2,
        start: 0.6,
        end: 0.7,
        conf: 0.8,
      }, // 23 = n
      {
        kind: 'garbage',
        word: 0,
        variant: 0,
        phone: 0,
        start: 0.7,
        end: 0.9,
        conf: 0,
      },
    ];
    const r = extractIntervals(segs, graph);
    expect(r.vowels).toEqual([{ label: 'EH', start: 0.5, end: 0.6 }]);
    expect(r.noise).toEqual([[0, 0.5]]);
    expect(r.speech).toHaveLength(2);
    expect(r.garbage).toBeCloseTo(0.2);
  });
});
