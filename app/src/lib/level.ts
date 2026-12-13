// Level meter scale and zones, and the timing of the sound check and the reading.
//
// Position: RMS of a capture block in dBFS on a 60 dB range, 0 at -60 dBFS (the "too quiet" limit of the audio
// checks, crates/dsp/src/checks.rs QUIET_DBFS) and 1 at full scale.
// Zones: the edges are the approved design values (docs/design/mockups/soundcheck.html): good from 52% (about
// -29 dBFS) to 86% (about -8 dBFS). They only steer the speaker while recording; the verdict is the audio checks
// run on the whole take.
export const METER_DB_RANGE = 60;
export const ZONE_GOOD_FROM = 0.52;
export const ZONE_LOUD_FROM = 0.86;

export type Zone = 'quiet' | 'good' | 'loud';

export function meterPos(rms: number): number {
  if (!(rms > 0)) return 0;
  const db = 20 * Math.log10(rms);
  return Math.min(1, Math.max(0, (db + METER_DB_RANGE) / METER_DB_RANGE));
}
export function zoneOf(pos: number): Zone {
  return pos < ZONE_GOOD_FROM
    ? 'quiet'
    : pos < ZONE_LOUD_FROM
      ? 'good'
      : 'loud';
}
export const ZONE_LABEL: Record<Zone, string> = {
  quiet: 'Too quiet',
  good: 'Good',
  loud: 'Too loud',
};

// Sound check: silence, held vowel, silence (seconds).
export const SILENCE_S = 2.5;
export const VOWEL_S = 4;
export const CHECK_S = 2 * SILENCE_S + VOWEL_S;
export type CheckPhase = 0 | 1 | 2;
export function checkPhase(elapsed: number): CheckPhase {
  return elapsed < SILENCE_S ? 0 : elapsed < SILENCE_S + VOWEL_S ? 1 : 2;
}
/// Seconds left in the phase, rounded up, at least 1.
export function phaseLeft(elapsed: number): number {
  const ends = [SILENCE_S, SILENCE_S + VOWEL_S, CHECK_S];
  return Math.max(1, Math.ceil(ends[checkPhase(elapsed)] - elapsed));
}
/// Share of the phase that has passed, 0 to 1.
export function phaseFrac(elapsed: number): number {
  const p = checkPhase(elapsed);
  const start = [0, SILENCE_S, SILENCE_S + VOWEL_S][p];
  const len = [SILENCE_S, VOWEL_S, SILENCE_S][p];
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
