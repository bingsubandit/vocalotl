// Short descriptions of the numbers: value with its range on one line, at most one sentence. The explanations
// (what the scale means, how ranges are computed, percentiles) are `details`, shown behind one disclosure.
import type { Cues, PassageStats } from './analysis';
import { MIN_F0_VOICED_S } from './quality';
import { fmtRes, resPct } from './resonance';
import { describeShare, shareBelow, type Reference } from './reference';

const NOTES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
export function noteName(hz: number): string {
  const m = Math.round(69 + 12 * Math.log2(hz / 440));
  return `${NOTES[((m % 12) + 12) % 12]}${Math.floor(m / 12) - 1}`;
}

export interface Described {
  /** Value and its 95% range, one line. */
  headline: string;
  /** At most one short sentence. */
  line: string;
  /** Longer explanation, for the disclosure. */
  detail: string;
}

export function describePitch(c: Cues): Described {
  if (!Number.isFinite(c.f0MedianHz))
    return {
      headline: 'Pitch not measured',
      line: 'There was not enough steady voice to measure pitch.',
      detail: `Only ${c.f0VoicedSeconds.toFixed(1)} seconds of steady voice were found. Pitch needs at least ${MIN_F0_VOICED_S} seconds. Creaky parts are not counted.`,
    };
  const ci = c.f0MedianCi;
  return {
    headline: `${c.f0MedianHz.toFixed(0)} Hz${ci ? ` (95% range ${ci[0].toFixed(0)} to ${ci[1].toFixed(0)})` : ''}`,
    line: `About ${noteName(c.f0MedianHz)}, and your highest 10% is above ${c.f0P90Hz.toFixed(0)} Hz.`,
    detail: `Pitch is the middle value of your voice while you read (about ${noteName(c.f0MedianHz)}). 9 in 10 values were below ${c.f0P90Hz.toFixed(0)} Hz. Your pitch varied by about ${c.f0SdSt.toFixed(1)} semitones. ${ci ? 'The 95% range shows how sure the number is. ' : ''}It was measured over ${c.f0VoicedSeconds.toFixed(0)} seconds of voice. Your pitch also varies from day to day.`,
  };
}

export function describeScale(c: Cues, ref: Reference | null): Described {
  const [lo, hi] = c.scaleCi;
  const pct = (c.scale - 1) * 100;
  const rel =
    Math.abs(pct) < 1
      ? 'about equal to'
      : `${Math.abs(pct).toFixed(0)}% ${pct > 0 ? 'higher than' : 'lower than'}`;
  const place = ref
    ? ` Among ${ref.n} comparison voices it is ${describeShare(shareBelow(ref.scale, c.scale))}.`
    : '';
  return {
    headline: `${fmtRes(c.scale)} (95% range ${resPct(lo)} to ${resPct(hi)} %)`,
    line: `100 % is the reference voice, and a higher number means higher resonance.`,
    detail: `Your resonance is ${rel} the reference (100 %). A shorter vocal tract gives a higher number.${place} The true value is between ${resPct(lo)} and ${resPct(hi)} % (95% likely). It is based on ${c.vowelTokens} vowels from your reading. More vowels make the range smaller.`,
  };
}

export function describeQuality(p: PassageStats): string {
  const snr =
    p.snrDb === null
      ? 'Background noise was not measured.'
      : `Your voice is about ${p.snrDb.toFixed(0)} dB louder than the background.`;
  return `${p.wordsFound} of ${p.wordsInScript} words from the passage were found. ${snr}`;
}
