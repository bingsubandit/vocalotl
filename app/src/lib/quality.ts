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

/// Least uncensored voiced time (s) for a pitch number: the minimum of the voice check (crates/dsp/src/checks.rs MIN_VOICE_S) and of the corpus tables.
export const MIN_F0_VOICED_S = 2;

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
  /// Creaky share of the voiced frames from which a note is shown (information only). Same status as the others.
  creakNoteFrac: 0.05,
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
    title: 'Too quiet.',
    fix: 'Move the microphone closer (a hand span) and speak at your normal volume.',
    effect:
      'Quiet audio sinks into noise and makes the resonance measure less accurate.',
  },
  clipping: {
    title: 'Distorted: the loudest parts hit the limit.',
    fix: 'Move the microphone farther away or lower the input volume.',
    effect: 'Clipping changes the sound and biases the resonance measure.',
  },
  noise: {
    title: 'Too noisy.',
    fix: 'Find a quieter room and hold the microphone closer.',
    effect: 'Noise makes pitch and resonance less certain.',
  },
  gate: {
    title:
      'Silences are empty: a noise gate or suppressor is cutting the sound.',
    fix: 'Turn off noise suppression or voice isolation (iPhone: Control Center, Mic Mode, Standard), or use another microphone.',
    effect:
      'A gate clips quiet starts and ends of sounds; resonance may be off.',
  },
  hum: {
    title: "There's a hum in the background.",
    fix: 'Unplug a nearby charger or move away from it.',
    effect:
      'A steady hum can be mistaken for a very low voice. The hum was taken out of your pitch measurement, but a quieter room is still better.',
  },
  'agc-release': {
    title: 'The microphone raises its volume in pauses.',
    fix: 'Turn off automatic gain in your system settings, or use another microphone.',
    effect:
      'Gain changes mostly matter for weight measures; pitch and resonance are only mildly affected.',
  },
  'nr-hangover': {
    title: 'Background sound fades after you speak: noise suppression is on.',
    fix: 'Turn off noise suppression or voice isolation (iPhone: Mic Mode, Standard), or use another microphone.',
    effect: 'Suppression reshapes the spectrum; resonance may be off.',
  },
  bandlimit: {
    title: 'This microphone cuts off high sounds.',
    fix: 'Use the built-in or a wired microphone, not a Bluetooth headset.',
    effect:
      'Missing highs mostly harm weight and /s/ measures; the effect on resonance is not known yet.',
  },
  'voice-isolation': {
    title: 'Voice Isolation is on and changes the sound.',
    fix: 'Control Center, Mic Mode, Standard; then record again.',
    effect:
      'The filter removes parts of the sound; do not trust readings from this recording.',
  },
  'settings-ignored': {
    title: 'The browser kept its sound processing on.',
    fix: 'Try another browser or microphone.',
    effect: 'Processed audio can change both pitch tracking and resonance.',
  },
};

export const INCONCLUSIVE_COPY: Record<string, string> = {
  voice: 'Not enough voice for every check.',
  pause: 'No quiet stretch of 0.6 s, so the noise checks were skipped.',
  'agc-release': 'No pause after your voice, so the gain check was skipped.',
  bandlimit: 'The band-limit check could not run.',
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
  creakFrac?: number;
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
      title: `Only ${p.wordsFound} of ${p.wordsInScript} passage words found.`,
      fix: 'Read the whole passage at a steady pace.',
      effect: 'Fewer vowels mean a wider uncertainty on the resonance scale.',
    });
  }
  if (p.garbageFrac > L.maxGarbageFrac) {
    flags.push({
      id: 'unmatched-speech',
      level: 'problem',
      title: 'Much of the recording did not match the text.',
      fix: 'Read the text as written, without extra talking.',
      effect:
        'Sounds that do not match the text are not used, which widens the uncertainty.',
    });
  }
  if (p.vowelTokens < L.minVowelTokens) {
    flags.push({
      id: 'few-vowels',
      level: 'problem',
      title: `Only ${p.vowelTokens} vowel sounds long enough to measure.`,
      fix: 'Read the whole passage.',
      effect: 'The resonance scale rests on few sounds and is less certain.',
    });
  }
  if ((p.creakFrac ?? 0) >= L.creakNoteFrac) {
    flags.push({
      id: 'creaky',
      level: 'note',
      title: 'Some of your reading was creaky; it was left out of your pitch.',
      fix: '',
      effect: '',
    });
  }
  if (p.vowelConfMean < L.minVowelConf) {
    flags.push({
      id: 'unsure-alignment',
      level: 'problem',
      title: 'Vowels were hard to locate.',
      fix: 'Record somewhere quieter, closer to the microphone.',
      effect:
        'Vowels measured in the wrong place give a less certain resonance scale.',
    });
  }
  return flags;
}
