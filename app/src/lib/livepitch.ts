// Live pitch (M4c). Two parts, both pure and testable without a browser:
//  - `PitchStream` turns microphone blocks into 10 ms pitch frames with the dsp's F0 tracker (`vl_f0_track`, the same pYIN
//    tracker the saved takes use) on a short sliding window, so a reading is ready about 45 ms (the tracker's look-ahead)
//    plus one update step after the sound.
//  - `Classifier` decides, frame by frame, which readings count: gaps (no voice), creak or floor lock, octave jumps and
//    sudden jumps are flagged and never counted, unless the new pitch holds (a person really moved).
export const HOP_S = 0.01;
/** Look-ahead of the tracker (s): 25 ms of window half-width plus the longest lag (tau_max, 17 ms), rounded up. */
export const LOOKAHEAD_S = 0.045;
/** Frames of earlier audio re-tracked in each window, so the Viterbi path starts on settled ground. */
const OVERLAP = 25;
/** New frames to wait for before tracking again (40 ms). */
const MIN_NEW = 4;
/** Frames at or below this are creak or the tracker's floor (crates/dsp/src/f0.rs F0_CENSOR_HZ). */
export const FLOOR_HZ = 63.57;
/** A reading further than this from the recent level (semitones) is a sudden jump. */
export const JUMP_ST = 4;
/** An octave error: the reading is within this many semitones of 1 or 2 octaves from the recent level. */
export const OCT_TOL_ST = 1.5;
/** Frames in a row (within SAME_ST of each other) that make a jump real: 50 ms; an octave leap needs 120 ms. */
export const HOLD_JUMP = 5;
export const HOLD_OCT = 12;
const SAME_ST = 1.5;
const LEVEL_N = 8;
/** No counted reading for this many frames (400 ms): a new phrase, the next reading is taken as it comes. */
const LEVEL_AGE = 40;

export type FrameState = 'ok' | 'unsure' | 'oct' | 'gap';
export interface Frame {
  /** Absolute frame number; its time is i * HOP_S. */
  i: number;
  f: number;
  st: FrameState;
}

export const st = (a: number, b: number) => 12 * Math.log2(a / b);
const median = (v: number[]) => {
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export class Classifier {
  frames: Frame[] = [];
  #level: number[] = [];
  #lastOk = -1e9;
  #pending: Frame[] = [];

  /** Classify the next frame (Hz, 0 = not voiced). Returns the index of the first earlier frame whose state changed to counted, or null. */
  push(f: number): number | null {
    const i = this.frames.length;
    if (i - this.#lastOk > LEVEL_AGE) this.#level = [];
    const add = (state: FrameState): Frame => {
      const fr = { i, f, st: state };
      this.frames.push(fr);
      return fr;
    };
    if (!(f > 0)) {
      add('gap');
      this.#pending = [];
      return null;
    }
    if (f <= FLOOR_HZ) {
      add('unsure');
      this.#pending = [];
      return null;
    }
    const lvl = this.#level.length ? median(this.#level) : 0;
    if (!lvl) return this.#ok(add('ok'));
    const d = Math.abs(st(f, lvl));
    const oct = Math.abs(d - 12) <= OCT_TOL_ST || Math.abs(d - 24) <= OCT_TOL_ST;
    if (!oct && d <= JUMP_ST) {
      this.#pending = [];
      return this.#ok(add('ok'));
    }
    const last = this.#pending[this.#pending.length - 1];
    if (!last || Math.abs(st(f, last.f)) > SAME_ST) this.#pending = [];
    const fr = add(oct ? 'oct' : 'unsure');
    this.#pending.push(fr);
    if (this.#pending.length >= (oct ? HOLD_OCT : HOLD_JUMP)) {
      const first = this.#pending[0].i;
      this.#level = [];
      for (const p of this.#pending) {
        p.st = 'ok';
        this.#ok(p);
      }
      this.#pending = [];
      return first;
    }
    return null;
  }

  #ok(fr: Frame): null {
    this.#level.push(fr.f);
    if (this.#level.length > LEVEL_N) this.#level.shift();
    this.#lastOk = fr.i;
    return null;
  }
}

export interface Reading {
  /** The smoothed counted pitch (Hz), or null. */
  hz: number | null;
  /** The newest frame is flagged (unsure or octave): show "—" and the unsure note. */
  unsure: boolean;
  /** Voice in the last 300 ms. */
  voiced: boolean;
  /** Seconds since the last voiced frame (Infinity before any). */
  quietS: number;
}

/** What to show now, from the newest frames. */
export function reading(frames: Frame[]): Reading {
  const n = frames.length;
  let lastVoiced = -1;
  for (let k = n - 1; k >= 0; k--)
    if (frames[k].st !== 'gap') {
      lastVoiced = k;
      break;
    }
  const quietS = lastVoiced < 0 ? Infinity : (n - 1 - lastVoiced) * HOP_S;
  const voiced = quietS <= 0.3;
  const newest = frames[n - 1];
  const unsure = !!newest && (newest.st === 'unsure' || newest.st === 'oct');
  const recent = frames
    .slice(-5)
    .filter((x) => x.st === 'ok')
    .map((x) => x.f);
  const hz = voiced && !unsure && recent.length ? median(recent.slice(-3)) : null;
  return { hz, unsure, voiced, quietS };
}

export type Track = (pcm: Float32Array, rate: number) => Float32Array;

export interface Update {
  /** New frames, in order (already in `stream.cls.frames`). */
  frames: Frame[];
  /** Earlier frames from this index on were flagged and are now counted (a held jump). */
  revisedFrom: number | null;
}

export class PitchStream {
  readonly cls = new Classifier();
  #buf = new Float32Array(0);
  /** Absolute sample index of #buf[0]. */
  #base = 0;
  #total = 0;
  #next = 0; // next absolute frame to emit
  constructor(
    private readonly track: Track,
    readonly rate: number,
  ) {}

  /** Add a block of samples; returns the new frames when enough audio has arrived (else null). */
  push(block: Float32Array): Update | null {
    const need = this.#total + block.length - this.#base;
    if (need > this.#buf.length) {
      const grown = new Float32Array(Math.max(need, this.#buf.length * 2, 1 << 15));
      grown.set(this.#buf);
      this.#buf = grown;
    }
    this.#buf.set(block, this.#total - this.#base);
    this.#total += block.length;
    const kMax = Math.floor((this.#total / this.rate - LOOKAHEAD_S) / HOP_S);
    if (kMax - this.#next + 1 < MIN_NEW) return null;
    const k0 = Math.max(0, this.#next - OVERLAP);
    const s0 = Math.round(k0 * HOP_S * this.rate);
    const win = this.#buf.subarray(s0 - this.#base, this.#total - this.#base);
    const f0 = this.track(win, this.rate);
    const out: Frame[] = [];
    let revisedFrom: number | null = null;
    const before = this.cls.frames.length;
    for (let k = this.#next; k <= kMax; k++) {
      const j = k - k0;
      const r = this.cls.push(j < f0.length ? f0[j] : 0);
      if (r !== null && revisedFrom === null) revisedFrom = r;
    }
    out.push(...this.cls.frames.slice(before));
    this.#next = kMax + 1;
    // drop audio the next window will not need
    const keep = Math.max(0, this.#next - OVERLAP) * HOP_S * this.rate;
    const drop = Math.floor(keep) - this.#base;
    if (drop > this.rate * 2) {
      this.#buf = this.#buf.slice(drop);
      this.#base += drop;
    }
    return { frames: out, revisedFrom };
  }
}
