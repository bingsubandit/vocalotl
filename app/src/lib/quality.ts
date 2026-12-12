// Plain-language copy for the audio checks and the passage-level quality flags.
//
// PROVISIONAL: the limits behind every "suspect" (crates/dsp/src/checks.rs) and the passage limits below are
// spike-level choices, not yet derived from how much each problem shifts the measures in the benchmark
// (docs/plan.md, "check every recording"). The app says so wherever it shows a problem.
import type { CheckReport, Finding } from './dsp';

export interface Flag {
  id: string;
  /// 'problem' lowers trust in the numbers, 'note' is information.
  level: 'problem' | 'note';
  title: string;
  fix: string;
  effect: string;
}

/// Passage-level limits. PROVISIONAL (hand-picked, not derived).
export const PASSAGE_LIMITS = {
  /// Fewer found words than this share of the script: the read is too incomplete to trust.
  minWordsFoundFrac: 0.8,
  /// More garbage (audio the aligner could not match to the script) than this share of the recording.
  maxGarbageFrac: 0.25,
  /// Fewer usable vowel sounds (long enough to track formants) than this and the scale has little to stand on.
  /// The only passage read seen so far (synthetic fixture) gave 38 of 105 vowel intervals.
  minVowelTokens: 20,
  /// Mean aligner posterior of the vowels below this: the alignment is unsure.
  minVowelConf: 0.5,
  provisional: true,
} as const;

interface Copy {
  title: string;
  fix: string;
  effect: string;
}

/// One entry per check id that can come out 'suspect'.
export const CHECK_COPY: Record<string, Copy> = {
  level: {
    title: 'The recording is very quiet.',
    fix: 'Hold the phone or microphone closer (about a hand span from your mouth) and speak at your normal volume.',
    effect:
      'Quiet audio hides weak sounds in noise and lowers the accuracy of the resonance measure.',
  },
  clipping: {
    title:
      'The recording is distorted: the loudest parts hit the limit of the microphone.',
    fix: 'Move the microphone a little farther away or lower the input volume, and do not speak straight into it.',
    effect:
      'Clipping changes the shape of the sound and biases the resonance measure.',
  },
  noise: {
    title: 'The room is noisy compared with your voice.',
    fix: 'A quieter room would help: close windows, turn off fans, and hold the microphone closer.',
    effect: 'Noise makes pitch and resonance readings less certain.',
  },
  gate: {
    title:
      'Silences are completely empty, so a noise gate or strong noise suppression is cutting the sound.',
    fix: 'Switch off noise suppression or voice isolation for this app (on iPhone: Control Center, Mic Mode, Standard), or use another microphone.',
    effect:
      'A gate clips the quiet starts and ends of sounds and alters the spectrum; resonance readings may be off.',
  },
  'agc-release': {
    title:
      'The microphone raises its volume in pauses (automatic gain control).',
    fix: 'Turn off automatic gain or "voice enhancement" for the microphone in your system settings, or use another microphone.',
    effect:
      'Changing gain flattens loudness; pitch and resonance are only mildly affected, but weight measures would not be.',
  },
  'nr-hangover': {
    title:
      'The background sound fades out after you speak, so noise suppression is active.',
    fix: 'Switch off noise suppression or voice isolation (on iPhone: Control Center, Mic Mode, Standard), or use another microphone.',
    effect:
      'Noise suppression reshapes the spectrum, so resonance readings may be off.',
  },
  bandlimit: {
    title:
      'This microphone cuts off high sounds (a low-pass filter or a limited headset).',
    fix: 'Use the built-in or a wired microphone instead of a Bluetooth headset, and avoid voice-call modes.',
    effect:
      'Missing high frequencies mostly harm weight and /s/ measures; the resonance scale is probably less affected, but we cannot say how much yet.',
  },
  'voice-isolation': {
    title:
      'The phone is applying Voice Isolation, a noise remover that changes the sound even when the app asks for raw audio.',
    fix: 'Open Control Center (swipe down), tap Mic Mode, choose Standard, then record again.',
    effect:
      'The filter removes parts of the sound; readings from this recording should not be trusted.',
  },
  'settings-ignored': {
    title:
      'The browser did not switch off its sound processing, although the app asked it to.',
    fix: 'Try another browser (Chrome or Safari on a computer or phone), or another microphone.',
    effect:
      'Processed audio can change both pitch tracking and the resonance measure.',
  },
};

export const INCONCLUSIVE_COPY: Record<string, string> = {
  voice: 'Not enough voice was found for every check to run.',
  pause:
    'There was no quiet stretch of at least 0.6 seconds, so the noise checks could not run. Stay silent for a moment at the start and end.',
  'agc-release':
    'There was no pause of 1.2 seconds after your voice, so the gain check was skipped.',
  bandlimit:
    'The band-limit check could not run (the silence was too short, digitally empty, or the sample rate is low).',
};

export function findingsToFlags(
  findings: Finding[],
  extra: Flag[] = [],
): Flag[] {
  const flags: Flag[] = [...extra];
  for (const f of findings) {
    const c = CHECK_COPY[f.id];
    if (f.status === 'suspect' && c)
      flags.push({ id: f.id, level: 'problem', ...c });
    else if (f.status === 'inconclusive' && INCONCLUSIVE_COPY[f.id]) {
      flags.push({
        id: `${f.id}-skipped`,
        level: 'note',
        title: INCONCLUSIVE_COPY[f.id],
        fix: '',
        effect: '',
      });
    }
  }
  return flags;
}

/// Flags that mean the recording itself, not only its numbers, should be redone before measuring.
export const BLOCKING = new Set([
  'gate',
  'nr-hangover',
  'voice-isolation',
  'settings-ignored',
  'level',
  'clipping',
]);

export function settingsFlag(
  requested: Record<string, boolean>,
  settings: Record<string, unknown>,
): Flag[] {
  const ignored = Object.keys(requested).filter(
    (k) => requested[k] === false && settings[k] === true,
  );
  return ignored.length
    ? [
        {
          id: 'settings-ignored',
          level: 'problem',
          ...CHECK_COPY['settings-ignored'],
          title: `${CHECK_COPY['settings-ignored'].title} (${ignored.join(', ')})`,
        },
      ]
    : [];
}

export interface PassageLike {
  wordsInScript: number;
  wordsFound: number;
  garbageFrac: number;
  vowelConfMean: number;
  vowelTokens: number;
  snrDb: number | null;
}

/// Flags of a read passage: the audio checks plus how well the reading matched the script.
export function assessPassage(p: PassageLike, checks: CheckReport): Flag[] {
  const flags = findingsToFlags(checks.findings);
  const L = PASSAGE_LIMITS;
  if (p.wordsFound / p.wordsInScript < L.minWordsFoundFrac) {
    flags.push({
      id: 'incomplete-read',
      level: 'problem',
      title: `We found only ${p.wordsFound} of the ${p.wordsInScript} words of the passage.`,
      fix: 'Read the whole passage once, at a steady pace, starting after a moment of silence.',
      effect: 'Fewer vowels mean a wider uncertainty on the resonance scale.',
    });
  }
  if (p.garbageFrac > L.maxGarbageFrac) {
    flags.push({
      id: 'unmatched-speech',
      level: 'problem',
      title: 'Much of the recording did not match the passage text.',
      fix: 'Read the text exactly as written; stumbles are fine, but extra talking is not.',
      effect:
        'Sounds that do not match the text are not used, which widens the uncertainty.',
    });
  }
  if (p.vowelTokens < L.minVowelTokens) {
    flags.push({
      id: 'few-vowels',
      level: 'problem',
      title: `Only ${p.vowelTokens} vowel sounds were long enough to measure.`,
      fix: 'Read the whole passage.',
      effect: 'The resonance scale rests on few sounds and is less certain.',
    });
  }
  if (p.vowelConfMean < L.minVowelConf) {
    flags.push({
      id: 'unsure-alignment',
      level: 'problem',
      title: 'We were unsure where the vowels are in the recording.',
      fix: 'Record in a quieter place, closer to the microphone.',
      effect:
        'Vowels measured in the wrong place give a less certain resonance scale.',
    });
  }
  return flags;
}
