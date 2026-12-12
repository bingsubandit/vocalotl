// Pure helpers of the Progress charts: series, shared time axis, y scales, the F0 flag, the trend sentence, the
// user's target bands and the calendar strip. No DOM.
import { scaleLinear, scaleLog, scaleTime } from 'd3-scale';
import {
  reliableChange,
  SDC_F0_REL,
  SDC_SCALE_REL,
  direction,
  type Change,
} from './change';
import { methodOf } from './method';
import type { Session } from './storage';

export type Kind = 'pitch' | 'scale';

/// Resonance estimates drift slightly with pitch (design spec, Progress): flag a session whose median F0 is more than
/// this many semitones above the baseline's.
export const F0_FLAG_ST = 2;

export const semitones = (hz: number, ref: number) => 12 * Math.log2(hz / ref);

/// Baseline pitch: the first session with a measured median F0.
export function baselineF0(oldestFirst: Session[]): number | null {
  for (const s of oldestFirst) {
    const f = s.result.cues.f0MedianHz;
    if (Number.isFinite(f) && f > 0) return f;
  }
  return null;
}

export function f0Flagged(f0: number, base: number | null): boolean {
  return (
    base !== null &&
    Number.isFinite(f0) &&
    f0 > 0 &&
    semitones(f0, base) > F0_FLAG_ST
  );
}

export interface Pt {
  id: string;
  t: number;
  v: number;
  lo: number | null;
  hi: number | null;
  /** Resonance only: F0 rose more than F0_FLAG_ST from the baseline. */
  flag: boolean;
  /** Semitones of F0 above the baseline (resonance tooltips). */
  f0St: number | null;
  method: number;
}

/// Points of one chart, oldest first. Pitch leaves out sessions without a measured pitch.
export function series(oldestFirst: Session[], kind: Kind): Pt[] {
  const base = baselineF0(oldestFirst);
  const out: Pt[] = [];
  for (const s of oldestFirst) {
    const c = s.result.cues;
    const f0St =
      base !== null && Number.isFinite(c.f0MedianHz)
        ? semitones(c.f0MedianHz, base)
        : null;
    const common = {
      id: s.id,
      t: Date.parse(s.createdAt),
      method: methodOf(s),
      f0St,
    };
    if (kind === 'pitch') {
      if (!Number.isFinite(c.f0MedianHz)) continue;
      out.push({
        ...common,
        v: c.f0MedianHz,
        lo: c.f0MedianCi?.[0] ?? null,
        hi: c.f0MedianCi?.[1] ?? null,
        flag: false,
      });
    } else
      out.push({
        ...common,
        v: c.scale,
        lo: c.scaleCi[0],
        hi: c.scaleCi[1],
        flag: f0Flagged(c.f0MedianHz, base),
      });
  }
  return out;
}

/// Times (midpoints) where the method differs between consecutive sessions: the chart draws a break there.
export function methodBreaks(pts: Pt[]): number[] {
  const out: number[] = [];
  for (let i = 1; i < pts.length; i++)
    if (pts[i].method !== pts[i - 1].method)
      out.push((pts[i].t + pts[i - 1].t) / 2);
  return out;
}

const DAY = 86_400_000;
/// The shared date axis: first to last session, padded by 4% of the span (at least 12 h) so the end points are not on
/// the frame.
export function timeDomain(times: number[]): [number, number] {
  const lo = Math.min(...times);
  const hi = Math.max(...times);
  const pad = Math.max(DAY / 2, (hi - lo) * 0.04);
  return [lo - pad, hi + pad];
}

export const xScale = (domain: [number, number], x0: number, x1: number) =>
  scaleTime().domain(domain).range([x0, x1]);

export interface YSpec {
  scale: ((v: number) => number) & { domain(): number[] };
  ticks: number[];
}

/// Pitch ticks from a fixed set of round values on the log axis (log ticks of d3 crowd at 2 to 9).
const HZ_TICKS = [
  60, 70, 80, 90, 100, 120, 140, 160, 180, 200, 220, 250, 300, 350, 400, 500,
];

/// Y scale of one chart. The domain holds every point and band, the baseline and the target, with 8% padding (log
/// padding for pitch). `h` is the plot height in px, top 0.
export function yScale(
  kind: Kind,
  pts: Pt[],
  extra: number[],
  h: number,
): YSpec {
  const vals = [
    ...pts.flatMap((p) => [p.v, p.lo ?? p.v, p.hi ?? p.v]),
    ...extra,
  ].filter((v) => Number.isFinite(v) && v > 0);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  if (kind === 'pitch') {
    const r = Math.max(hi / lo, 1.12);
    const mid = Math.sqrt(lo * hi);
    const d: [number, number] = [
      mid / Math.pow(r, 0.58),
      mid * Math.pow(r, 0.58),
    ];
    const s = scaleLog().domain(d).range([h, 0]);
    let ticks = HZ_TICKS.filter((t) => t >= d[0] && t <= d[1]);
    // Thin to at most 5 ticks, keeping the ends.
    while (ticks.length > 5)
      ticks = ticks.filter((_, i) => i % 2 === 0 || i === ticks.length - 1);
    if (ticks.length < 2) ticks = [Math.round(d[0]), Math.round(d[1])];
    return { scale: s as YSpec['scale'], ticks };
  }
  const pad = Math.max((hi - lo) * 0.08, 0.02);
  const s = scaleLinear()
    .domain([lo - pad, hi + pad])
    .nice(4)
    .range([h, 0]);
  return { scale: s as YSpec['scale'], ticks: s.ticks(4) };
}

export interface Trend {
  kind: Kind;
  change: Change;
  dir: 'up' | 'down';
}

/// The trend sentences: baseline (first session) against the latest, only through `reliableChange` (the one rule,
/// `change.ts`), and only when both sessions come from the same method version (a break is not a trend).
export function trends(
  oldestFirst: Session[],
  sdc: { scale: number | null; f0: number | null } = {
    scale: SDC_SCALE_REL,
    f0: SDC_F0_REL,
  },
): Trend[] {
  if (oldestFirst.length < 2) return [];
  const first = oldestFirst[0];
  const last = oldestFirst[oldestFirst.length - 1];
  if (methodOf(first) !== methodOf(last)) return [];
  const out: Trend[] = [];
  const rd = (s: Session, k: Kind) =>
    k === 'scale'
      ? { value: s.result.cues.scale, ci: s.result.cues.scaleCi }
      : { value: s.result.cues.f0MedianHz, ci: s.result.cues.f0MedianCi };
  for (const k of ['scale', 'pitch'] as const) {
    const c = reliableChange(
      rd(first, k),
      rd(last, k),
      k === 'scale' ? sdc.scale : sdc.f0,
    );
    const d = c ? direction(c) : 'none';
    if (c && d !== 'none') out.push({ kind: k, change: c, dir: d });
  }
  return out;
}

export function trendSentence(t: Trend): string {
  const what = t.kind === 'scale' ? 'resonance' : 'pitch';
  const pct = Math.abs(t.change.rel * 100).toFixed(0);
  return `Your ${what} is trending ${t.dir}: ${pct}% ${t.dir === 'up' ? 'higher' : 'lower'} than your first session.`;
}

// ---- Targets (stored on this device only)

export type Band = [number, number];
export interface Targets {
  pitch: Band | null;
  scale: Band | null;
}
export const TARGETS_KEY = 'vocalotl-targets';
export const NO_TARGETS: Targets = { pitch: null, scale: null };

export function validBand(b: unknown): b is Band {
  return (
    Array.isArray(b) &&
    b.length === 2 &&
    b.every((x) => typeof x === 'number' && Number.isFinite(x) && x > 0) &&
    b[0] < b[1]
  );
}

export function loadTargets(
  store: Pick<Storage, 'getItem'> = localStorage,
): Targets {
  try {
    const o = JSON.parse(
      store.getItem(TARGETS_KEY) ?? 'null',
    ) as Partial<Targets> | null;
    return {
      pitch: validBand(o?.pitch) ? o.pitch : null,
      scale: validBand(o?.scale) ? o.scale : null,
    };
  } catch {
    return { ...NO_TARGETS };
  }
}

export function saveTargets(
  t: Targets,
  store: Pick<Storage, 'setItem'> = localStorage,
) {
  try {
    store.setItem(TARGETS_KEY, JSON.stringify(t));
  } catch {
    /* private mode: the target lasts until the page closes */
  }
}

/// Parse the two text fields of one target; empty both = no target. Returns an error sentence for the user.
export function parseBand(
  lo: string,
  hi: string,
  what: string,
): { band: Band | null; error?: string } {
  const a = lo.trim();
  const b = hi.trim();
  if (!a && !b) return { band: null };
  const x = Number(a.replace(',', '.'));
  const y = Number(b.replace(',', '.'));
  if (
    !a ||
    !b ||
    !Number.isFinite(x) ||
    !Number.isFinite(y) ||
    x <= 0 ||
    y <= 0
  )
    return { band: null, error: `${what}: enter both numbers, above zero.` };
  if (x >= y)
    return {
      band: null,
      error: `${what}: the lower number must be below the upper one.`,
    };
  return { band: [x, y] };
}

// ---- Calendar strip

export interface DayCell {
  date: Date;
  n: number;
  future: boolean;
}

const dayKey = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

/// `weeks` columns of 7 days (Monday first), the last column holding `now`; `n` is the number of sessions that day.
export function calendar(
  sessionTimes: number[],
  now: Date,
  weeks = 12,
): DayCell[][] {
  const counts = new Map<string, number>();
  for (const t of sessionTimes) {
    const k = dayKey(new Date(t));
    counts.set(k, (counts.get(k) ?? 0) + 1);
  }
  const mondayOffset = (now.getDay() + 6) % 7;
  const start = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() - mondayOffset - (weeks - 1) * 7,
  );
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Array.from({ length: weeks }, (_, w) =>
    Array.from({ length: 7 }, (_, d) => {
      const date = new Date(
        start.getFullYear(),
        start.getMonth(),
        start.getDate() + w * 7 + d,
      );
      return { date, n: counts.get(dayKey(date)) ?? 0, future: date > today };
    }),
  );
}
