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
