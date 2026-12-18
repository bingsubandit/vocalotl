// Weight (H1*-H2*) and breathiness (CPPS, vowels) as change from the person's own earlier recordings on the same setup.
// Owner-approved 2026-12-17 (docs/design/progress-drive-vq-review-1.md section 3). Display only: nothing here enters a
// progress verdict, Home, the change rule (change.ts) or the gender estimate, and nothing compares a voice with other voices
// (the registered comparison failed for all four measures: docs/research/voice-quality-comparison-results.md).
//
// Baseline: the mean of the first 3 recordings with a usable reading on one setup (`setupOf`). The baseline setup is the first
// setup to collect 3. A later recording is compared only on that setup and only at a pitch close to the baseline's.
import { SDC_F0_REL, setupOf } from './change';
import type { Session } from './storage';
import { trackerWorstErrorDb } from './voice';

export type VqKind = 'weight' | 'breath';

/** Recordings that make the baseline. */
export const BASELINE_N = 3;

/// Noise band (dB): how far two readings of one voice on one setup can differ by chance. Rule and results:
/// docs/research/prereg-vq-sameday.md, docs/research/vq-sameday-results.md (same-day repeats, LibriSpeech and VCTK dev speakers).
/// Weight: the same-day SDC, largest upper 95% end over the scorable cells (LibriSpeech F 3.19 dB), rounded up: 3.2 dB. Still
/// provisional: most VCTK takes had too few weight frames (not scorable), so studio and home microphone could not be compared.
/// Breathiness: the same-day upper end (2.71 dB, rounded 2.8) is not below the cross-session SDC of Common Voice (M 2.74 dB,
/// docs/research/voice-quality-comparison-results.md), so the band stays 2.74 dB; both corpora agree within 1.5x, so it is
/// no longer provisional. The app does not know sex, so the larger value of the two sexes is used.
export const VQ_BAND_DB: Record<VqKind, number> = {
  weight: 3.2,
  breath: 2.74,
};
export const VQ_BAND_PROVISIONAL: Record<VqKind, boolean> = {
  weight: true,
  breath: false,
};

/// The "provisional" sentence of the "How this is measured" text (with a trailing space), empty when no band is provisional.
export function provisionalNote(p: Record<VqKind, boolean> = VQ_BAND_PROVISIONAL): string {
  if (p.weight && p.breath) return 'The sizes are provisional. ';
  if (p.weight) return 'The weight size is provisional. ';
  if (p.breath) return 'The breathiness size is provisional. ';
  return '';
}

/// A recording is compared only when its pitch is within the registered pitch SDC (3.8 st) of the baseline's median pitch:
/// the weight measure moves with pitch, and a clear pitch change is exactly what the pitch rule calls clear.
export const VQ_F0_RANGE_ST = 12 * Math.log2(1 + SDC_F0_REL);

export type VqState =
  /** Not enough recordings for a baseline yet: only the plain value is shown. `n` of 3 on this setup. */
  | 'nobase'
  /** Compared with the baseline. */
  | 'compared'
  /** The reading is not available (too little steady speech, not computed). */
  | 'quiet'
  /** Recorded on another microphone or setup than the baseline. */
  | 'device'
  /** Pitch is outside the baseline's range. */
  | 'f0';

export interface VqPoint {
  id: string;
  t: number;
  state: VqState;
  /** The plain reading (dB), null when not measured. */
  value: number | null;
  /** Value minus baseline (dB); only in state `compared`, and for the baseline recordings themselves. */
  change: number | null;
  /** The change is outside the noise band. */
  out: boolean;
  /** One of the recordings that make the baseline. */
  inBaseline: boolean;
  /** Recordings with a usable reading on this recording's setup, in all (for the "you have n" text). */
  nOnSetup: number;
  /** Median pitch (Hz) the reading was made at. */
  f0Hz: number | null;
}

export interface VqMeasure {
  kind: VqKind;
  bandDb: number;
  /** The baseline; null until 3 recordings share a setup. */
  baseline: { mean: number; f0Hz: number | null; setup: string } | null;
  /** One per session, oldest first. */
  points: VqPoint[];
}

const fin = (x: unknown): x is number =>
  typeof x === 'number' && Number.isFinite(x);

type Vq = Pick<Session, 'id' | 'createdAt' | 'source' | 'device'> & {
  result: { voice?: Session['result']['voice'] };
};

/// The reading of one session: value and pitch. A session stored without voice measures counts as not measured.
export function readingOf(s: Vq, kind: VqKind) {
  const v = s.result.voice;
  const r = kind === 'weight' ? v?.weight.h1h2Star : v?.cpps.vowels;
  const value = r && r.suppressed === null && fin(r.value) ? r.value : null;
  const f = v?.conditions.f0MedianHz;
  return { value, f0Hz: fin(f) && f > 0 ? f : null };
}

const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;

/// One measure over the sessions, oldest first.
export function voiceQualityMeasure(
  oldestFirst: Vq[],
  kind: VqKind,
): VqMeasure {
  const bandDb = VQ_BAND_DB[kind];
  const rows = oldestFirst.map((s) => ({
    s,
    t: Date.parse(s.createdAt),
    setup: setupOf(s),
    ...readingOf(s, kind),
  }));
  // Usable recordings per setup, in order; the first setup to reach BASELINE_N owns the baseline.
  const bySetup = new Map<string, typeof rows>();
  let owner: string | null = null;
  for (const r of rows) {
    if (r.value === null) continue;
    const l = bySetup.get(r.setup) ?? [];
    l.push(r);
    bySetup.set(r.setup, l);
    if (owner === null && l.length === BASELINE_N) owner = r.setup;
  }
  const base = owner ? bySetup.get(owner)!.slice(0, BASELINE_N) : null;
  const baseIds = new Set(base?.map((r) => r.s.id));
  const f0s = base?.map((r) => r.f0Hz).filter(fin) ?? [];
  const baseline =
    base && owner
      ? {
          mean: mean(base.map((r) => r.value as number)),
          f0Hz: f0s.length
            ? 2 ** mean(f0s.map((f) => Math.log2(f)))
            : null,
          setup: owner,
        }
      : null;
  const total = (setup: string) => bySetup.get(setup)?.length ?? 0;
  const points = rows.map((r): VqPoint => {
    const p = {
      id: r.s.id,
      t: r.t,
      value: r.value,
      f0Hz: r.f0Hz,
      change: null as number | null,
      out: false,
      inBaseline: baseIds.has(r.s.id),
    };
    const n = total(r.setup);
    if (r.value === null) return { ...p, state: 'quiet', nOnSetup: n };
    if (!baseline || p.inBaseline) {
      // The baseline recordings are the baseline: no comparison with themselves. After the baseline exists they show their spread around it.
      const change = baseline ? r.value - baseline.mean : null;
      return {
        ...p,
        state: baseline ? 'compared' : 'nobase',
        change,
        out: false,
        nOnSetup: n,
      };
    }
    if (r.setup !== baseline.setup) return { ...p, state: 'device', nOnSetup: n };
    if (
      baseline.f0Hz !== null &&
      r.f0Hz !== null &&
      Math.abs(12 * Math.log2(r.f0Hz / baseline.f0Hz)) > VQ_F0_RANGE_ST
    )
      return { ...p, state: 'f0', nOnSetup: n };
    const change = r.value - baseline.mean;
    return {
      ...p,
      state: 'compared',
      change,
      out: Math.abs(change) > bandDb,
      nOnSetup: n,
    };
  });
  return { kind, bandDb, baseline, points };
}

export function voiceQuality(oldestFirst: Vq[]) {
  return {
    weight: voiceQualityMeasure(oldestFirst, 'weight'),
    breath: voiceQualityMeasure(oldestFirst, 'breath'),
  };
}

/** Headline word: only higher, lower or within noise (direction wording lives in the "How this is measured" text). */
export function verdictOf(p: VqPoint): 'higher' | 'lower' | 'within' | null {
  if (p.state !== 'compared' || p.change === null || p.inBaseline) return null;
  return !p.out ? 'within' : p.change > 0 ? 'higher' : 'lower';
}

/// "Higher" or "lower" for the last 2 recordings that are both outside the band on the same side; null otherwise.
export function lastTwoOut(points: VqPoint[]): 'higher' | 'lower' | null {
  const c = points.filter((p) => p.state === 'compared' && !p.inBaseline);
  if (c.length < 2) return null;
  const [a, b] = c.slice(-2);
  if (!a.out || !b.out) return null;
  return (a.change as number) > 0 === (b.change as number) > 0
    ? (b.change as number) > 0
      ? 'higher'
      : 'lower'
    : null;
}

/// A 2-4 word caption under a Progress chart, descriptive only (no rule).
export function chartCaption(m: VqMeasure): string {
  const c = m.points.filter((p) => p.state === 'compared' && !p.inBaseline);
  if (!m.baseline) return '';
  if (!c.length) return 'Baseline only';
  const two = lastTwoOut(m.points);
  if (two) return `Last 2 ${two === 'higher' ? 'above' : 'below'} the band`;
  const out = c.filter((p) => p.out).length;
  return out === 0 ? 'All within noise' : `${out} of ${c.length} outside`;
}

/// The vertical half-range (dB) of a chart or track: the smallest round value that holds the band twice over and every change.
const SPANS = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60, 80, 100];
export function spanFor(bandDb: number, changes: number[]): number {
  const need = Math.max(bandDb * 2, ...changes.map((c) => Math.abs(c) * 1.1));
  return SPANS.find((s) => s >= need) ?? Math.ceil(need / 10) * 10;
}

/// The stated limit of a plain reading (before a baseline exists), as a short line: chance spread, and tracker error for weight.
export function limitText(kind: VqKind, f0Hz: number | null): string {
  const chance = `\u00b1${VQ_BAND_DB[kind].toFixed(1)} dB by chance`;
  const e = kind === 'weight' ? trackerWorstErrorDb(f0Hz) : null;
  return e === null ? chance : `${chance} \u00b7 \u00b1${e.toFixed(1)} dB error`;
}

export const signedDb = (x: number) =>
  `${x < 0 ? '\u2212' : '+'}${Math.abs(x).toFixed(1)}`;
