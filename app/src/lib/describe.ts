// Plain-language descriptions of the numbers: what each means and how sure we are.
import type { Cues, PassageStats } from './analysis';
import { describeShare, shareBelow, type Reference } from './reference';

const NOTES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
export function noteName(hz: number): string {
  const m = Math.round(69 + 12 * Math.log2(hz / 440));
  return `${NOTES[((m % 12) + 12) % 12]}${Math.floor(m / 12) - 1}`;
}

export interface Described {
  headline: string;
  meaning: string;
  sure: string;
}

export function describePitch(c: Cues): Described {
  const spread = c.f0SdSt;
  return {
    headline: `${c.f0MedianHz.toFixed(0)} Hz (about ${noteName(c.f0MedianHz)})${c.f0MedianCi ? `, 95% range ${c.f0MedianCi[0].toFixed(0)} to ${c.f0MedianCi[1].toFixed(0)} Hz` : ''}`,
    meaning: `This is the middle of your speaking pitch while reading: half of the voiced moments were higher, half lower. Your upper range reached ${c.f0P90Hz.toFixed(0)} Hz (9 in 10 voiced moments were lower), and your pitch varied by about ${spread.toFixed(1)} semitones.`,
    sure: c.f0MedianCi
      ? `We are 95% sure your median pitch lies between ${c.f0MedianCi[0].toFixed(0)} and ${c.f0MedianCi[1].toFixed(0)} Hz. It is measured over ${c.f0VoicedSeconds.toFixed(0)} seconds of voiced speech; reading on another day will move it by the natural variation of your voice as well.`
      : `Measured over ${c.f0VoicedSeconds.toFixed(0)} seconds of voiced speech; the recording was too short to give a margin.`,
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
    meaning: `The resonances of your vowels are ${rel} the reference vowel norms (1.00). A higher scale means higher vowel resonances, as from a shorter vocal tract.${place}`,
    sure: `We are 95% sure the true value lies between ${lo.toFixed(2)} and ${hi.toFixed(2)}. It rests on ${c.vowelTokens} vowel sounds from your reading; more vowels narrow the range.`,
  };
}

export function describeQuality(p: PassageStats): string {
  const snr =
    p.snrDb === null
      ? 'noise level not measured'
      : `voice about ${p.snrDb.toFixed(0)} dB above the background`;
  return `${p.wordsFound} of ${p.wordsInScript} passage words found, ${snr}.`;
}
