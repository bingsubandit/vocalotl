// Weight (H1*-H2*, H2*-H4*, H1*-A3*) and CPPS as the app stores them (plan M1b). Store only: nothing here is shown.
//
// Every reading is "measured" in the plan's sense (a number with units, conditions, a usable count and a stated limit). None is
// "interpreted" (no listener evidence links them to what people hear: docs/research/voice-quality.md section 2) or "actionable"
// (no evidence yet that they respond reliably to the intended change). A reading that cannot stand on its frames is stored
// without a value and with the reason, so nothing downstream can draw a number from it.
import type { AnalysisJson } from './dsp';
import type { Flag } from './quality';

/** Name of what produced the numbers, saved with every result (the dsp crate's own names). */
export const WEIGHT_METHOD = 'harmonics-iseli-alwan-2007-z';
/** CPPS as Praat 6.4 `PowerCepstrogram: Get CPPS` with default settings (crates/dsp/src/cpps.rs); the trend fit is stored with it. */
export const CPPS_METHOD = 'praat-6.4-compatible';

/// PROVISIONAL limits (hand-picked, like PASSAGE_LIMITS; to be derived from the same-device repeat data before any claim).
export const VOICE_LIMITS = {
  /// Voiced vowel frames (10 ms apart) a weight reading needs: 1.5 s. The Rainbow Passage fixture gives 456.
  minWeightFrames: 150,
  /// CPPS frames (2 ms apart) a CPPS reading needs: 2 s. The fixture gives 4255 inside vowels and 21998 in all.
  minCppsFrames: 1000,
  provisional: true,
} as const;

/// Worst |error| (dB) of the corrected H1-H2 against the synthetic source with the crate's tracked formants, by F0 band
/// (crates/dsp/README.md "Weight measures": 100 Hz 0.71, 150 4.1, 200 5.0, 250 9.9, 300 8.2). A stated limit of the formant
/// tracker on synthetic vowels, not an interval of this reading; there is no real-speech reference yet.
export const WEIGHT_TRACKER_LIMIT: { maxF0Hz: number; worstAbsErrorDb: number }[] =
  [
    { maxF0Hz: 100, worstAbsErrorDb: 0.71 },
    { maxF0Hz: 150, worstAbsErrorDb: 4.1 },
    { maxF0Hz: 200, worstAbsErrorDb: 5.0 },
    { maxF0Hz: 250, worstAbsErrorDb: 9.9 },
    { maxF0Hz: Infinity, worstAbsErrorDb: 9.9 },
  ];

export type SuppressedReason =
  /** The dsp could not compute it (no formants tracked, no voiced vowel frames, recording too short for CPPS). */
  | 'not-computed'
  /** Fewer usable frames than the limit. */
  | 'too-few-frames'
  /** No pitch was tracked, so the harmonics cannot be placed. */
  | 'no-pitch';

/// What to tell the person later (no UI exists yet): a retry hint per reason, in plain language.
export const RETRY_HINT: Record<SuppressedReason, string> = {
  'not-computed':
    'Read the whole passage again in a quiet room, steadily and at your usual volume.',
  'too-few-frames':
    'Read the whole passage again, without skipping words, so more of your voiced sound can be measured.',
  'no-pitch':
    'Read the passage again in your usual voice; whispering or very low volume cannot be measured.',
};

export interface Reading {
  /** The measure; null when suppressed. */
  value: number | null;
  unit: 'dB';
  /** Frames behind the value (usable count); 10 ms apart for weight, 2 ms apart for CPPS. */
  usable: number;
  /** All the plan's tiers a reading can reach so far: stored as measured only. */
  tier: 'measured';
  /** Set exactly when `value` is null. */
  suppressed: SuppressedReason | null;
}

export interface VoiceMeasures {
  weight: {
    h1h2Star: Reading;
    h2h4Star: Reading;
    h1a3Star: Reading;
    method: string;
    /** Formant ceiling (Hz) the correction used. */
    formantCeilingHz: number | null;
    tokens: number;
    /** Voiced vowel frames measured (before the correction needed formants). */
    frames: number;
    /** Stated limit: worst synthetic error of the corrected H1-H2 at this pitch, from the formant tracker (dB); null without pitch. */
    trackerWorstErrorDb: number | null;
  };
  cpps: {
    /** Frames centred in the vowel intervals. */
    vowels: Reading;
    /** The whole recording (Praat's number; pauses and room noise count). */
    all: Reading;
    method: string;
    /** "robust" (Praat's fast Robust), "robust_slow" or "least_squares"; null when it was not computed. */
    fit: string | null;
  };
  /** Conditions the reading was made in. Same pitch, level, vowels and device are needed before two readings are compared. */
  conditions: {
    /** Median F0 (Hz) of the voiced frames the harmonics were placed on. */
    f0MedianHz: number | null;
    /** Ids of the passage flags at level 'problem' (too quiet, clipped, noisy, incomplete read): lowers trust in every reading. */
    problemFlags: string[];
  };
}

const fin = (x: number | null | undefined): x is number =>
  typeof x === 'number' && Number.isFinite(x);

function reading(
  value: number | null | undefined,
  usable: number,
  min: number,
  noPitch: boolean,
): Reading {
  const reason: SuppressedReason | null = !fin(value)
    ? 'not-computed'
    : noPitch
      ? 'no-pitch'
      : usable < min
        ? 'too-few-frames'
        : null;
  return {
    value: reason === null ? (value as number) : null,
    unit: 'dB',
    usable,
    tier: 'measured',
    suppressed: reason,
  };
}

export function trackerWorstErrorDb(f0Hz: number | null): number | null {
  return fin(f0Hz)
    ? WEIGHT_TRACKER_LIMIT.find((b) => f0Hz <= b.maxF0Hz)!.worstAbsErrorDb
    : null;
}

export function voiceMeasures(
  an: Pick<AnalysisJson, 'weight' | 'f0'>,
  flags: Pick<Flag, 'id' | 'level'>[],
): VoiceMeasures {
  const w = an.weight;
  const f0 = fin(an.f0.median_hz) && an.f0.n_voiced > 0 ? an.f0.median_hz : null;
  const noPitch = f0 === null;
  const { minWeightFrames: mw, minCppsFrames: mc } = VOICE_LIMITS;
  return {
    weight: {
      h1h2Star: reading(w.h1h2_star_db, w.n_frames_corrected, mw, noPitch),
      h2h4Star: reading(w.h2h4_star_db, w.n_frames_h2h4_star, mw, noPitch),
      h1a3Star: reading(w.h1a3_star_db, w.n_frames_h1a3_star, mw, noPitch),
      method: `${WEIGHT_METHOD}`,
      formantCeilingHz: fin(w.formant_ceiling_hz) ? w.formant_ceiling_hz : null,
      tokens: w.n_tokens,
      frames: w.n_frames,
      trackerWorstErrorDb: trackerWorstErrorDb(f0),
    },
    cpps: {
      vowels: reading(w.cpps_praat_vowels_db, w.cpps_praat_vowels_frames, mc, false),
      all: reading(w.cpps_praat_all_db, w.cpps_praat_all_frames, mc, false),
      method: CPPS_METHOD,
      fit: w.cpps_praat_fit,
    },
    conditions: {
      f0MedianHz: f0,
      problemFlags: flags.filter((f) => f.level === 'problem').map((f) => f.id),
    },
  };
}
