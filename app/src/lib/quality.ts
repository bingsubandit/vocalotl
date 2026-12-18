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
    title: 'The recording is too quiet.',
    fix: 'Move the microphone closer, about a hand’s width from your mouth. Speak at your normal volume.',
    effect:
      'Quiet sound is harder to tell from background noise, so the resonance is less accurate.',
  },
  clipping: {
    title: 'The recording is too loud, so the loudest parts are cut off.',
    fix: 'Move the microphone farther away or lower the input volume.',
    effect: 'Cut-off sound changes the result, and the resonance will be off.',
  },
  'voice-held': {
    title: 'No voice was heard.',
    fix: 'Say “aaah” steadily while the bar fills.',
    effect: 'Without a voice, the level and noise checks cannot be trusted.',
  },
  noise: {
    title: 'There is too much background noise.',
    fix: 'Find a quieter room and hold the microphone closer.',
    effect: 'Background noise makes pitch and resonance less accurate.',
  },
  gate: {
    title:
      'Quiet moments are completely silent. Your microphone or device is cutting out quiet sound.',
    fix: 'Turn off noise reduction or Voice Isolation. On iPhone: open Control Center, tap Mic Mode, choose Standard. Or use another microphone.',
    effect:
      'The start and end of words may be cut off, so the resonance may be off.',
  },
  hum: {
    title: 'There is a steady hum in the background.',
    fix: 'Unplug nearby chargers or move away from them.',
    effect:
      'A hum can be mistaken for a very low voice. We removed it from your pitch, but a quieter room still gives a better result.',
  },
  'agc-release': {
    title: 'The microphone gets louder during pauses.',
    fix: 'Turn off automatic volume (also called auto gain) in your device settings, or use another microphone.',
    effect:
      'This mostly affects voice weight (how heavy or light a voice sounds), which this app does not measure. It slightly affects pitch and resonance.',
  },
  'nr-hangover': {
    title: 'Background sound fades out after you speak. Noise reduction is on.',
    fix: 'Turn off noise reduction or Voice Isolation. On iPhone: open Control Center, tap Mic Mode, choose Standard. Or use another microphone.',
    effect: 'Noise reduction changes your voice, so the resonance may be off.',
  },
  bandlimit: {
    title: 'This microphone does not pick up high sounds.',
    fix: 'Use the built-in microphone or a wired one. Do not use a Bluetooth headset.',
    effect:
      'Missing high sounds mostly affect voice weight and “s” sounds. We do not know yet how much they affect resonance.',
  },
  'voice-isolation': {
    title: 'Voice Isolation is on. It changes your voice.',
    fix: 'Open Control Center, tap Mic Mode, choose Standard. Then make a new recording.',
    effect:
      'The filter removes parts of your voice. Do not rely on the numbers from this recording.',
  },
  'settings-ignored': {
    title: 'The browser did not turn off its sound processing.',
    fix: 'Try another browser or microphone.',
    effect: 'Processed sound can change your pitch and resonance results.',
  },
};

export const INCONCLUSIVE_COPY: Record<string, string> = {
  voice: 'There was not enough speech for every check.',
  pause:
    'There was no quiet pause of at least 0.6 seconds, so the noise checks were skipped.',
  'agc-release':
    'There was no pause after you spoke, so the volume check was skipped.',
  bandlimit: 'The check for missing high sounds could not run.',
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

/// The words and garbage limits alone: whether a reading matches this text (used to tell which text a file is of).
export function passesGate(p: { wordsFound: number; wordsInScript: number; garbageFrac: number }): boolean {
  return (
    p.wordsFound / p.wordsInScript >= PASSAGE_LIMITS.minWordsFoundFrac &&
    p.garbageFrac <= PASSAGE_LIMITS.maxGarbageFrac
  );
}

/// Flags of a read passage: the audio checks plus how well the reading matched the script.
export function assessPassage(p: PassageLike, checks: CheckReport): Flag[] {
  const flags = findingsToFlags(checks.findings);
  const L = PASSAGE_LIMITS;
  if (p.wordsFound / p.wordsInScript < L.minWordsFoundFrac) {
    flags.push({
      id: 'incomplete-read',
      level: 'problem',
      title: `Only ${p.wordsFound} of ${p.wordsInScript} words from the passage were found.`,
      fix: 'Read the whole passage at a steady pace.',
      effect: 'With fewer words, the resonance number is less exact.',
    });
  }
  if (p.garbageFrac > L.maxGarbageFrac) {
    flags.push({
      id: 'unmatched-speech',
      level: 'problem',
      title: 'Much of the recording did not match the passage.',
      fix: 'Read the passage as written. Do not add extra words.',
      effect:
        'Sounds that do not match the passage are not used, so the result is less exact.',
    });
  }
  if (p.vowelTokens < L.minVowelTokens) {
    flags.push({
      id: 'few-vowels',
      level: 'problem',
      title: `Only ${p.vowelTokens} sounds were long enough to measure.`,
      fix: 'Read the whole passage.',
      effect:
        'The resonance number uses only a few sounds, so it is less exact.',
    });
  }
  if ((p.creakFrac ?? 0) >= L.creakNoteFrac) {
    flags.push({
      id: 'creaky',
      level: 'note',
      title:
        'Part of your reading had creaky voice. We left it out of the pitch.',
      fix: '',
      effect: '',
    });
  }
  if (p.vowelConfMean < L.minVowelConf) {
    flags.push({
      id: 'unsure-alignment',
      level: 'problem',
      title: 'The app could not find some sounds in your recording.',
      fix: 'Record in a quieter place, closer to the microphone.',
      effect:
        'If the sounds are found in the wrong place, the resonance number is less exact.',
    });
  }
  return flags;
}
