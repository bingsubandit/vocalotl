// Test helper: a stored session with chosen numbers.
import type { Cues } from './analysis';
import type { Session } from './storage';

export function mkSession(
  id: string,
  iso: string,
  o: Partial<Cues> & {
    methodVersion?: number;
    scaleCriterion?: string;
    bytes?: number;
  } = {},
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
    methodVersion: o.methodVersion,
    scaleCriterion: o.scaleCriterion,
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
    },
  };
}
