// What Progress, Home and the Session compare row say about a change between two sessions (design: docs/design/mockups
// progress.html?v=, owner round 2: icon + 2-4 words + the numbers). The verdict is only ever `reliableChange` (change.ts):
// pitch and resonance share the setup rule, so both switch to "not compared" together. Pure.
import {
  direction,
  reliableChange,
  SDC_F0_REL,
  SDC_SCALE_REL,
  setupOf,
  type Change,
  type NotComparable,
} from './change';
import { fmtRes, resPct } from './resonance';
import type { Session } from './storage';

const signed = (v: number, digits = 0) => {
  const r = Number(v.toFixed(digits));
  return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(digits)}`;
};
const semitones = (hz: number, ref: number) => 12 * Math.log2(hz / ref);

export type ClaimKind = 'pitch' | 'scale';
/** up/down: clear; none: no clear change; missing: no pitch in one of the sessions. */
export type Verdict = 'up' | 'down' | 'none' | 'missing';

export interface Claim {
  kind: ClaimKind;
  verdict: Verdict;
  /** "Pitch", "Resonance". */
  name: string;
  /** "clear rise", "clear drop", "no clear change", "not measured". */
  words: string;
  /** "150 → 193 Hz · +4.4 st" */
  nums: string;
}

export interface Claims {
  pitch: Claim;
  scale: Claim;
  /** False when the two sessions used different microphones, setups or texts: no verdict for either measure. */
  comparable: boolean;
  /** Why not: another microphone or setup ('mic'), or another passage ('text'). */
  why: NotComparable | null;
}

const WORDS: Record<Verdict, string> = {
  up: 'clear rise',
  down: 'clear drop',
  none: 'no clear change',
  missing: 'not measured',
};

/// The two verdicts from session `a` (earlier) to `b` (later).
export function claimsFor(a: Session, b: Session): Claims {
  const ca = a.result.cues;
  const cb = b.result.cues;
  const setups = { a: setupOf(a), b: setupOf(b) };
  const sc = reliableChange(
    { value: ca.scale, ci: ca.scaleCi, setup: setups.a },
    { value: cb.scale, ci: cb.scaleCi, setup: setups.b },
    SDC_SCALE_REL,
  );
  const pitchOk =
    Number.isFinite(ca.f0MedianHz) && Number.isFinite(cb.f0MedianHz);
  const pc = pitchOk
    ? reliableChange(
        { value: ca.f0MedianHz, ci: ca.f0MedianCi, setup: setups.a },
        { value: cb.f0MedianHz, ci: cb.f0MedianCi, setup: setups.b },
        SDC_F0_REL,
      )
    : null;
  const v = (c: Change | null): Verdict => (c ? direction(c) : 'none');
  const pv: Verdict = pitchOk ? v(pc) : 'missing';
  return {
    comparable: (sc?.comparable ?? true) && (pc?.comparable ?? true),
    why: sc?.why ?? pc?.why ?? null,
    pitch: {
      kind: 'pitch',
      verdict: pv,
      name: 'Pitch',
      words: WORDS[pv],
      nums: pitchOk
        ? `${ca.f0MedianHz.toFixed(0)} → ${cb.f0MedianHz.toFixed(0)} Hz · ${signed(semitones(cb.f0MedianHz, ca.f0MedianHz), 1)} st`
        : 'Missing in a session',
    },
    scale: {
      kind: 'scale',
      verdict: v(sc),
      name: 'Resonance',
      words: WORDS[v(sc)],
      nums: `${resPct(ca.scale)} → ${fmtRes(cb.scale)}`,
    },
  };
}

const dayOf = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });

/// For a "not compared" card: the day of the earliest earlier session on the latest session's setup (the one that can be
/// compared with it), or null when there is none.
export function comparableDay(oldestFirst: Session[]): string | null {
  if (oldestFirst.length < 2) return null;
  const last = oldestFirst[oldestFirst.length - 1];
  const key = setupOf(last);
  const m = oldestFirst.slice(0, -1).find((s) => setupOf(s) === key);
  return m ? dayOf(m.createdAt) : null;
}

/// Sessions recorded on another setup than the latest one: their chart points are marked (hollow, dashed) because the
/// latest cannot be compared with them.
export function otherSetupIds(oldestFirst: Session[]): Set<string> {
  const out = new Set<string>();
  if (oldestFirst.length < 2) return out;
  const key = setupOf(oldestFirst[oldestFirst.length - 1]);
  for (const s of oldestFirst) if (setupOf(s) !== key) out.add(s.id);
  return out;
}
