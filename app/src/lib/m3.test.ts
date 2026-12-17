import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import {
  bandOf,
  chi2Sf,
  cueVector,
  estimateM3,
  scoreVector,
  type M3Cue,
  type M3Input,
  type M3Model,
} from './m3';
import fixture from './m3_parity.fixture.json';

const root = path.join(__dirname, '../../..');
const modelPath = path.join(root, 'bench/m3/m3_model.json');
const model = JSON.parse(fs.readFileSync(modelPath, 'utf8')) as M3Model;
const frozen = JSON.parse(
  fs.readFileSync(path.join(root, 'bench/m3/FROZEN.json'), 'utf8'),
);
type Case = (typeof fixture.cases)[number];
const cases = fixture.cases as Case[];
const toValues = (c: Case) =>
  Object.fromEntries(
    Object.entries(c.values).map(([k, v]) => [k, v ?? NaN]),
  ) as Record<M3Cue, number>;

// App-level input rebuilt from the model-unit values (inverse of cueVector), so the whole mapping is under test.
function inputOf(c: Case): M3Input {
  const v = c.values;
  const nan = (x: number | null | undefined) => x ?? NaN;
  const hz = (st: number | null) => (st === null ? NaN : 100 * 2 ** (st / 12));
  const scale = v.ln_s === null ? NaN : Math.exp(v.ln_s);
  const half = 1.959963984540054 * Math.sqrt(c.v_ln_s);
  return {
    f0MedianHz: hz(v.f0_med),
    f0P90Hz: hz(v.f0_p90),
    f0SdSt: nan(v.f0_sd),
    f0VoicedSeconds: 10,
    scale,
    scaleCi: [scale * Math.exp(-half), scale * Math.exp(half)],
    f2NormMedian: v.f2n,
    sPeakHzMedian: v.ln_speak === null ? null : Math.exp(v.ln_speak),
    vowelDispersion: v.vdisp,
    h1h2StarDb: v.h1h2,
    cppsDb: v.cpps,
  };
}

describe('m3 model file', () => {
  it('matches the frozen package and holds aggregates only', () => {
    expect(model.provenance.params_vq_sha256).toBe(frozen.params_vq_sha256);
    expect(model.provenance.frozen_json_sha256).toBe(
      createHash('sha256')
        .update(fs.readFileSync(path.join(root, 'bench/m3/FROZEN.json')))
        .digest('hex'),
    );
    expect(fixture.params_vq_sha256).toBe(frozen.params_vq_sha256);
    expect(Object.keys(model).sort()).not.toEqual(
      expect.arrayContaining(['boots']),
    );
    for (const k of ['boots', 'pooled', 'delta', 'speakers', 'rows'])
      expect(JSON.stringify(Object.keys(model))).not.toContain(`"${k}"`);
    expect(fs.statSync(modelPath).size).toBeLessThan(20_000);
    expect(model.bands.cut_points).toEqual([0.1, 0.35, 0.65, 0.9]);
    expect(model.cues).toHaveLength(9);
  });
});

describe('m3 parity with the frozen Python model (1e-6)', () => {
  it('scoreVector: pTrue, llr, typicality, less-certain on every case', () => {
    let lc = 0;
    for (const c of cases) {
      const r = scoreVector(model, toValues(c), c.v_ln_s);
      expect(Math.abs(r.pTrue - c.p_true)).toBeLessThan(1e-6);
      expect(Math.abs(r.llr - c.llr)).toBeLessThan(1e-6);
      expect(Math.abs(r.typF - c.typ_F)).toBeLessThan(1e-6);
      expect(Math.abs(r.typM - c.typ_M)).toBeLessThan(1e-6);
      expect(r.lessCertain).toBe(c.less_certain);
      if (c.less_certain) lc++;
    }
    expect(lc).toBeGreaterThan(10);
  });

  it('estimateM3: app inputs map to the same pTrue, contributions and missing cues', () => {
    let ok = 0;
    for (const c of cases) {
      const nCore = model.core_cues.filter((k) => c.values[k as M3Cue] !== null).length;
      const r = estimateM3(model, inputOf(c));
      if (nCore < model.min_core_cues) {
        expect(r.status).toBe('unusable');
        continue;
      }
      expect(r.status).toBe('ok');
      if (r.status !== 'ok') continue;
      ok++;
      expect(Math.abs(r.pTrue - c.p_true)).toBeLessThan(1e-6);
      expect(r.lessCertain).toBe(c.less_certain);
      expect(r.modelSha).toBe(frozen.params_vq_sha256);
      expect(r.missingCues.sort()).toEqual(
        Object.keys(c.values)
          .filter((k) => c.values[k as keyof typeof c.values] === null)
          .sort(),
      );
      expect(Object.keys(r.cueContributions).sort()).toEqual(
        Object.keys(c.contributions).sort(),
      );
      for (const [k, v] of Object.entries(c.contributions))
        expect(
          Math.abs(r.cueContributions[k as M3Cue]! - (v as number)),
        ).toBeLessThan(1e-6);
    }
    expect(ok).toBeGreaterThan(150);
  });

  it('voice-quality missing is the same model on the core cues', () => {
    const c = cases.find((x) => Object.values(x.values).every((v) => v !== null))!;
    const full = estimateM3(model, inputOf(c));
    const noVq = estimateM3(model, {
      ...inputOf(c),
      h1h2StarDb: undefined,
      cppsDb: null,
    });
    expect(full.status).toBe('ok');
    expect(noVq.status).toBe('ok');
    if (noVq.status === 'ok') expect(noVq.missingCues).toEqual(['h1h2', 'cpps']);
  });
});

describe('m3 pieces', () => {
  it('chi-square tail matches known values', () => {
    expect(chi2Sf(3.841458820694124, 1)).toBeCloseTo(0.05, 12);
    expect(chi2Sf(5.991464547107979, 2)).toBeCloseTo(0.05, 12);
    expect(chi2Sf(16.918977604620448, 9)).toBeCloseTo(0.05, 12);
    expect(chi2Sf(0, 4)).toBe(1);
  });
  it('bands follow the cut points', () => {
    const cuts = model.bands.cut_points;
    expect([0, 0.0999, 0.1, 0.3499, 0.35, 0.6499, 0.65, 0.8999, 0.9, 1].map((p) => bandOf(p, cuts))).toEqual(
      [0, 0, 1, 1, 2, 2, 3, 3, 4, 4],
    );
  });
  it('short voicing drops the F0 cues; an unusable scale interval drops ln s', () => {
    const c = inputOf(cases[0]);
    const v = cueVector({ ...c, f0VoicedSeconds: 1.5 }, model).values;
    expect([v.f0_med, v.f0_p90, v.f0_sd].every(Number.isNaN)).toBe(true);
    const w = cueVector({ ...c, scaleCi: [0, 1] }, model).values;
    expect(Number.isNaN(w.ln_s)).toBe(true);
  });
  it('too few cues returns a reason', () => {
    const r = estimateM3(model, {
      f0MedianHz: 200,
      f0P90Hz: 250,
      f0SdSt: 3,
      f0VoicedSeconds: 0.5,
      scale: NaN,
      scaleCi: [NaN, NaN],
    });
    expect(r).toMatchObject({ status: 'unusable', reason: 'too_few_cues' });
  });
});
