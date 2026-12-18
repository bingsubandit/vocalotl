// Practice (M4c): the range a person aims for, what an attempt adds up to, the resonance drill's words, and which
// comparison voices to offer. Pure functions; nothing here reads or writes storage.
import { HOP_S, st, type Frame } from './livepitch';
import type { Reference } from './reference';

export type Aim = 'raise' | 'lower' | 'keep' | 'explore';
/** The range of this practice only. raise: `lo` is the line to stay above; lower: `hi` is the line to stay below; keep: both. */
export interface Range {
  aim: Aim;
  lo: number | null;
  hi: number | null;
}
export const AIM_LABEL: Record<Aim, string> = {
  raise: 'Raise',
  lower: 'Lower',
  keep: 'Keep',
  explore: 'Explore',
};
export const PITCH_MIN = 80;
export const PITCH_MAX = 400;

/** A range with every number it needs (Explore needs none). */
export function complete(r: Range): boolean {
  if (r.aim === 'explore') return true;
  if (r.aim === 'raise') return r.lo !== null && r.lo > 0;
  if (r.aim === 'lower') return r.hi !== null && r.hi > 0;
  return r.lo !== null && r.hi !== null && r.lo > 0 && r.hi > r.lo;
}

export type Where = 'in' | 'above' | 'below' | 'none';
/** Where a pitch is against the range ('none': Explore, or the range is not complete yet). */
export function where(r: Range, hz: number | null): Where {
  if (hz === null || r.aim === 'explore' || !complete(r)) return 'none';
  if (r.lo !== null && hz < r.lo) return 'below';
  if (r.hi !== null && hz > r.hi) return 'above';
  return 'in';
}

/** `n` semitones either side of a middle pitch: the range of the resonance drill (rule: 1 semitone). */
export function around(mid: number, semitones = 1): [number, number] {
  const k = 2 ** (semitones / 12);
  return [Math.round(mid / k), Math.round(mid * k)];
}

const NAMES = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B'];
export function noteOf(hz: number): string {
  const m = Math.round(12 * Math.log2(hz / 440) + 69);
  return NAMES[((m % 12) + 12) % 12] + (Math.floor(m / 12) - 1);
}

const median = (v: number[]) => {
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export interface Summary {
  /** Seconds of counted voice. */
  voicedS: number;
  /** Seconds of it inside the range (0 when there is no range). */
  inRangeS: number;
  /** Separate stretches of flagged readings (unsure or octave), left out. */
  unsureRuns: number;
  /** Median of the counted readings (Hz), null when none. */
  medianHz: number | null;
}

export function summarize(frames: Frame[], r: Range): Summary {
  const ok = frames.filter((f) => f.st === 'ok');
  let runs = 0;
  let prev = false;
  for (const f of frames) {
    const flagged = f.st === 'unsure' || f.st === 'oct';
    if (flagged && !prev) runs++;
    prev = flagged;
  }
  return {
    voicedS: round1(ok.length * HOP_S),
    inRangeS: round1(ok.filter((f) => where(r, f.f) === 'in').length * HOP_S),
    unsureRuns: runs,
    medianHz: ok.length ? Math.round(median(ok.map((f) => f.f))) : null,
  };
}
const round1 = (x: number) => Math.round(x * 10) / 10;

export interface Token {
  /** First and last frame number of the stretch. */
  from: number;
  to: number;
  /** Median of its counted readings (Hz). */
  hz: number;
  /** True while the person may still be saying it (voice within the last QUIET_S). */
  open: boolean;
}
/** A word ends after this much quiet (s). */
export const QUIET_S = 0.3;
/** A stretch shorter than this (s) of counted voice is a click or a breath, not a word. */
export const MIN_WORD_S = 0.2;

/** The words of an attempt: stretches of counted voice separated by at least QUIET_S without voice. */
export function tokens(frames: Frame[]): Token[] {
  const out: Token[] = [];
  let cur: Frame[] = [];
  let quiet = 0;
  const end = frames.length ? frames[frames.length - 1].i : 0;
  const flush = (open: boolean) => {
    const ok = cur.filter((f) => f.st === 'ok');
    if (ok.length * HOP_S >= MIN_WORD_S)
      out.push({ from: cur[0].i, to: cur[cur.length - 1].i, hz: median(ok.map((f) => f.f)), open });
    cur = [];
  };
  for (const f of frames) {
    if (f.st === 'gap') {
      quiet++;
      if (cur.length && quiet * HOP_S >= QUIET_S) flush(false);
    } else {
      quiet = 0;
      cur.push(f);
    }
  }
  if (cur.length) flush(end - cur[cur.length - 1].i < QUIET_S / HOP_S);
  return out;
}

export interface WordResult {
  hz: number;
  /** Semitones from the middle pitch (signed). */
  off: number;
  usable: boolean;
}
/** The pitch rule of the resonance drill: a word whose pitch is more than 1 semitone from the middle is set aside. */
export function judgeWord(t: Token, mid: number, tol = 1): WordResult {
  const off = st(t.hz, mid);
  return { hz: t.hz, off, usable: Math.abs(off) <= tol };
}

export const WORDS = ['heed', 'who’d'] as const;
export const WAYS = ['Neutral', 'Small', 'Large'] as const;
export const SENTENCE =
  'When the sunlight strikes raindrops in the air, they act as a prism and form a rainbow.';

// ---- Examples: generated tone and comparison voices

/** A steady tone with a few harmonics and short fades, 16-bit mono (played through the audio element). */
export function tone(hz: number, seconds = 3, rate = 16000): Int16Array {
  const n = Math.round(seconds * rate);
  const x = new Int16Array(n);
  const fade = Math.round(0.08 * rate);
  for (let i = 0; i < n; i++) {
    const t = i / rate;
    let v = 0;
    for (let k = 1; k <= 4; k++) v += Math.sin(2 * Math.PI * hz * k * t) / k ** 1.5;
    const env = Math.min(1, i / fade, (n - 1 - i) / fade);
    x[i] = Math.round(v * 0.25 * env * 32767);
  }
  return x;
}

export interface Voice {
  clip: string;
  f0: number;
  scale: number;
  corpus: string;
}
export type Pick = 'nearest' | 'brighter' | 'darker' | 'typical';

/** Comparison voices with a clip, close to a pitch: within 1 semitone if there are at least 5, else 2, else 4. */
export function voicesNear(ref: Reference, hz: number): Voice[] {
  const all: Voice[] = [];
  for (let i = 0; i < ref.n; i++)
    if (ref.clip?.[i]) all.push({ clip: ref.clip[i], f0: ref.f0[i], scale: ref.scale[i], corpus: ref.corpus[i] });
  for (const w of [1, 2, 4, 12]) {
    const near = all.filter((v) => Math.abs(st(v.f0, hz)) <= w);
    if (near.length >= 5 || w === 12) return near;
  }
  return [];
}

/** One voice by rule; ties go to the table order, so the choice is the same every time. `around` is the scale of "typical" (default: the median of the voices near the pitch). */
export function pickVoice(ref: Reference, hz: number, how: Pick, around?: number): Voice | null {
  const near = voicesNear(ref, hz);
  if (!near.length) return null;
  if (how === 'nearest') {
    let best = near[0];
    let all = Infinity;
    for (let i = 0; i < ref.n; i++) {
      if (!ref.clip?.[i]) continue;
      const d = Math.abs(st(ref.f0[i], hz));
      if (d < all) {
        all = d;
        best = { clip: ref.clip[i], f0: ref.f0[i], scale: ref.scale[i], corpus: ref.corpus[i] };
      }
    }
    return best;
  }
  const by = [...near].sort((a, b) => a.scale - b.scale);
  if (how === 'brighter') return by[Math.min(by.length - 1, Math.floor(by.length * 0.85))];
  if (how === 'darker') return by[Math.floor(by.length * 0.15)];
  const s0 = around ?? by[by.length >> 1].scale;
  return by.reduce((a, b) => (Math.abs(b.scale - s0) < Math.abs(a.scale - s0) ? b : a));
}

/** The middle of a range, as a geometric mean (pitch is heard on a ratio scale). */
export const mid = (lo: number, hi: number) => Math.round(Math.sqrt(lo * hi));
