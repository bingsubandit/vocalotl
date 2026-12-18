// Cue parity between the app and the batch pipeline that produced the model's training cues (crates/pipeline, `vocalotl-cues`).
// The golden `tests/fixtures/parity/model_cues.json` is the pipeline's output (crates/pipeline/tests/app_cues.rs) on the Rainbow Passage
// part of the synthetic fixture, clean and with mains hum added. The app path runs on the same audio. Both use the same dsp code (the
// pipeline natively, the app as WASM); what can differ is the alignment: the pipeline aligns strictly (every word is in its dictionary),
// the app with the robust graph a person's reading needs. Tolerances below are what that difference allowed on this fixture, with margin.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import { analyzeRecording, createEngines, type Engines } from './analysis';
import { parseWav } from './audio';
import { cueVector, estimateM3, type M3Model } from './m3';

const data = (f: string) => resolve(process.cwd(), 'public/data', f);
const golden = JSON.parse(
  readFileSync(
    resolve(process.cwd(), 'tests/fixtures/parity/model_cues.json'),
    'utf8',
  ),
) as Record<'clean' | 'hum', Record<string, number>>;
const model = JSON.parse(
  readFileSync(resolve(process.cwd(), '../bench/m3/m3_model.json'), 'utf8'),
) as M3Model;
let eng: Engines;
let fixture: Float32Array;

/** The passage part of fixture.wav, with the hum of crates/pipeline/tests/app_cues.rs when asked (16-bit rounding as there). */
function passage(hum: boolean): Float32Array {
  const a = 13 * 16000;
  const z = fixture.length - 2 * 16000;
  const out = new Float32Array(z - a);
  const tau = 2 * Math.PI;
  for (let i = 0; i < out.length; i++) {
    const t = i / 16000;
    const h = hum
      ? 32768 *
        (0.01 * Math.sin(tau * 50 * t) +
          0.005 * Math.sin(tau * 100 * t) +
          0.005 * Math.sin(tau * 150 * t))
      : 0;
    const x = Math.round(fixture[a + i] * 32768 + h);
    out[i] = Math.min(32767, Math.max(-32768, x)) / 32768;
  }
  return out;
}

beforeAll(async () => {
  vi.stubGlobal('fetch', async (u: string) => new Response(readFileSync(u)));
  eng = await createEngines({
    dsp: data('dsp.wasm'),
    alignWasm: data('align.wasm'),
    alignModel: data('align.bin'),
    graphs: { rainbow: data('rainbow.graph') },
  });
  const b = readFileSync(resolve(process.cwd(), 'tests/fixtures/fixture.wav'));
  fixture = parseWav(
    b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer,
  )!.samples;
});

/** Stated tolerance, absolute, in the model's units (semitones, ln units). Same code on the same audio; what differs is the alignment
 *  (strict in the pipeline, robust in the app). With the aligner retrained on our own MFA labels (2026-12-18) the two decodes no longer
 *  pick identical frames on this fixture: measured app minus pipeline, clean / hum, f0_med -0.0075 / -0.0095 st, f0_p90 +0.020 / +0.004 st,
 *  f0_sd +0.007 / +0.009 st, ln_s -0.0003 / -0.0002; f2n, ln_speak and vdisp below 1e-12. Tolerances: about 2.5x the largest of these. */
const TOL: Record<string, number> = {
  f0_med: 0.05,
  f0_p90: 0.05,
  f0_sd: 0.05,
  ln_s: 0.001,
  f2n: 1e-6,
  ln_speak: 1e-6,
  vdisp: 1e-6,
};

describe.each(['clean', 'hum'] as const)('app cues equal the pipeline cues (%s)', (variant) => {
  it('every model cue (and the stored H1*-H2* and CPPS) is within its tolerance', () => {
    const g = golden[variant];
    const r = analyzeRecording(eng, passage(variant === 'hum'), 16000);
    const { values } = cueVector(r.cues, model);
    const want: Record<string, number> = {
      f0_med: g.f0g_median_st_re100,
      f0_p90: g.f0g_p90_st_re100,
      f0_sd: g.f0g_sd_st,
      ln_s: Math.log(g.scale),
      f2n: g.f2_norm_median,
      ln_speak: Math.log(g.s_peak_hz_median),
      vdisp: g.vowel_dispersion,
    };
    const diffs: Record<string, number> = {};
    for (const k of Object.keys(TOL)) {
      const got = (values as Record<string, number>)[k];
      expect(Number.isFinite(got), `${k} is computed`).toBe(true);
      diffs[k] = got - want[k];
      expect(Math.abs(diffs[k]), `${variant} ${k}`).toBeLessThanOrEqual(TOL[k]);
    }
    console.log('app minus pipeline', variant, JSON.stringify(diffs));
    // the stored voice-quality measures still match the pipeline (they are not model inputs)
    expect(Math.abs(r.cues.h1h2StarDb! - g.h1h2_star_db)).toBeLessThan(1e-6);
    expect(Math.abs(r.cues.cppsDb! - g.cpps_praat_vowels_db)).toBeLessThan(1e-6);
    // and the whole chain: the app's cues go straight into the model
    const est = estimateM3(model, r.cues);
    expect(est.status).toBe('ok');
    if (est.status === 'ok') expect(est.missingCues).toEqual([]);
  });
});
