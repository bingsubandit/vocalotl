// "Is there a voice in the 'aaah' window?" for the sound check. The dsp's `check` only counts loud frames (a steady loud
// noise is "voice" to it), so the held vowel is also judged by the pitch tracker: frames with a pitch are voiced. A steady
// tone that is just as voiced in the quiet parts (a hum) is not a voice either.
import type { CheckReport } from './dsp';
import { LEAD_S, VOWEL_S } from './level';

/** Seconds of the 3 s "aaah" that must be voiced. */
export const MIN_HELD_VOICE_S = 1;
/** Pitch frames are 10 ms apart. */
const FRAME_S = 0.01;
/** More than this share of the opening quiet part voiced: a steady tone, not a voice. */
const QUIET_VOICED_MAX = 0.5;

export function voicedSeconds(f0: ArrayLike<number>, from: number, to: number): number {
  let n = 0;
  const a = Math.max(0, Math.floor(from / FRAME_S));
  const b = Math.min(f0.length, Math.ceil(to / FRAME_S));
  for (let i = a; i < b; i++) if (f0[i] > 0) n++;
  return n * FRAME_S;
}

/// Adds the `voice-held` finding (suspect: no voice in the "aaah" window) to a sound check report. `f0`: the pitch track of
/// the same take, 10 ms frames, 0 = unvoiced.
export function withHeldVoice(report: CheckReport, f0: ArrayLike<number>): CheckReport {
  const held = voicedSeconds(f0, LEAD_S, LEAD_S + VOWEL_S);
  // the lead is the one quiet part nobody speaks in yet (the end one may still hold the vowel or the next word)
  const steady = voicedSeconds(f0, 0, LEAD_S) > QUIET_VOICED_MAX * LEAD_S;
  const ok = held >= MIN_HELD_VOICE_S && !steady;
  return {
    ...report,
    findings: [
      ...report.findings,
      {
        id: 'voice-held',
        status: ok ? 'pass' : 'suspect',
        value: held,
        detail: `${held.toFixed(1)} s of voice in the “aaah”${steady ? ' (voiced before the “aaah” too)' : ''}`,
      },
    ],
  };
}
