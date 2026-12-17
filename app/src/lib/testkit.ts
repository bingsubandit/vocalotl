// Test helper: a stored session with chosen numbers.
import type { Cues } from './analysis';
import { METHOD_VERSION } from './method';
import { voiceMeasures, type VoiceMeasures } from './voice';
import type { Session } from './storage';

/// Weight and CPPS of a take that measured them well (counts like the Rainbow Passage fixture).
export function mkVoice(): VoiceMeasures {
  return voiceMeasures(
    {
      f0: { median_hz: 200, n_voiced: 2500 } as never,
      weight: {
        h1h2_star_db: 6,
        h2h4_star_db: 6,
        h1a3_star_db: 20,
        n_frames_corrected: 456,
        n_frames_h2h4_star: 456,
        n_frames_h1a3_star: 456,
        n_frames: 456,
        n_tokens: 34,
        formant_ceiling_hz: 5000,
        correction: 'iseli-alwan-2007-z',
        cpps_praat_vowels_db: 15,
        cpps_praat_all_db: 8,
        cpps_praat_vowels_frames: 4255,
        cpps_praat_all_frames: 21998,
        cpps_praat_fit: 'robust',
      },
    },
    [],
  );
}

export function mkSession(
  id: string,
  iso: string,
  o: Partial<Cues> & { bytes?: number } = {},
): Session {
  const cues: Cues = {
    f0MedianHz: 200,
    f0MedianCi: [195, 206],
    f0P90Hz: 260,
    f0SdSt: 3,
    f0VoicedSeconds: 25,
    scale: 1.0,
    scaleCi: [0.98, 1.02],
    ceilingHz: 5000,
    vowelTokens: 50,
    ...o,
  };
  return {
    id,
    createdAt: iso,
    source: 'file',
    device: { userAgent: 'test', sampleRate: 16000 },
    appVersion: '0.1.0',
    methodVersion: METHOD_VERSION,
    audio: o.bytes
      ? { rate: 16000, samples: o.bytes / 2, bytes: o.bytes }
      : undefined,
    result: {
      cues,
      passage: {
        durationS: 60,
        wordsInScript: 100,
        wordsFound: 100,
        garbageFrac: 0,
        creakFrac: 0,
        vowelConfMean: 0.9,
        vowelIntervals: 60,
        vowelTokens: 50,
        snrDb: 30,
        clipFrac: 0,
      },
      checks: { findings: [] } as never,
      flags: [],
      voice: mkVoice(),
    },
  };
}
