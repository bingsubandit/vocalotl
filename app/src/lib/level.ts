// Level meter scale and the words that go with it.
//
// The words must never contradict the audio checks (crates/dsp/src/checks.rs), so their limits are the dsp crate's own
// constants (public/data/thresholds.json, written by scripts/prepare-data.mjs):
//  - "Too quiet": the loud frames are below QUIET_DBFS. The check uses the 95th percentile of 20 ms RMS frames, so the
//    meter judges the 95th percentile of the RMS blocks of the last second (`LevelTracker`), not one block: a pause
//    between words is not "too quiet".
//  - "Too loud": the share of samples at full scale (|x| >= the clip_fraction level) since the take started is above
//    CLIP_FRAC_LIMIT, the same test as the clipping check, counted live.
// Between those, the approved design's target band (docs/design/mockups/soundcheck.html: 52% to 86% of the scale) is
// "Good"; below it "A bit quiet", above it "A bit loud". Those two only steer; neither can fail the check.
// Bar position: dB from QUIET_DBFS (0) to full scale (1), so the left end of the scale is the check's own limit.
import type { Thresholds } from './thresholds';

export const ZONE_GOOD_FROM = 0.52;
export const ZONE_LOUD_FROM = 0.86;

export type Zone = 'quiet' | 'bit-quiet' | 'good' | 'bit-loud' | 'loud';
export const ZONE_LABEL: Record<Zone, string> = {
  quiet: 'Too quiet',
  'bit-quiet': 'A bit quiet',
  good: 'Good',
  'bit-loud': 'A bit loud',
  loud: 'Too loud',
};

export function rmsDb(rms: number): number {
  return rms > 0 ? 20 * Math.log10(rms) : -Infinity;
}
/// Bar position 0 to 1 of an RMS value.
export function meterPos(
  rms: number,
  t: Pick<Thresholds, 'quietDbfs'>,
): number {
  const db = rmsDb(rms);
  return Math.min(1, Math.max(0, (db - t.quietDbfs) / -t.quietDbfs));
}
export function zoneOf(
  loudRms: number,
  clipShare: number,
  t: Thresholds,
): Zone {
  if (clipShare > t.clipFracLimit) return 'loud';
  if (rmsDb(loudRms) < t.quietDbfs) return 'quiet';
  const pos = meterPos(loudRms, t);
  return pos < ZONE_GOOD_FROM
    ? 'bit-quiet'
    : pos < ZONE_LOUD_FROM
      ? 'good'
      : 'bit-loud';
}

/// Keeps the capture blocks of the last `windowS` seconds (their RMS) and the clipped share since the start.
export class LevelTracker {
  private blocks: { rms: number; n: number }[] = [];
  private inWindow = 0;
  private clipped = 0;
  private total = 0;
  constructor(
    private rate: number,
    private windowS = 1,
  ) {}
  push(rms: number, clipped: number, n: number) {
    this.blocks.push({ rms, n });
    this.inWindow += n;
    this.clipped += clipped;
    this.total += n;
    while (
      this.blocks.length > 1 &&
      this.inWindow - this.blocks[0].n >= this.windowS * this.rate
    )
      this.inWindow -= this.blocks.shift()!.n;
  }
  /// 95th percentile of the block RMS in the window (the check's "loud frames" measure).
  loud(): number {
    if (!this.blocks.length) return 0;
    const v = this.blocks.map((b) => b.rms).sort((a, b) => a - b);
    return v[Math.min(v.length - 1, Math.floor(0.95 * v.length))];
  }
  clipShare(): number {
    return this.total ? this.clipped / this.total : 0;
  }
}

// Sound check: quiet, held vowel, quiet (seconds). It was 2.5 + 4 + 2.5 = 9 s. The quiet parts only have to give the
// noise floor (the median of their 20 ms levels, crates/dsp/src/checks.rs), which agrees within 1 dB with the 9 s take
// (soundcheck.test.ts), so they are 2 s together; the end one stays at the check's TREND_PAUSE_S of 1.2 s so the gain
// check can run, and the vowel at 3 s so that at least MIN_VOICE_S (2 s) of voice remains after a late start.
export const LEAD_S = 0.8;
export const VOWEL_S = 3;
export const TAIL_S = 1.2;
export const CHECK_S = LEAD_S + VOWEL_S + TAIL_S;
export type CheckPhase = 0 | 1 | 2;
export function checkPhase(elapsed: number): CheckPhase {
  return elapsed < LEAD_S ? 0 : elapsed < LEAD_S + VOWEL_S ? 1 : 2;
}
/// Share of the phase that has passed, 0 to 1.
export function phaseFrac(elapsed: number): number {
  const p = checkPhase(elapsed);
  const start = [0, LEAD_S, LEAD_S + VOWEL_S][p];
  const len = [LEAD_S, VOWEL_S, TAIL_S][p];
  return Math.min(1, Math.max(0, (elapsed - start) / len));
}

// Reading: the expected length of the passage, for the progress ring and "about 0:20 left". Words divided by a
// normal conversational rate of 150 words per minute (a display estimate; nothing is cut off at that time).
export const READING_WPM = 150;
export function expectedReadingS(text: string): number {
  const words = text.split(/\s+/).filter(Boolean).length;
  return (words / READING_WPM) * 60;
}
export function clock(s: number): string {
  const t = Math.max(0, Math.floor(s));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`;
}
