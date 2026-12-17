// M3c: the frozen M3 voice-quality model (bench/m3, frozen_params_vq.json) scored in the app. No UI here. The model file
// (public/data/m3_model.json, written by bench/m3/export_app.py) holds aggregates only. Maths mirrors bench/m3/model.py:
// one Gaussian per class on standardised cues; ln s carries its measurement variance; a new device has corpus offset 0 and
// extra variance tau2 on the corpus-effect cues; missing cues are marginalised exactly (the observed sub-vector).
// Parity with the Python model is tested in m3.test.ts against a committed fixture (bench/m3/gen_parity_fixture.py).
import type { Cues } from './analysis';

export interface M3Model {
  version: number;
  provenance: {
    frozen_json_sha256: string;
    params_vq_sha256: string;
    params_core_sha256: string;
    config_sha256: string;
  };
  cues: string[];
  core_cues: string[];
  voice_quality_cues: string[];
  ln_s_index: number;
  standardisation: { center: number[]; scale: number[] };
  classes: { order: ['F', 'M']; mu: number[][]; sigma: number[][][] };
  new_device_extra_var: number[];
  prior_female: number;
  typicality: { thresholds: { F: number; M: number } };
  bands: { cut_points: number[] };
  f0_min_voiced_s: number;
  min_core_cues: number;
}

/** Model cue names, in the model's order (features.py). */
export type M3Cue =
  | 'f0_med'
  | 'f0_p90'
  | 'f0_sd'
  | 'ln_s'
  | 'f2n'
  | 'ln_speak'
  | 'vdisp'
  | 'h1h2'
  | 'cpps';

/** What the app measures. The first group exists in `Cues` today; the second is being plumbed into the session by another
 *  track. TODO(m3): confirm these exact field names when that lands (a missing/undefined/NaN field is treated as a missing cue). */
export type M3Input = Pick<
  Cues,
  | 'f0MedianHz'
  | 'f0P90Hz'
  | 'f0SdSt'
  | 'f0VoicedSeconds'
  | 'scale'
  | 'scaleCi'
> & {
  /** `f2_norm_median` (dimensionless, as the dsp reports it). */
  f2NormMedian?: number | null;
  /** `s_peak_hz_median`, Hz; the model uses its natural log. */
  sPeakHzMedian?: number | null;
  /** `vowel_dispersion`. */
  vowelDispersion?: number | null;
  /** `dsp.weight.h1h2_star_db`: corrected H1*-H2*, dB. */
  h1h2StarDb?: number | null;
  /** `dsp.weight.cpps_praat_vowels_db`: CPPS over vowel frames, dB. */
  cppsDb?: number | null;
};

export type M3Reason = 'too_few_cues';

export type M3Result =
  | {
      status: 'unusable';
      reason: M3Reason;
      /** Cues that were usable. */
      observed: M3Cue[];
      missingCues: M3Cue[];
      modelSha: string;
    }
  | {
      status: 'ok';
      /** 0 (lowest P(F)) to 4: cut points 0.10, 0.35, 0.65, 0.90. Wording comes with the approved mockup. */
      band: 0 | 1 | 2 | 3 | 4;
      /** P(true class = F | cues): what the app shows (qualitatively). Not an interval, not a label probability. */
      pTrue: number;
      /** Both class typicalities are below their thresholds (the recording is atypical for both). */
      lessCertain: boolean;
      /** Per observed cue: log-likelihood ratio (nats, F over M) of all observed cues minus that of the others (leave one out). */
      cueContributions: Partial<Record<M3Cue, number>>;
      /** Log likelihood ratio with all observed cues (the sum of contributions is not this: cues are correlated). */
      logLikelihoodRatio: number;
      missingCues: M3Cue[];
      modelSha: string;
    };

const num = (x: unknown): number =>
  typeof x === 'number' && Number.isFinite(x) ? x : NaN;
const st = (hz: number) => (hz > 0 ? 12 * Math.log2(hz / 100) : NaN);
const ln = (x: number) => (x > 0 ? Math.log(x) : NaN);
const Z95 = 1.959963984540054;

/** Variance of ln s from its 95% interval (features.measurement_var_ln_s); NaN when unusable. */
export function measurementVarLnS(ci: readonly number[] | null | undefined) {
  if (!ci || ci.length < 2) return NaN;
  const lo = num(ci[0]);
  const hi = num(ci[1]);
  if (!(lo > 0 && hi > 0 && hi >= lo)) return NaN;
  return ((Math.log(hi) - Math.log(lo)) / (2 * Z95)) ** 2;
}

/** The model's cue vector in its units (NaN = missing) and the measurement variance of ln s (features.py). */
export function cueVector(
  c: M3Input,
  model: Pick<M3Model, 'f0_min_voiced_s'>,
): { values: Record<M3Cue, number>; vLnS: number } {
  // F0 cues are missing under 2 s of voicing (features.py F3); ln s with an unusable interval is missing as well (no corpus median to borrow).
  const f0ok = num(c.f0VoicedSeconds) >= model.f0_min_voiced_s;
  const v = measurementVarLnS(c.scaleCi);
  const lnS = ln(num(c.scale));
  const sOk = Number.isFinite(lnS) && Number.isFinite(v);
  return {
    values: {
      f0_med: f0ok ? st(num(c.f0MedianHz)) : NaN,
      f0_p90: f0ok ? st(num(c.f0P90Hz)) : NaN,
      f0_sd: f0ok ? num(c.f0SdSt) : NaN,
      ln_s: sOk ? lnS : NaN,
      f2n: num(c.f2NormMedian),
      ln_speak: ln(num(c.sPeakHzMedian)),
      vdisp: num(c.vowelDispersion),
      h1h2: num(c.h1h2StarDb),
      cpps: num(c.cppsDb),
    },
    vLnS: sOk ? v : 0,
  };
}

// ---------- linear algebra on the observed sub-vector ----------
function cholesky(a: number[][]): number[][] {
  const n = a.length;
  const l = a.map(() => new Array<number>(n).fill(0));
  for (let i = 0; i < n; i++)
    for (let j = 0; j <= i; j++) {
      let s = a[i][j];
      for (let k = 0; k < j; k++) s -= l[i][k] * l[j][k];
      if (i === j) {
        if (!(s > 0)) throw new Error('covariance not positive definite');
        l[i][i] = Math.sqrt(s);
      } else l[i][j] = s / l[j][j];
    }
  return l;
}

/** Log density and Mahalanobis distance of the observed sub-vector under one class (model.class_stats). */
function classStats(
  m: M3Model,
  k: number,
  x: number[],
  vLnSStd: number,
  obs: number[],
) {
  const o = obs.length;
  if (o === 0) return { ll: 0, maha: 0 };
  const mu = m.classes.mu[k];
  const sg = m.classes.sigma[k];
  const K = obs.map((i, a) =>
    obs.map((j, b) => {
      let v = sg[i][j];
      if (a === b) {
        v += m.new_device_extra_var[i];
        if (i === m.ln_s_index) v += vLnSStd;
      }
      return v;
    }),
  );
  const r = obs.map((i) => x[i] - mu[i]);
  const L = cholesky(K);
  // forward substitution: L z = r; maha = |z|^2; logdet = 2 sum ln L_ii
  const z: number[] = [];
  for (let i = 0; i < o; i++) {
    let s = r[i];
    for (let j = 0; j < i; j++) s -= L[i][j] * z[j];
    z.push(s / L[i][i]);
  }
  const maha = z.reduce((a, b) => a + b * b, 0);
  let logdet = 0;
  for (let i = 0; i < o; i++) logdet += 2 * Math.log(L[i][i]);
  return { ll: -0.5 * (o * Math.log(2 * Math.PI) + logdet + maha), maha };
}

// ---------- chi-square tail (regularised upper incomplete gamma) ----------
function lgamma(x: number): number {
  const c = [
    76.18009172947146, -86.50532032941677, 24.01409824083091,
    -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5,
  ];
  let y = x;
  let t = x + 5.5;
  t -= (x + 0.5) * Math.log(t);
  let s = 1.000000000190015;
  for (const cj of c) s += cj / ++y;
  return -t + Math.log((2.5066282746310005 * s) / x);
}
function gammaQ(a: number, x: number): number {
  if (x <= 0) return 1;
  const gln = lgamma(a);
  if (x < a + 1) {
    let ap = a;
    let del = 1 / a;
    let sum = del;
    for (let n = 0; n < 1000; n++) {
      ap += 1;
      del *= x / ap;
      sum += del;
      if (Math.abs(del) < Math.abs(sum) * 1e-16) break;
    }
    return 1 - sum * Math.exp(-x + a * Math.log(x) - gln);
  }
  const tiny = 1e-300;
  let b = x + 1 - a;
  let c = 1 / tiny;
  let d = 1 / b;
  let h = d;
  for (let i = 1; i < 1000; i++) {
    const an = -i * (i - a);
    b += 2;
    d = an * d + b;
    if (Math.abs(d) < tiny) d = tiny;
    c = b + an / c;
    if (Math.abs(c) < tiny) c = tiny;
    d = 1 / d;
    const del = d * c;
    h *= del;
    if (Math.abs(del - 1) < 1e-16) break;
  }
  return Math.exp(-x + a * Math.log(x) - gln) * h;
}
export const chi2Sf = (x: number, dof: number) => gammaQ(dof / 2, x / 2);

export interface M3Raw {
  pTrue: number;
  llr: number;
  typF: number;
  typM: number;
  lessCertain: boolean;
  observed: M3Cue[];
}

function logLikelihoods(
  m: M3Model,
  values: Record<M3Cue, number>,
  vLnS: number,
  skip?: M3Cue,
) {
  const cues = m.cues as M3Cue[];
  const { center, scale } = m.standardisation;
  const x = cues.map((c, i) => (values[c] - center[i]) / scale[i]);
  const obs = cues.flatMap((c, i) => (c !== skip && Number.isFinite(x[i]) ? [i] : []));
  const nv = vLnS / scale[m.ln_s_index] ** 2;
  const F = classStats(m, 0, x, nv, obs);
  const M = classStats(m, 1, x, nv, obs);
  return { F, M, obs, cues };
}

/** The model on a cue vector in model units (NaN = missing). The parity test calls this directly. */
export function scoreVector(
  m: M3Model,
  values: Record<M3Cue, number>,
  vLnS: number,
): M3Raw {
  const { F, M, obs, cues } = logLikelihoods(m, values, vLnS);
  const llr = F.ll - M.ll;
  const d = Math.max(obs.length, 1);
  const typF = chi2Sf(F.maha, d);
  const typM = chi2Sf(M.maha, d);
  return {
    pTrue: 1 / (1 + Math.exp(-llr)),
    llr,
    typF,
    typM,
    lessCertain:
      typF < m.typicality.thresholds.F && typM < m.typicality.thresholds.M,
    observed: obs.map((i) => cues[i]),
  };
}

export function bandOf(p: number, cuts: readonly number[]): 0 | 1 | 2 | 3 | 4 {
  let b = 0;
  for (const c of cuts) if (p >= c) b++;
  return b as 0 | 1 | 2 | 3 | 4;
}

/** Score one recording's cues. Missing voice-quality cues are marginalised (the same model on fewer cues). */
export function estimateM3(m: M3Model, input: M3Input): M3Result {
  const { values, vLnS } = cueVector(input, m);
  const all = m.cues as M3Cue[];
  const observed = all.filter((c) => Number.isFinite(values[c]));
  const missingCues = all.filter((c) => !Number.isFinite(values[c]));
  const modelSha = m.provenance.params_vq_sha256;
  const coreSeen = observed.filter((c) => m.core_cues.includes(c)).length;
  if (coreSeen < m.min_core_cues)
    return { status: 'unusable', reason: 'too_few_cues', observed, missingCues, modelSha };
  const r = scoreVector(m, values, vLnS);
  const cueContributions: Partial<Record<M3Cue, number>> = {};
  for (const c of observed) {
    const w = logLikelihoods(m, values, vLnS, c);
    cueContributions[c] = r.llr - (w.F.ll - w.M.ll);
  }
  return {
    status: 'ok',
    band: bandOf(r.pTrue, m.bands.cut_points),
    pTrue: r.pTrue,
    lessCertain: r.lessCertain,
    cueContributions,
    logLikelihoodRatio: r.llr,
    missingCues,
    modelSha,
  };
}

let loaded: Promise<M3Model> | null = null;
/** Fetch the model file shipped in public/data (aggregates only). */
export function loadM3Model(url = 'data/m3_model.json'): Promise<M3Model> {
  loaded ??= fetch(url).then((r) => {
    if (!r.ok) throw new Error(`m3 model: ${r.status}`);
    return r.json() as Promise<M3Model>;
  });
  return loaded;
}
