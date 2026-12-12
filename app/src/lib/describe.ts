// Short descriptions of the numbers: value with its range on one line, at most one sentence. The explanations
// (what the scale means, how ranges are computed, percentiles) are `details`, shown behind one disclosure.
import type { Cues, PassageStats } from './analysis';
import { MIN_F0_VOICED_S } from './quality';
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
      headline: 'No pitch number',
      line: 'Too little steady voice to measure pitch.',
      detail: `Only ${c.f0VoicedSeconds.toFixed(1)} seconds of steady voiced speech were found; pitch needs at least ${MIN_F0_VOICED_S} seconds. Creaky stretches are left out of the pitch.`,
    };
  const ci = c.f0MedianCi;
  return {
    headline: `${c.f0MedianHz.toFixed(0)} Hz${ci ? ` (95% range ${ci[0].toFixed(0)} to ${ci[1].toFixed(0)})` : ''}`,
    line: `About ${noteName(c.f0MedianHz)}; your upper range reaches ${c.f0P90Hz.toFixed(0)} Hz.`,
    detail: `Pitch is the median of the voiced moments while you read (about ${noteName(c.f0MedianHz)}); 9 in 10 were below ${c.f0P90Hz.toFixed(0)} Hz and your pitch moved by about ${c.f0SdSt.toFixed(1)} semitones. ${ci ? `The 95% range comes from resampling stretches of half a second of your pitch track; ` : ''}measured over ${c.f0VoicedSeconds.toFixed(0)} seconds of voiced speech. Another day will differ by the natural variation of your voice as well.`,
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
    ? ` Among ${ref.n} reference speakers it is ${describeShare(shareBelow(ref.scale, c.scale))}.`
    : '';
  return {
    headline: `${c.scale.toFixed(2)} (95% range ${lo.toFixed(2)} to ${hi.toFixed(2)})`,
    line: `1.00 is the reference norm; higher means higher vowel resonances.`,
    detail: `Your vowel resonances are ${rel} the reference vowel norms (1.00); a higher scale is what a shorter vocal tract gives.${place} We are 95% sure the true value lies between ${lo.toFixed(2)} and ${hi.toFixed(2)}; it rests on ${c.vowelTokens} vowel sounds from your reading, and more vowels narrow the range.`,
  };
}

export function describeQuality(p: PassageStats): string {
  const snr =
    p.snrDb === null
      ? 'noise level not measured'
      : `voice about ${p.snrDb.toFixed(0)} dB above the background`;
  return `${p.wordsFound} of ${p.wordsInScript} passage words found, ${snr}.`;
}
