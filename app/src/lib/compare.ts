// Voices for the Compare page (goal-mix mockup): one set with about the same pitch and different resonance, one with about
// the same resonance and different pitch. There is no universal midpoint between two kinds of voice, so the sets are centred
// on the goal (or on you) and only one thing changes at a time. Pure; ties go to the lower table index.
import type { Reference } from './reference';

export interface Voice {
  /** Clip name (also the voice's id). */
  clip: string;
  i: number;
  f0: number;
  sc: number;
  corpus: string;
  dur: number;
}

const voiceAt = (ref: Reference, i: number): Voice => ({
  clip: ref.clip![i],
  i,
  f0: ref.f0[i],
  sc: ref.scale[i],
  corpus: ref.corpus?.[i] ?? '',
  dur: ref.dur?.[i] ?? 0,
});

/// The unused voice with a clip that is nearest each wanted value of `key`, among those passing `ok`.
function pick(ref: Reference, ok: (i: number) => boolean, key: 'f0' | 'scale', wanted: number[], used: Set<number>): Voice[] {
  const pool: number[] = [];
  for (let i = 0; i < ref.n; i++) if (ref.clip?.[i] && ok(i)) pool.push(i);
  const out: Voice[] = [];
  for (const w of wanted) {
    let best = -1;
    let bd = Infinity;
    for (const i of pool) {
      if (used.has(i)) continue;
      const d = key === 'f0' ? Math.abs(Math.log(ref.f0[i] / w)) : Math.abs(ref.scale[i] - w);
      if (d < bd) {
        bd = d;
        best = i;
      }
    }
    if (best >= 0) {
      used.add(best);
      out.push(voiceAt(ref, best));
    }
  }
  return out.sort((a, b) => (key === 'f0' ? a.f0 - b.f0 : a.sc - b.sc));
}

/// Four voices near `f0` (within 3%) with resonance from darker to brighter around `sc`.
export function samePitch(ref: Reference, f0: number, sc: number, used = new Set<number>()): Voice[] {
  return pick(ref, (i) => Math.abs(Math.log(ref.f0[i] / f0)) < 0.03, 'scale', [sc - 0.11, sc - 0.04, sc + 0.02, sc + 0.09], used);
}
/// Four voices near `sc` (within 0.015) with pitch from lower to higher around `f0`.
export function sameResonance(ref: Reference, f0: number, sc: number, used = new Set<number>()): Voice[] {
  return pick(ref, (i) => Math.abs(ref.scale[i] - sc) < 0.015, 'f0', [f0 * 0.74, f0 * 0.89, f0 * 1.03, f0 * 1.2], used);
}
