// The dsp audio-check limits the live meter uses (public/data/thresholds.json, written by scripts/prepare-data.mjs from
// the dsp crate's constants).
export interface Thresholds {
  /** Loud frames (95th percentile of the 20 ms RMS) below this are "too quiet" (dBFS). */
  quietDbfs: number;
  /** Share of samples at full scale above which the take is called clipped. */
  clipFracLimit: number;
  /** |sample| at or above this counts as full scale. */
  fullScale: number;
}
export async function loadThresholds(url: string): Promise<Thresholds> {
  const r = await fetch(url);
  if (!r.ok) throw new Error('thresholds');
  return (await r.json()) as Thresholds;
}
