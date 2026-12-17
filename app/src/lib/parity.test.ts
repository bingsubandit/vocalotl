// Native/browser parity (plan M1b): the built dsp.wasm run in Node against the output of the same code run natively.
//
// golden.json is written by `crates/dsp/examples/parity_dump.rs` from tests/fixtures/fixture.wav (synthetic, see make_fixture.py)
// and the aligner's intervals in request.json; `crates/dsp/tests/parity_golden.rs` fails if the native code no longer gives the
// golden, so golden = native, and this test = WASM against golden. Regenerate both with `scripts/update-parity.sh`.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import {
  alignPassage,
  analysisRequest,
  createEngines,
  RATE,
  type Engines,
} from './analysis';
import { parseWav } from './audio';
import { PARITY_TOLERANCE, compareJson, type Mismatch } from './paritycompare';

const cwd = process.cwd();
const data = (f: string) => resolve(cwd, 'public/data', f);
const fx = (f: string) => resolve(cwd, 'tests/fixtures', f);
const readJson = (f: string) => JSON.parse(readFileSync(fx(f), 'utf8'));

let eng: Engines;
let pcm: Float32Array;
let request: ReturnType<typeof analysisRequest>;
let qualityRequest: { speech: number[][]; noise: number[][] };

beforeAll(async () => {
  vi.stubGlobal('fetch', async (u: string) => new Response(readFileSync(u)));
  eng = await createEngines({
    dsp: data('dsp.wasm'),
    alignWasm: data('align.wasm'),
    alignModel: data('align.bin'),
    graph: data('rainbow.graph'),
  });
  const b = readFileSync(fx('fixture.wav'));
  const rec = parseWav(
    b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer,
  )!;
  expect(rec.rate).toBe(RATE);
  pcm = rec.samples;
  const { iv } = alignPassage(eng, pcm);
  request = analysisRequest(iv);
  qualityRequest = { speech: iv.speech, noise: iv.noise };
});

describe('regenerate the parity inputs', () => {
  it.runIf(process.env.UPDATE_PARITY === '1')(
    'writes request.json and quality.json',
    () => {
      writeFileSync(
        fx('parity/request.json'),
        JSON.stringify(request) + '\n',
      );
      writeFileSync(
        fx('parity/quality.json'),
        JSON.stringify(qualityRequest) + '\n',
      );
    },
  );
});

describe.skipIf(process.env.UPDATE_PARITY === '1')('native/browser parity', () => {
  let golden: any; // eslint-disable-line @typescript-eslint/no-explicit-any
  beforeAll(() => {
    golden = readJson('parity/golden.json');
  });

  it('the committed request is what the app builds from this fixture today', () => {
    // If the aligner or the interval rules change, regenerate (scripts/update-parity.sh) so the native side sees the same input.
    expect(readJson('parity/request.json')).toEqual(
      JSON.parse(JSON.stringify(request)),
    );
    expect(readJson('parity/quality.json')).toEqual(qualityRequest);
  });

  const run = (name: string) => {
    const c = golden.cases.find((x: { name: string }) => x.name === name);
    const up = eng.dsp.resample(pcm, RATE, 48000);
    const rec = name === '16k' ? pcm : up;
    const p16 = name === '16k' ? pcm : eng.dsp.resample(up, 48000, RATE);
    const stats = (x: Float32Array) => {
      let s = 0,
        a = 0,
        q = 0;
      for (const v of x) {
        s += v;
        a += Math.abs(v);
        q += v * v;
      }
      const n = x.length;
      return {
        n,
        sum: s,
        sum_abs: a,
        sum_sq: q,
        samples: Array.from({ length: 16 }, (_, k) =>
          x[Math.floor((k * (n - 1)) / 15)],
        ),
      };
    };
    const wasm = {
      name,
      rate: rec === pcm ? RATE : 48000,
      check: eng.dsp.check(rec, rec === pcm ? RATE : 48000),
      analyze: eng.dsp.analyze(p16, RATE, request),
      quality: eng.dsp.quality(p16, RATE, qualityRequest),
      f0_track: Array.from(eng.dsp.f0Track(p16, RATE)),
      pcm16: stats(p16),
    };
    return { c, wasm, up: stats(up) };
  };

  for (const name of ['16k', '48k']) {
    it(`${name}: every field of check, analyze (pitch, resonance, weight, CPPS), quality and f0 track`, () => {
      const { c, wasm, up } = run(name);
      const bad: Mismatch[] = [];
      compareJson(c, JSON.parse(JSON.stringify(wasm)), PARITY_TOLERANCE, bad);
      if (name === '48k')
        compareJson(golden.upsampled48k, up, PARITY_TOLERANCE, bad, 'upsampled48k');
      if (process.env.PARITY_REPORT) writeFileSync(`${process.env.PARITY_REPORT}.${name}.json`, JSON.stringify(bad));
      expect(bad.slice(0, 20)).toEqual([]);
    });
  }

  it('the comparison would notice a change of method (0.01 dB in weight, 0.01 dB in CPPS, one frame fewer)', () => {
    const { wasm } = run('16k');
    const w = JSON.parse(JSON.stringify(wasm));
    for (const [k, d] of [
      ['h1h2_star_db', 0.01],
      ['h2h4_star_db', 0.01],
      ['h1a3_star_db', 0.01],
      ['cpps_praat_vowels_db', 0.01],
      ['cpps_praat_all_db', 0.01],
      ['n_frames_corrected', 1],
      ['cpps_praat_vowels_frames', 1],
    ] as const) {
      const bad: Mismatch[] = [];
      const m = JSON.parse(JSON.stringify(w));
      m.analyze.weight[k] += d;
      compareJson(golden.cases[0], m, PARITY_TOLERANCE, bad);
      expect(bad.map((b) => b.path), k).toEqual([`.analyze.weight.${k}`]);
    }
  });

  it('the weight and CPPS fields are present and finite on the fixture (not parity of two NaNs)', () => {
    const w = golden.cases[0].analyze.weight;
    for (const k of [
      'h1h2_star_db',
      'h2h4_star_db',
      'h1a3_star_db',
      'cpps_praat_vowels_db',
      'cpps_praat_all_db',
    ])
      expect(Number.isFinite(w[k]), k).toBe(true);
    expect(w.n_frames_corrected).toBeGreaterThan(100);
    expect(w.cpps_praat_vowels_frames).toBeGreaterThan(500);
    expect(w.cpps_praat_fit).toBe('robust');
  });
});
