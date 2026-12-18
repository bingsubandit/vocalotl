// The Map's List view: the comparison voices closest to you, each with its difference from you on both axes and the 95% range
// of that difference (from your own 95% range). Distance is the same standardised log pitch and log scale as "voices near
// you" (reference.ts nearestVoices) but over every voice that passes the filters, with or without a clip.
import type { Reference } from './reference';

export interface ListRow {
  i: number;
  f0: number;
  scale: number;
  /** Semitones from you: [estimate, at your upper end, at your lower end]. */
  st: [number, number, number];
  /** Scale difference from you: [estimate, at your upper end, at your lower end]. */
  sc: [number, number, number];
  clip: string;
  dur: number;
  corpus: string;
  label: string;
}

const std = (v: number[]) => {
  const m = v.reduce((a, b) => a + b, 0) / v.length;
  return { m, sd: Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / v.length) || 1 };
};

export function closestList(
  ref: Reference,
  mask: boolean[],
  you: { f0: number; scale: number; f0Ci: [number, number] | null; ci: [number, number] | null },
  k: number,
): ListRow[] {
  if (!ref.n) return [];
  const lf = ref.f0.map(Math.log);
  const ls = ref.scale.map(Math.log);
  const a = std(lf);
  const b = std(ls);
  const yf = Math.log(you.f0);
  const ys = Math.log(you.scale);
  const idx: { i: number; d: number }[] = [];
  for (let i = 0; i < ref.n; i++)
    if (mask[i]) idx.push({ i, d: ((lf[i] - yf) / a.sd) ** 2 + ((ls[i] - ys) / b.sd) ** 2 });
  idx.sort((p, q) => p.d - q.d || p.i - q.i);
  const st = (hz: number, yhz: number) => 12 * Math.log2(hz / yhz);
  const fCi = you.f0Ci ?? [you.f0, you.f0];
  const sCi = you.ci ?? [you.scale, you.scale];
  return idx.slice(0, k).map(({ i }) => ({
    i,
    f0: ref.f0[i],
    scale: ref.scale[i],
    st: [st(ref.f0[i], you.f0), st(ref.f0[i], fCi[1]), st(ref.f0[i], fCi[0])],
    sc: [ref.scale[i] - you.scale, ref.scale[i] - sCi[1], ref.scale[i] - sCi[0]],
    clip: ref.clip?.[i] ?? '',
    dur: ref.dur?.[i] ?? 0,
    corpus: ref.corpus?.[i] ?? '',
    label: ref.label[i] === 'F' ? 'female' : 'male',
  }));
}
