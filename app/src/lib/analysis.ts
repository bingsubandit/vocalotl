// The measurement pipeline of the app: recording -> checks -> 16 kHz -> alignment -> vowel intervals -> cues.
// The same steps as crates/pipeline/src/process.rs (the code that produced the reference tables), with the aligner's
// robust graph because a person reading aloud skips, repeats and stumbles.
import { DEFAULTS, loadAligner, type Aligner } from '@align/align.js';
import { loadDsp, type CheckReport, type Dsp, type Interval } from './dsp';
import { medianF0Ci } from './bootstrap';
import { assessPassage, MIN_F0_VOICED_S, passesGate, type Flag } from './quality';
import { voiceMeasures, type VoiceMeasures } from './voice';
import { DEFAULT_PASSAGE, type PassageId } from './passages';

export const RATE = 16000;
/// Phone classes of the aligner (crates/align/train/classes.json), as crates/pipeline/src/text.rs.
export const CLASSES = [
  'sil',
  'aa',
  'ae',
  'ah',
  'ao',
  'aw',
  'ay',
  'b',
  'ch',
  'd',
  'dh',
  'eh',
  'er',
  'ey',
  'f',
  'g',
  'hh',
  'ih',
  'iy',
  'jh',
  'k',
  'l',
  'm',
  'n',
  'ng',
  'ow',
  'oy',
  'p',
  'r',
  's',
  'sh',
  't',
  'th',
  'uh',
  'uw',
  'v',
  'w',
  'y',
  'z',
  'zh',
];
/// Vowels the scale estimate uses (crates/pipeline/src/process.rs VOWELS).
export const VOWELS = [
  'aa',
  'ae',
  'ah',
  'ao',
  'eh',
  'er',
  'ih',
  'iy',
  'uh',
  'uw',
];
export const MIN_DUR_FRAMES = 4;

export interface Engines {
  dsp: Dsp;
  aligner: Aligner;
  /** The word graph of every passage, by passage id. */
  graphs: Record<string, number[][][]>;
}

export interface Cues {
  f0MedianHz: number;
  /** 95% interval of the median (moving-block bootstrap, 0.5 s blocks); null when the track is too short. */
  f0MedianCi: [number, number] | null;
  f0P90Hz: number;
  f0SdSt: number;
  f0VoicedSeconds: number;
  scale: number;
  scaleCi: [number, number];
  ceilingHz: number;
  vowelTokens: number;
  /** The other model cues (bench/m3/features.py names in brackets); null: not computable. The dsp computes them with the code the batch
   *  pipeline uses (crates/dsp cues::model_cues). `undefined` only in results saved before they existed. */
  /** [f2n] Median over vowel tokens of ln F2 - ln mu_2(vowel). */
  f2NormMedian?: number | null;
  /** [ln_speak, as its exp] Median /s/ spectral peak, Hz. */
  sPeakHzMedian?: number | null;
  /** [vdisp] RMS distance of the vowel category medians from their centroid in (ln F1, ln F2). */
  vowelDispersion?: number | null;
  /** [h1h2] Corrected H1*-H2*, dB. */
  h1h2StarDb?: number | null;
  /** [cpps] Praat-compatible CPPS over the vowel frames, dB. */
  cppsDb?: number | null;
}
export interface PassageStats {
  durationS: number;
  wordsInScript: number;
  wordsFound: number;
  garbageFrac: number;
  /** Share of voiced frames that were creaky (at the tracker floor) and left out of the pitch. */
  creakFrac: number;
  vowelConfMean: number;
  vowelIntervals: number;
  vowelTokens: number;
  snrDb: number | null;
  clipFrac: number;
}
export interface AnalysisResult {
  cues: Cues;
  passage: PassageStats;
  checks: CheckReport;
  flags: Flag[];
  /** Weight and CPPS, stored with units, usable counts and method names; suppressed when unusable. Not shown anywhere yet. */
  voice: VoiceMeasures;
}

export function parseGraph(text: string): number[][][] {
  return text
    .split(';')
    .map((w) => w.trim())
    .filter(Boolean)
    .map((w) =>
      w.split('|').map((v) => v.split(',').map((x) => Number(x.trim()))),
    );
}

export async function createEngines(urls: {
  dsp: string;
  alignWasm: string;
  alignModel: string;
  /** Word graph file of each passage, by passage id. */
  graphs: Record<string, string>;
}): Promise<Engines> {
  const ids = Object.keys(urls.graphs);
  const [dspBytes, graphTexts, aligner] = await Promise.all([
    fetch(urls.dsp).then((r) => r.arrayBuffer()),
    Promise.all(ids.map((id) => fetch(urls.graphs[id]).then((r) => r.text()))),
    loadAligner(urls.alignWasm, urls.alignModel),
  ]);
  return {
    dsp: await loadDsp(dspBytes),
    aligner,
    graphs: Object.fromEntries(ids.map((id, i) => [id, parseGraph(graphTexts[i])])),
  };
}

export const stToHz = (st: number) => 100 * 2 ** (st / 12);

/// Vowel intervals, /s/-free: the vowels of the alignment with their ARPAbet label (upper case, as the dsp norms).
export function extractIntervals(
  segs: {
    kind: string;
    word: number;
    variant: number;
    phone: number;
    start: number;
    end: number;
    conf: number;
  }[],
  graph: number[][][],
): {
  vowels: Interval[];
  speech: [number, number][];
  noise: [number, number][];
  /** The aligned /s/ intervals (also in `speech`). */
  s: [number, number][];
  garbage: number;
  vowelConf: number[];
} {
  const vowels: Interval[] = [];
  const s_: [number, number][] = [];
  const speech: [number, number][] = [];
  const noise: [number, number][] = [];
  const vowelConf: number[] = [];
  let garbage = 0;
  for (const s of segs) {
    if (s.kind === 'sil') noise.push([s.start, s.end]);
    else if (s.kind === 'garbage') garbage += s.end - s.start;
    else {
      speech.push([s.start, s.end]);
      const name = CLASSES[graph[s.word][s.variant][s.phone]];
      if (name === 's') s_.push([s.start, s.end]);
      if (VOWELS.includes(name)) {
        vowels.push({ label: name.toUpperCase(), start: s.start, end: s.end });
        vowelConf.push(s.conf);
      }
    }
  }
  return { vowels, speech, noise, s: s_, garbage, vowelConf };
}

/// Align the chosen passage in a 16 kHz recording and cut it into the intervals the dsp needs. Throws the plain errors of the pipeline.
export function alignPassage(
  eng: Engines,
  pcm: Float32Array,
  passageId: PassageId = DEFAULT_PASSAGE,
  post?: ReturnType<Aligner['posteriors']>,
) {
  const graph = eng.graphs[passageId];
  if (!graph) throw new Error('no-alignment');
  const { T, lp } = post ?? eng.aligner.posteriors(pcm);
  const minFrames =
    graph.reduce((a, w) => a + Math.min(...w.map((v) => v.length)), 0) *
    MIN_DUR_FRAMES;
  if (T < minFrames) throw new Error('too-short');
  eng.aligner.setGraph(graph, DEFAULTS.d);
  const al = eng.aligner.align(lp, T, DEFAULTS);
  if (al.visits.length === 0) throw new Error('no-alignment');
  const iv = extractIntervals(al.segs, graph);
  if (iv.vowels.length === 0) throw new Error('no-vowels');
  return { al, iv, graph };
}

/// Which text a recording is of: the passages are tried in the order given (the last one used first) and the first whose
/// alignment passes the gate (`passesGate`) wins; null when none does. The posteriors are computed once; only the alignment
/// is repeated, so a file of another text costs one alignment per text tried, not a second analysis.
export function detectPassage(
  eng: Engines,
  audio: Float32Array,
  rate: number,
  order: PassageId[],
): PassageId | null {
  const pcm = rate === RATE ? audio : eng.dsp.resample(audio, rate, RATE);
  const post = eng.aligner.posteriors(pcm);
  const dur = pcm.length / RATE;
  for (const id of order) {
    try {
      const { al, iv, graph } = alignPassage(eng, pcm, id, post);
      if (
        passesGate({
          wordsFound: new Set(al.visits.map((v) => v.word)).size,
          wordsInScript: graph.length,
          garbageFrac: iv.garbage / dur,
        })
      )
        return id;
    } catch {
      // the pipeline's plain errors also rule a text out
    }
  }
  return null;
}

/// The request of `Dsp.analyze` for an aligned passage (the same one the parity test sends natively and in the browser).
export function analysisRequest(iv: ReturnType<typeof extractIntervals>) {
  return {
    intervals: iv.vowels,
    speech: iv.speech,
    pauses: iv.noise,
    s_intervals: iv.s,
    f0_track: true,
    bootstrap: 100,
    seed: 1,
    // Praat-compatible CPPS, "Robust" fit (the fast one; `cpps_praat_fit` says which), and the weight measures, which the dsp
    // always computes with the formant tracker.
    cpps: true,
    cpps_fit: 'robust',
    scale_method: 2,
  };
}

export function analyzeRecording(
  eng: Engines,
  audio: Float32Array,
  rate: number,
  passageId: PassageId = DEFAULT_PASSAGE,
): AnalysisResult {
  const checks = eng.dsp.check(audio, rate);
  const pcm = rate === RATE ? audio : eng.dsp.resample(audio, rate, RATE);
  const { al, iv, graph } = alignPassage(eng, pcm, passageId);
  // The pitch statistics use the frames inside the aligned speech only; the mains line found in the aligner's silences is taken
  // out of the audio before the pitch is tracked (crates/dsp/src/hum.rs, analysis.rs).
  const an = eng.dsp.analyze(pcm, RATE, analysisRequest(iv));
  if (an.error) throw new Error(an.error);
  // Method 2 (fuse). When the dsp could not compute fuse (too few usable vowels) it returns the m0avg reading, which is
  // not this method's number: resonance is not measured, the same outcome as too few vowels.
  if (an.formants.tokens_used === 0 || an.formants.criterion !== 'fuse')
    throw new Error('no-vowels');
  const q = eng.dsp.quality(pcm, RATE, { speech: iv.speech, noise: iv.noise });
  const dur = pcm.length / RATE;
  const mean = (a: number[]) =>
    a.length ? a.reduce((s, x) => s + x, 0) / a.length : NaN;
  const passage: PassageStats = {
    durationS: dur,
    wordsInScript: graph.length,
    wordsFound: new Set(al.visits.map((v) => v.word)).size, // a repeated word has two visits, counted once
    garbageFrac: iv.garbage / dur,
    creakFrac: an.f0.creak_frac,
    vowelConfMean: mean(iv.vowelConf),
    vowelIntervals: iv.vowels.length,
    vowelTokens: an.formants.tokens_used,
    snrDb: q.snr_db,
    clipFrac: checks.clip_frac,
  };
  // Too little steady (uncensored) voice: no pitch numbers, the same rule as the corpus tables.
  const f0Seconds = an.f0.n_uncensored * 0.01;
  const f0Ok = f0Seconds >= MIN_F0_VOICED_S;
  const cues: Cues = {
    f0MedianHz: f0Ok ? an.f0.median_hz : NaN,
    f0MedianCi: f0Ok ? medianF0Ci(an.f0.track ?? []) : null,
    f0P90Hz: f0Ok ? stToHz(an.f0.p90_st_re100) : NaN,
    f0SdSt: f0Ok ? an.f0.sd_st : NaN,
    f0VoicedSeconds: f0Seconds,
    scale: an.formants.scale,
    scaleCi: an.formants.scale_ci95,
    ceilingHz: an.formants.ceiling,
    vowelTokens: an.formants.tokens_used,
    f2NormMedian: an.cues.f2_norm_median,
    sPeakHzMedian: an.cues.s_peak_hz_median,
    vowelDispersion: an.cues.vowel_dispersion,
    h1h2StarDb: an.weight.h1h2_star_db,
    cppsDb: an.weight.cpps_praat_vowels_db,
  };
  const flags = assessPassage(passage, checks);
  return { cues, passage, checks, flags, voice: voiceMeasures(an, flags) };
}

export { loadDsp };
