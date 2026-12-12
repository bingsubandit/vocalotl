// Reference speakers for the map: dev-fold speakers of data/splits/m3_speakers.json (never the locked test fold),
// built by scripts/prepare-data.mjs from data/cues/*.speakers.v1.jsonl.
export interface Reference {
  n: number;
  f0: number[];
  scale: number[];
  lo: number[];
  hi: number[];
  label: string[];
  /** Corpus of each speaker (LibriSpeech or VCTK). */
  corpus: string[];
  /** Clip name of each speaker (file base name under clips/<format>/), '' when the speaker has none. */
  clip?: string[];
  /** Length in seconds of each speaker's clip, 0 when not recorded (the table build knows it for LibriSpeech only). */
  dur?: number[];
}

export async function loadReference(url: string): Promise<Reference> {
  const r = await fetch(url);
  if (!r.ok) throw new Error('reference table missing');
  return (await r.json()) as Reference;
}

/// Share of reference speakers strictly below a value (0 to 1).
export function shareBelow(values: number[], x: number): number {
  return values.length
    ? values.filter((v) => v < x).length / values.length
    : NaN;
}

/// Share of the reference scale CIs that contain x or lie on both sides is not needed; the user's CI is shown instead.
export function describeShare(p: number): string {
  const pct = Math.round(p * 100);
  if (pct <= 0) return 'lower than every reference speaker';
  if (pct >= 100) return 'higher than every reference speaker';
  return `higher than about ${pct} out of 100 reference speakers`;
}

export interface Nearby {
  index: number;
  /** Distance in standardised log pitch and log scale (z-scores over the whole reference table). */
  dist: number;
}

/// The k reference speakers with a clip nearest to a point, by Euclidean distance in standardised ln(F0) and ln(s):
/// each axis is divided by its standard deviation over the reference table, so one unit is one spread on either axis.
/// Ties go to the lower table index, so the list is deterministic.
export function nearestVoices(
  ref: Reference,
  f0: number,
  scale: number,
  k = 5,
): Nearby[] {
  if (!ref.n || !ref.clip || !(f0 > 0) || !(scale > 0)) return [];
  const lf = ref.f0.map(Math.log);
  const ls = ref.scale.map(Math.log);
  const stat = (v: number[]) => {
    const m = v.reduce((a, b) => a + b, 0) / v.length;
    const sd = Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / v.length);
    return { m, sd: sd || 1 };
  };
  const a = stat(lf);
  const b = stat(ls);
  const x = (Math.log(f0) - a.m) / a.sd;
  const y = (Math.log(scale) - b.m) / b.sd;
  const out: Nearby[] = [];
  for (let i = 0; i < ref.n; i++) {
    if (!ref.clip[i]) continue;
    out.push({
      index: i,
      dist: Math.hypot((lf[i] - a.m) / a.sd - x, (ls[i] - b.m) / b.sd - y),
    });
  }
  return out.sort((p, q) => p.dist - q.dist || p.index - q.index).slice(0, k);
}
