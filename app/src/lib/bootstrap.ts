// Interval for the median F0 by a moving-block bootstrap over the F0 track.
//
// Why blocks: neighbouring frames are strongly dependent (pitch glides slowly), so resampling single frames would give
// an interval far too narrow. The moving-block bootstrap (Kunsch 1989; Liu and Singh 1992) draws whole stretches of
// consecutive frames. Block length: 0.5 s = 50 frames of 10 ms, about the length of a syllable group or short phrase
// over which pitch is correlated (a stated choice, not tuned on data). Blocks are all overlapping windows of the full
// track (voiced and unvoiced frames), ceil(N / L) blocks are drawn with replacement, and the statistic is the median of
// the voiced frames in the drawn blocks. 1000 resamples, 95% percentile interval, seeded for repeatable output.
export const BLOCK_S = 0.5;
export const HOP_S = 0.01;
/** Frames at or below this F0 (Hz) are censored, as in crates/dsp/src/f0.rs: 60 Hz floor times one semitone. */
export const F0_CENSOR_HZ = 60 * 2 ** (1 / 12);

function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function median(v: number[]): number {
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

export function medianF0Ci(
  track: ArrayLike<number>,
  opts: { blockS?: number; n?: number; seed?: number } = {},
): [number, number] | null {
  const L = Math.max(1, Math.round((opts.blockS ?? BLOCK_S) / HOP_S));
  const B = opts.n ?? 1000;
  const N = track.length;
  if (N < 2 * L) return null;
  let voiced = 0;
  for (let i = 0; i < N; i++) if (track[i] > F0_CENSOR_HZ) voiced++;
  if (voiced < 20) return null;
  const rnd = mulberry32(opts.seed ?? 1);
  const starts = N - L + 1;
  const draws = Math.ceil(N / L);
  const meds: number[] = [];
  for (let b = 0; b < B; b++) {
    const v: number[] = [];
    for (let d = 0; d < draws; d++) {
      const s = Math.floor(rnd() * starts);
      for (let i = s; i < s + L; i++)
        if (track[i] > F0_CENSOR_HZ) v.push(track[i]);
    }
    if (v.length) meds.push(median(v));
  }
  meds.sort((a, b) => a - b);
  const q = (p: number) =>
    meds[Math.min(meds.length - 1, Math.floor(p * meds.length))];
  return [q(0.025), q(0.975)];
}
