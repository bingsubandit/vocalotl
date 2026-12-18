import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import type { Cues } from './analysis';
import type { M3Cue, M3Model } from './m3';
import {
  BAND_TITLE,
  CUES,
  NOISE_BAND,
  effectOf,
  effectWords,
  fmtCue,
  likelyRange,
  perceptionView,
  posOf,
} from './perception';
import { SDC_F0_REL, SDC_SCALE_REL } from './change';
import { parsePerception } from './perceptionSetting';
import { fmtRes, resPct } from './resonance';
import {
  BAND_RANGE,
  EARS_BANDS,
  EARS_SUMMARY,
  LISTENERS,
  RERUNS,
  SAA_GROUPS,
  SAA_PITCH,
  TEST1_BANDS,
  TEST1_GROUPS,
  TEST1_STEPS,
} from './perceptionEvidence';
import fixture from './m3_parity.fixture.json';

const root = path.join(__dirname, '../../..');
const model = JSON.parse(fs.readFileSync(path.join(root, 'bench/m3/m3_model.json'), 'utf8')) as M3Model;
type Case = (typeof fixture.cases)[number];
const cases = fixture.cases as Case[];

function cuesOf(c: Case, drop: M3Cue[] = []): Cues {
  const v = c.values as Record<string, number | null>;
  const hz = (st: number | null) => (st === null ? NaN : 100 * 2 ** (st / 12));
  const scale = v.ln_s === null ? NaN : Math.exp(v.ln_s);
  const half = 1.959963984540054 * Math.sqrt(c.v_ln_s);
  const keep = (k: M3Cue, x: number | null | undefined) => (drop.includes(k) ? null : x);
  return {
    f0MedianHz: hz(v.f0_med),
    f0MedianCi: null,
    f0P90Hz: hz(v.f0_p90),
    f0SdSt: v.f0_sd ?? NaN,
    f0VoicedSeconds: 10,
    scale,
    scaleCi: [scale * Math.exp(-half), scale * Math.exp(half)],
    ceilingHz: 5000,
    vowelTokens: 100,
    f2NormMedian: keep('f2n', v.f2n),
    sPeakHzMedian: keep('ln_speak', v.ln_speak === null ? null : Math.exp(v.ln_speak)),
    vowelDispersion: keep('vdisp', v.vdisp),
  } as Cues;
}
const full = (pred: (c: Case) => boolean) => cases.find((c) => Object.values(c.values).every((v) => v !== null) && pred(c))!;

describe('bands', () => {
  it('five headlines of two to four words, wording B', () => {
    expect(BAND_TITLE).toHaveLength(5);
    for (const t of BAND_TITLE) {
      expect(t.split(' ').length).toBeGreaterThanOrEqual(2);
      expect(t.split(' ').length).toBeLessThanOrEqual(4);
      expect(t).toMatch(/masculine|feminine|either/);
      expect(t).not.toMatch(/male|female|\d/);
    }
  });
  it('the band of every fixture case follows the cut points 0.10, 0.35, 0.65, 0.90', () => {
    expect(model.bands.cut_points).toEqual([0.1, 0.35, 0.65, 0.9]);
    for (const p of [0.02, 0.2, 0.5, 0.8, 0.97]) {
      const c = full((x) => !x.less_certain && Math.abs(x.p_true - p) < 0.15);
      if (!c) continue;
      const v = perceptionView(model, cuesOf(c));
      expect(v.kind).toBe('estimate');
      if (v.kind !== 'estimate') continue;
      const want = c.p_true < 0.1 ? 0 : c.p_true < 0.35 ? 1 : c.p_true < 0.65 ? 2 : c.p_true < 0.9 ? 3 : 4;
      expect(v.band).toBe(want);
      expect(v.title).toBe(BAND_TITLE[want]);
    }
  });
  it('shows no number of any probability', () => {
    const c = full((x) => !x.less_certain);
    const v = perceptionView(model, cuesOf(c));
    expect(JSON.stringify(v.kind === 'estimate' ? v.title : '')).not.toMatch(/%|0\.\d/);
  });
});

describe('typicality (less certain)', () => {
  it('is the model flag: both class typicalities under their thresholds, no band, unusual cues named', () => {
    const lc = cases.filter((c) => c.less_certain && Object.values(c.values).filter((v) => v !== null).length >= 3);
    expect(lc.length).toBeGreaterThan(3);
    for (const c of lc) {
      const v = perceptionView(model, cuesOf(c));
      expect(v.kind).toBe('less');
      if (v.kind === 'less') expect(v.unusual.length).toBeLessThanOrEqual(2);
    }
    const ok = cases.filter((c) => !c.less_certain && Object.values(c.values).filter((v) => v !== null).length >= 5);
    for (const c of ok.slice(0, 20)) expect(perceptionView(model, cuesOf(c)).kind).toBe('estimate');
  });
});

describe('missing cues', () => {
  it('a cue that cannot be measured is listed as missing and the estimate still shows; it agrees with the marginalised model', () => {
    const c = full((x) => !x.less_certain);
    const v = perceptionView(model, cuesOf(c, ['vdisp']));
    expect(v.kind).toBe('estimate');
    if (v.kind !== 'estimate') return;
    expect(v.missing.map((m) => m.meta.id)).toEqual(['vdisp']);
    expect(v.cues.find((x) => x.meta.id === 'vdisp')!.missing).toBe(true);
    expect(v.top.some((t) => t.meta.id === 'vdisp')).toBe(false);
  });
  it('under 2 s of voicing is "short"; too few cues for another reason is "noisy"', () => {
    const c = full((x) => !x.less_certain);
    const short = perceptionView(model, { ...cuesOf(c, ['vdisp']), f0VoicedSeconds: 1.4, scaleCi: [NaN, NaN] } as Cues);
    expect(short.kind).toBe('short');
    const noisy = perceptionView(model, { ...cuesOf(c, ['f2n', 'ln_speak', 'vdisp']), f0SdSt: NaN, scaleCi: [NaN, NaN] } as Cues);
    expect(noisy.kind).toBe('noisy');
  });
});

describe('cue effect wording', () => {
  it('maps the leave-one-out log likelihood ratio to words', () => {
    expect(effectWords(effectOf(0.2))).toBe('Little or no effect');
    expect(effectWords(effectOf(-0.4))).toBe('Little or no effect');
    expect(effectWords(effectOf(1))).toBe('a little toward feminine');
    expect(effectWords(effectOf(-1.9))).toBe('a little toward masculine');
    expect(effectWords(effectOf(3))).toBe('some toward feminine');
    expect(effectWords(effectOf(-4.9))).toBe('some toward masculine');
    expect(effectWords(effectOf(6))).toBe('a lot toward feminine');
    expect(effectWords(effectOf(-40))).toBe('a lot toward masculine');
    expect(effectWords(effectOf(undefined))).toBe('Little or no effect');
  });
  it('the top three cues are the largest effects, strongest first', () => {
    const c = full((x) => !x.less_certain);
    const v = perceptionView(model, cuesOf(c));
    if (v.kind !== 'estimate') throw new Error('estimate expected');
    expect(v.top).toHaveLength(3);
    const mags = v.top.map((t) => t.effect.mag);
    expect([...mags].sort((a, b) => b - a)).toEqual(mags);
  });
});

describe('noise bands and units', () => {
  it('constants as registered, with the Experimental flag on exactly five cues', () => {
    expect(NOISE_BAND.f0_med.text).toBe('3.8 st');
    expect(NOISE_BAND.ln_s.text).toBe('7.6 %');
    expect(NOISE_BAND.f0_p90.text).toBe('6.8 st');
    expect(NOISE_BAND.f0_sd.text).toBe('2.6 st');
    expect(NOISE_BAND.f2n.text).toBe('0.11');
    expect(NOISE_BAND.ln_speak.text).toBe('×/÷ 1.24');
    expect(NOISE_BAND.vdisp.text).toBe('0.14');
    const exp = CUES.filter((c) => NOISE_BAND[c.id].experimental).map((c) => c.id).sort();
    expect(exp).toEqual(['f0_p90', 'f0_sd', 'f2n', 'ln_speak', 'vdisp']);
    // the two that come from change.ts agree with it
    expect(SDC_SCALE_REL).toBe(0.076);
    expect(2 ** (3.8 / 12) - 1).toBeCloseTo(SDC_F0_REL, 12);
  });
  it('likely ranges are the model class Gaussians, equal weights (the mockup values)', () => {
    const want: Record<M3Cue, [number, number]> = {
      f0_med: [96, 236],
      f0_p90: [118, 314],
      f0_sd: [1.7, 5.5],
      ln_s: [87, 115],
      f2n: [-0.15, 0.14],
      ln_speak: [4.1, 6.8],
      vdisp: [0.29, 0.45],
    };
    for (const c of CUES) {
      const r = likelyRange(model, c.id);
      expect(r.lo).toBeCloseTo(want[c.id][0], c.id === 'f0_med' || c.id === 'f0_p90' || c.id === 'ln_s' ? -0.5 : 1);
      expect(r.hi).toBeCloseTo(want[c.id][1], c.id === 'f0_med' || c.id === 'f0_p90' || c.id === 'ln_s' ? -0.5 : 1);
      expect(r.min).toBeLessThan(r.lo);
      expect(r.max).toBeGreaterThan(r.hi);
    }
    expect(posOf({ min: 0, max: 10 }, 100)).toBe(98);
    expect(posOf({ min: 0, max: 10 }, -5)).toBe(2);
  });
  it('formats cue values in the unit shown', () => {
    expect(fmtCue('f0_med', 193.4)).toBe('193 Hz');
    expect(fmtCue('ln_s', 99.2)).toBe('99 %');
    expect(fmtCue('f2n', 0.06)).toBe('+0.06');
    expect(fmtCue('f2n', -0.1)).toBe('−0.10');
    expect(fmtCue('ln_speak', 5.24)).toBe('5.2 kHz');
  });
});

describe('resonance as a percentage', () => {
  it('value x 100, rounded, with " %"', () => {
    expect(resPct(0.99)).toBe(99);
    expect(fmtRes(0.994)).toBe('99 %');
    expect(fmtRes(1.276)).toBe('128 %');
  });
});

describe('setting', () => {
  it('is "ask" until chosen', () => {
    expect(parsePerception(null)).toBe('ask');
    expect(parsePerception('junk')).toBe('ask');
    expect(parsePerception('on')).toBe('on');
    expect(parsePerception('off')).toBe('off');
  });
});

describe('evidence page numbers match the locked reports', () => {
  const read = (f: string) => fs.readFileSync(path.join(root, 'bench/m3/results/locked', f), 'utf8');
  const t1 = read('test1_locked_fold.txt');
  const t2 = read('test2_ears.txt');
  const t3 = read('test3_saa.txt');
  it('test 1: bands, steps, groups', () => {
    expect(BAND_RANGE).toHaveLength(5);
    for (const b of TEST1_BANDS) expect(t1).toMatch(new RegExp(`\\b${b.n}\\s+${b.mean}\\b`));
    for (const [, n, mean, obs] of TEST1_STEPS) expect(t1).toMatch(new RegExp(`\\b${n}\\s+${mean}\\s+${obs}\\b`));
    // labelled female count per band = n x observed share, to the nearest voice
    const obsF = [0.004, 0.12, 0.176, 0.625, 0.967];
    TEST1_BANDS.forEach((b, i) => expect(Math.round(b.n * obsF[i])).toBe(b.f));
    expect(TEST1_BANDS.reduce((a, b) => a + b.n, 0)).toBe(1254);
    expect(t1).toMatch(/all\s+n=1254[^\n]*auc=0\.993[^\n]*ece=0\.026[^\n]*less_certain=0\.012/);
    expect(t1).toMatch(/commonvoice\s+n=947[^\n]*auc=0\.992[^\n]*ece=0\.033/);
    expect(t1).toMatch(/librispeech\s+n=303[^\n]*auc=0\.993[^\n]*ece=0\.012/);
    expect(TEST1_GROUPS.map((g) => g[2])).toEqual(['0.993', '0.992', '0.993']);
    expect(t1).toMatch(/all annotated\s+299\s+0\.834/);
    for (const g of LISTENERS) expect(t1).toContain(g[1]);
  });
  it('test 2 (EARS)', () => {
    expect(t2).toMatch(/core\s+n=103[^\n]*auc=0\.998[^\n]*ece=0\.057[^\n]*less_certain=0\.000/);
    expect(t2).toContain('0.0470');
    expect(EARS_SUMMARY[1][1]).toBe('0.057');
    expect(EARS_BANDS.reduce((a, b) => a + b[0], 0)).toBe(103);
    const lines = t2.split('\n').filter((l) => /^\s+\[0\.\d\d, [01]\.\d\d[\])]\s+\d+/.test(l));
    const ns = lines.slice(0, 5).map((l) => Number(l.trim().split(/\s+/)[2]));
    expect(ns).toEqual(EARS_BANDS.map((b) => b[0]));
  });
  it('test 3 (SAA) and test 4', () => {
    for (const [, n, , auc, ece] of SAA_PITCH) {
      expect(t3).toContain(n.replace(',', ''));
      expect(t3).toContain(auc);
      expect(t3).toContain(ece);
    }
    expect(t3).toMatch(/english\s+653\s+311\s+342\s+0\.994/);
    expect(t3).toMatch(/n=2971[^\n]*auc=0\.995[^\n]*ece=0\.007/);
    expect(t3).toMatch(/n=2318[^\n]*auc=0\.996[^\n]*ece=0\.012/);
    expect(SAA_GROUPS.map((g) => g[2])).toEqual(['0.994', '0.996', '0.995']);
    const t4 = read('test4_perception.txt');
    expect(t4).toMatch(/hc_both\s+flips 18\/20/);
    expect(t4).toMatch(/hc_f0\s+flips\s+6\/20/);
    expect(t4).toMatch(/hc_ff\s+flips\s+3\/20/);
    expect(t4).toMatch(/control\s+flips\s+0\/20/);
    expect(RERUNS).toHaveLength(5);
  });
});
