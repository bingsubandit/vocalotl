// Goals (M4b). A goal is a list of parts (pitch, upper pitch, pitch movement, resonance); each part has one objective:
// ignore, keep, raise, lower or a target range. Raise, Lower and Keep are measured from a start session and have no end
// point (owner, 2026-12-15). New measures (perceived gender after M3, weight) become new parts, not a new layout.
// The goal never uses the perception estimate. Verdicts come from `change.ts`; nothing here sets a threshold.
// Stored on this device, exported with the sessions, and synced through the Drive destination (lib/drive/goalsync.ts).
import {
  reliableChange,
  SDC_F0_REL,
  SDC_SCALE_REL,
  setupOf,
  type Reading,
} from './change';
import type { Cues } from './analysis';
import type { Reference } from './reference';
import type { Range } from './practice';
import { passageOf } from './passages';
import type { Session } from './storage';

export type PartId = 'f0' | 'p90' | 'var' | 'sc';
export const PART_IDS: PartId[] = ['f0', 'p90', 'var', 'sc'];

export interface PartMeta {
  id: PartId;
  name: string;
  /** One short line under the name. */
  help: string;
  unit: 'Hz' | 'st' | '%';
  /** Drawn on a log axis (pitch). */
  log: boolean;
  /** Default axis range; widened to hold the values drawn. */
  dom: [number, number];
  /** Decimals shown. */
  dec: number;
  /** Shown value = stored value x k (resonance is a percentage of the reference voice, lib/resonance.ts). */
  k: number;
  /** Decimals of the stored value (what a slider rounds to). */
  sdec: number;
  /** The icon (lucide name). */
  icon: 'audio-lines' | 'trending-up' | 'activity' | 'waves';
  /** Smallest step of a slider. */
  step: number;
}

export const PARTS: Record<PartId, PartMeta> = {
  f0: { id: 'f0', name: 'Pitch', help: 'Middle of your speaking pitch', unit: 'Hz', log: true, dom: [120, 260], dec: 0, k: 1, sdec: 0, icon: 'audio-lines', step: 1 },
  p90: { id: 'p90', name: 'Upper pitch', help: 'Your highest 10%', unit: 'Hz', log: true, dom: [150, 330], dec: 0, k: 1, sdec: 0, icon: 'trending-up', step: 1 },
  var: { id: 'var', name: 'Pitch movement', help: 'How much it moves', unit: 'st', log: false, dom: [1, 5], dec: 1, k: 1, sdec: 1, icon: 'activity', step: 0.1 },
  sc: { id: 'sc', name: 'Resonance', help: 'Higher is brighter', unit: '%', log: false, dom: [0.82, 1.2], dec: 0, k: 100, sdec: 2, icon: 'waves', step: 0.01 },
};

export const unitOf = (p: PartMeta) => p.unit;
/// A stored value as shown (resonance x 100).
export const fmtPart = (p: PartMeta, v: number) => (v * p.k).toFixed(p.dec);
/// A shown number back to the stored value (what a person typed).
export const fromShown = (p: PartMeta, v: number) => Number((v / p.k).toFixed(p.sdec));

export type AimId = 'ignore' | 'keep' | 'raise' | 'lower' | 'target';
export const AIMS: { id: AimId; label: string }[] = [
  { id: 'ignore', label: 'Ignore' },
  { id: 'keep', label: 'Keep' },
  { id: 'raise', label: 'Raise' },
  { id: 'lower', label: 'Lower' },
  { id: 'target', label: 'Target' },
];

export type Objective =
  | { o: 'ignore' | 'keep' | 'raise' | 'lower' }
  | { o: 'target'; lo: number; hi: number };

export type StartId = 'higher' | 'lower' | 'mix' | 'custom' | 'explore';

export interface StartInfo {
  id: StartId;
  name: string;
  /** One short line. */
  line: string;
  /** Optional hint (owner, 2026-12-15: kept). */
  hint?: string;
}
export const STARTS: StartInfo[] = [
  { id: 'higher', name: 'Higher and brighter', line: 'Raise pitch and resonance.', hint: 'Often chosen for a more feminine voice' },
  { id: 'lower', name: 'Lower and darker', line: 'Lower pitch and resonance.', hint: 'Often chosen for a more masculine voice' },
  { id: 'mix', name: 'A mix of both', line: 'Set each from voices you like.', hint: 'Often chosen for an androgynous voice' },
  { id: 'custom', name: 'Set each part yourself', line: 'Every part starts off.' },
  { id: 'explore', name: 'Just explore', line: 'No target, no score.' },
];

export interface Goal {
  v: 1;
  id: string;
  name: string;
  start: StartId;
  /** The session Keep, Raise and Lower are measured from; null: the first session. */
  baseId: string | null;
  /** One objective per part; null for Explore (no target). */
  obj: Record<PartId, Objective> | null;
  /** Favourite comparison voices (clip names). */
  favs: string[];
  updatedAt: number;
}

export const MAX_FAVS = 10;

const ignoreAll = (): Record<PartId, Objective> => ({
  f0: { o: 'ignore' },
  p90: { o: 'ignore' },
  var: { o: 'ignore' },
  sc: { o: 'ignore' },
});

const round = (v: number, d: number) => Number(v.toFixed(d));

/** A starting band around a centre: pitch one semitone either side, resonance 0.03. */
export function bandAround(part: PartId, centre: number): [number, number] {
  if (part === 'sc') return [round(centre - 0.03, 2), round(centre + 0.03, 2)];
  if (part === 'var') return [round(centre - 0.5, 1), round(centre + 0.5, 1)];
  const k = 2 ** (1 / 12);
  return [Math.round(centre / k), Math.round(centre * k)];
}

/** What a missing start session stands in with when a target band is first drawn. */
export const FALLBACK: Record<PartId, number> = { f0: 170, p90: 220, var: 2.5, sc: 1.0 };

export interface Start {
  f0?: number;
  p90?: number;
  var?: number;
  sc?: number;
}

/// A new goal from a starting point. `from` (the start session's values) only places the first target bands of "A mix of both".
export function newGoal(start: StartId, from: Start = {}): Goal {
  const name = STARTS.find((s) => s.id === start)?.name ?? 'My goal';
  let obj: Goal['obj'] = ignoreAll();
  if (start === 'higher') obj = { ...obj, f0: { o: 'raise' }, p90: { o: 'raise' }, sc: { o: 'raise' } };
  else if (start === 'lower') obj = { ...obj, f0: { o: 'lower' }, p90: { o: 'lower' }, sc: { o: 'lower' } };
  else if (start === 'mix') {
    const [fl, fh] = bandAround('f0', from.f0 ?? FALLBACK.f0);
    const [sl, sh] = bandAround('sc', from.sc ?? FALLBACK.sc);
    obj = { ...obj, f0: { o: 'target', lo: fl, hi: fh }, var: { o: 'keep' }, sc: { o: 'target', lo: sl, hi: sh } };
  } else if (start === 'explore') obj = null;
  return {
    v: 1,
    id: typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : String(Date.now()),
    name: start === 'mix' ? 'My mix' : start === 'custom' ? 'My goal' : start === 'explore' ? 'Exploring' : name,
    start,
    baseId: null,
    obj,
    favs: [],
    updatedAt: Date.now(),
  };
}

/// Switch one part to another objective, giving a target band when it had none.
export function setAim(g: Goal, part: PartId, aim: AimId, centre?: number): Goal {
  const obj = g.obj ?? ignoreAll();
  const old = obj[part];
  let next: Objective;
  if (aim === 'target') {
    if (old.o === 'target') return g;
    const [lo, hi] = bandAround(part, centre ?? FALLBACK[part]);
    next = { o: 'target', lo, hi };
  } else next = { o: aim };
  return { ...g, obj: { ...obj, [part]: next }, updatedAt: Date.now() };
}

export const withBand = (g: Goal, part: PartId, lo: number, hi: number): Goal =>
  g.obj ? { ...g, obj: { ...g.obj, [part]: { o: 'target', lo, hi } }, updatedAt: Date.now() } : g;

export const targetBand = (g: Goal | null, part: PartId): [number, number] | null => {
  const o = g?.obj?.[part];
  return o && o.o === 'target' ? [o.lo, o.hi] : null;
};

/// Any part with an objective other than Ignore.
export const hasAims = (g: Goal | null) => !!g?.obj && PART_IDS.some((p) => g.obj![p].o !== 'ignore');

// ---- Values of a session

export function partValue(c: Cues, p: PartId): number {
  return p === 'f0' ? c.f0MedianHz : p === 'p90' ? c.f0P90Hz : p === 'var' ? c.f0SdSt : c.scale;
}
export function partCi(c: Cues, p: PartId): [number, number] | null {
  if (p === 'f0') return c.f0MedianCi ?? null;
  if (p === 'sc') return c.scaleCi ?? null;
  return null;
}
export const startOf = (s: Session | null): Start =>
  s
    ? {
        f0: ok(s.result.cues.f0MedianHz),
        p90: ok(s.result.cues.f0P90Hz),
        var: ok(s.result.cues.f0SdSt),
        sc: ok(s.result.cues.scale),
      }
    : {};
const ok = (v: number) => (Number.isFinite(v) && v > 0 ? v : undefined);

/// The start session of a goal and the latest one, from sessions newest first. A missing start session falls back to the oldest.
export function startAndLatest(g: Goal | null, newestFirst: Session[]): { base: Session | null; now: Session | null } {
  if (!newestFirst.length) return { base: null, now: null };
  const oldest = newestFirst[newestFirst.length - 1];
  const base = (g?.baseId && newestFirst.find((s) => s.id === g.baseId)) || oldest;
  return { base, now: newestFirst[0] };
}

/// The goal's start for the comparison on Home: `startAndLatest`'s start, unless it was read from another text than the
/// latest session, then the oldest earlier session of the latest one's text (Progress does the same; if there is none, the
/// start stays and the row says "Different text").
export function comparableStart(g: Goal | null, newestFirst: Session[]): { base: Session | null; now: Session | null } {
  const r = startAndLatest(g, newestFirst);
  if (!r.base || !r.now || passageOf(r.base) === passageOf(r.now)) return r;
  const same = [...newestFirst].reverse().find((s) => s.id !== r.now!.id && passageOf(s) === passageOf(r.now!));
  return same ? { base: same, now: r.now } : r;
}

// ---- What a goal says about two sessions

export type Tone = 'ok' | 'n';
export type StateIcon = 'circle-check' | 'arrow-up' | 'arrow-down' | 'equal' | 'move-up-right' | 'mic' | 'equal-not' | 'none';
export interface GoalRow {
  part: PartId;
  obj: Objective | 'explore';
  base: number | null;
  now: number | null;
  ci: [number, number] | null;
  /** The state chip. */
  label: string;
  tone: Tone;
  icon: StateIcon;
  /** The distance or difference, small. */
  detail: string;
}

const stDiff = (a: number, b: number) => 12 * Math.log2(b / a);
export const signed = (v: number, d: number) => {
  const r = Number(v.toFixed(d));
  return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(d)}`;
};

/// The difference of a part between two sessions as text: semitones for pitch, the difference for movement, from → to for resonance (a difference of two percentages reads as relative, so it is not shown).
export function diffText(part: PartId, base: number, now: number): string {
  if (part === 'sc') return `${Math.round(base * 100)} → ${Math.round(now * 100)} %`;
  if (part === 'var') return `${signed(now - base, 1)} st`;
  return `${signed(stDiff(base, now), 1)} st`;
}

const SDC: Partial<Record<PartId, number>> = { f0: SDC_F0_REL, sc: SDC_SCALE_REL };

/// One row per part that is not ignored (every part in Explore), comparing the start session with the latest. Resonance and pitch
/// verdicts go through `reliableChange` (change.ts); upper pitch and pitch movement have no registered rule, so they show the
/// difference only. A target is compared by the estimate; its 95% range is shown next to it.
export function goalRows(g: Goal | null, base: Session | null, now: Session | null): GoalRow[] {
  if (!g || !base || !now) return [];
  const first = base.id === now.id;
  const out: GoalRow[] = [];
  for (const part of PART_IDS) {
    const obj: Objective | 'explore' = g.obj ? g.obj[part] : 'explore';
    if (obj !== 'explore' && obj.o === 'ignore') continue;
    const meta = PARTS[part];
    const b = partValue(base.result.cues, part);
    const n = partValue(now.result.cues, part);
    const row: GoalRow = {
      part,
      obj,
      base: Number.isFinite(b) ? b : null,
      now: Number.isFinite(n) ? n : null,
      ci: partCi(now.result.cues, part),
      label: '',
      tone: 'n',
      icon: 'none',
      detail: '',
    };
    out.push(row);
    if (row.now === null) {
      row.label = 'Not measured';
      continue;
    }
    const unit = unitOf(meta);
    const dist = (v: number) => `${(v * meta.k).toFixed(meta.dec)}${unit ? ' ' + unit : ''}`;
    if (obj !== 'explore' && obj.o === 'target') {
      if (row.now > obj.hi) {
        Object.assign(row, { label: 'Above target', icon: 'arrow-up', detail: `${dist(row.now - obj.hi)} above` });
      } else if (row.now < obj.lo) {
        Object.assign(row, { label: 'Below target', icon: 'arrow-down', detail: `${dist(obj.lo - row.now)} below` });
      } else Object.assign(row, { label: 'In target', icon: 'circle-check', tone: 'ok' });
      continue;
    }
    if (first || row.base === null) {
      row.label = first ? 'Start' : 'No start value';
      continue;
    }
    const diff = diffText(part, row.base, row.now);
    if (obj === 'explore') {
      row.label = diff;
      continue;
    }
    const sdc = SDC[part];
    if (sdc === undefined) {
      Object.assign(row, { label: diff, icon: 'move-up-right' });
      continue;
    }
    const rd = (s: Session): Reading => ({
      value: partValue(s.result.cues, part),
      ci: partCi(s.result.cues, part),
      setup: setupOf(s),
    });
    const ch = reliableChange(rd(base), rd(now), sdc);
    row.detail = diff;
    if (!ch) {
      row.label = 'Not measured';
    } else if (!ch.comparable) {
      Object.assign(row, ch.why === 'text' ? { label: 'Different text', icon: 'equal-not' } : { label: 'Different mic', icon: 'mic' });
    } else if (!ch.reliable) {
      if (obj.o === 'keep') Object.assign(row, { label: 'Kept', icon: 'circle-check', tone: 'ok' });
      else Object.assign(row, { label: 'No clear change yet', icon: 'equal' });
    } else {
      const up = ch.logRatio > 0;
      const good = obj.o === 'raise' ? up : obj.o === 'lower' ? !up : false;
      Object.assign(row, {
        label: obj.o === 'keep' ? (up ? 'Moved up' : 'Moved down') : up ? 'Higher' : 'Lower',
        icon: up ? 'arrow-up' : 'arrow-down',
        tone: good ? 'ok' : 'n',
      });
    }
  }
  return out;
}

// ---- Favourites -> target

/// The band of one part around the favourite voices: their lowest to highest value; one voice gives a narrow band around it.
export function bandFromFavs(ref: Reference | null, favs: string[], part: 'f0' | 'sc'): [number, number] | null {
  if (!ref?.clip) return null;
  const vals: number[] = [];
  for (const c of favs) {
    const i = ref.clip.indexOf(c);
    if (i >= 0) vals.push(part === 'f0' ? ref.f0[i] : ref.scale[i]);
  }
  if (!vals.length) return null;
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  const [a, b] = lo === hi || (part === 'f0' ? hi / lo < 1.02 : hi - lo < 0.02) ? bandAround(part, lo) : part === 'f0' ? [Math.round(lo), Math.round(hi)] : [round(lo, 2), round(hi, 2)];
  return [a, b];
}

export function toggleFav(g: Goal, clip: string): Goal {
  const has = g.favs.includes(clip);
  if (!has && g.favs.length >= MAX_FAVS) return g;
  return { ...g, favs: has ? g.favs.filter((c) => c !== clip) : [...g.favs, clip], updatedAt: Date.now() };
}

// ---- Live practice

const PITCH_KEEP_ST = 1;
/// The pitch range live practice starts from: a target band on pitch, else Raise (stay above the start), Lower (below it) or
/// Keep (one semitone either side of it). Null: Explore, an ignored pitch, or no start pitch yet.
export function liveRange(g: Goal | null, base: Session | null): Range | null {
  const o = g?.obj?.f0;
  if (!o || o.o === 'ignore') return null;
  if (o.o === 'target') return { aim: 'keep', lo: o.lo, hi: o.hi };
  const b = base?.result.cues.f0MedianHz;
  if (!b || !Number.isFinite(b)) return null;
  if (o.o === 'raise') return { aim: 'raise', lo: Math.round(b), hi: null };
  if (o.o === 'lower') return { aim: 'lower', lo: null, hi: Math.round(b) };
  const k = 2 ** (PITCH_KEEP_ST / 12);
  return { aim: 'keep', lo: Math.round(b / k), hi: Math.round(b * k) };
}

// ---- Validation, storage

const num = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x);
const START_IDS = STARTS.map((s) => s.id) as string[];

function parseObjective(x: unknown): Objective | null {
  const o = x as { o?: unknown; lo?: unknown; hi?: unknown } | null;
  if (!o || typeof o !== 'object') return null;
  if (o.o === 'ignore' || o.o === 'keep' || o.o === 'raise' || o.o === 'lower') return { o: o.o };
  if (o.o === 'target' && num(o.lo) && num(o.hi) && o.lo > 0 && o.lo < o.hi) return { o: 'target', lo: o.lo, hi: o.hi };
  return null;
}

/// A goal from untrusted JSON (storage, an import file, Drive): every field checked, unknown fields dropped; null when it is not a goal.
export function parseGoal(x: unknown): Goal | null {
  const g = x as Record<string, unknown> | null;
  if (!g || typeof g !== 'object' || g.v !== 1) return null;
  if (typeof g.id !== 'string' || !g.id || g.id.length > 80) return null;
  if (typeof g.name !== 'string' || g.name.length > 80) return null;
  if (typeof g.start !== 'string' || !START_IDS.includes(g.start)) return null;
  if (g.baseId !== null && (typeof g.baseId !== 'string' || g.baseId.length > 80)) return null;
  let obj: Goal['obj'] = null;
  if (g.obj !== null) {
    const o = g.obj as Record<string, unknown> | undefined;
    if (!o || typeof o !== 'object') return null;
    const parts = {} as Record<PartId, Objective>;
    for (const p of PART_IDS) {
      const v = parseObjective(o[p]);
      if (!v) return null;
      parts[p] = v;
    }
    obj = parts;
  }
  const favs = Array.isArray(g.favs) ? g.favs.filter((c): c is string => typeof c === 'string' && c.length < 80).slice(0, MAX_FAVS) : [];
  return { v: 1, id: g.id, name: g.name, start: g.start as StartId, baseId: g.baseId as string | null, obj, favs, updatedAt: num(g.updatedAt) ? g.updatedAt : 0 };
}

export const GOAL_KEY = 'vocalotl-goal';

export function loadGoal(store: Pick<Storage, 'getItem'> = localStorage): Goal | null {
  try {
    return parseGoal(JSON.parse(store.getItem(GOAL_KEY) ?? 'null'));
  } catch {
    return null;
  }
}

/// Save (or clear with null). Returns false when the browser refused to keep it (a private window): it then lasts until the page closes.
export function saveGoal(g: Goal | null, store: Pick<Storage, 'setItem' | 'removeItem'> = localStorage): boolean {
  try {
    if (g) store.setItem(GOAL_KEY, JSON.stringify(g));
    else store.removeItem(GOAL_KEY);
    return true;
  } catch {
    return false;
  }
}
