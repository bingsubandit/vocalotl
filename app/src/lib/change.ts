// Reliable-change rule (design spec, Progress): a change between two sessions is reported only when it exceeds both
//   (a) 1.96 * sqrt(se1^2 + se2^2), the noise of the two readings themselves, and
//   (b) the method's cross-session smallest detectable change (SDC).
// Pure and shared: Home uses it for the change since the first session, the Progress charts (step 4) for the trend sentence.

/** z for a 95% interval. */
export const Z95 = 1.96;

/// MUST CHANGE with the M3b method switch: this is the value for the method the app runs today (m0avg). When the
/// fused method ships, replace it with that method's cross-session SDC (4.27% for fuse on dev, bench/PREREGISTRATION_v3.md
/// line 22, until the scored value exists).
/// Cross-session SDC of the resonance scale for the method the app runs (m0avg, vowel-formant ratio averaged), as a
/// relative change: 5.65% (bench/PREREGISTRATION_v3.md line 22, real dev set, two sessions of the same speaker;
/// bench/DEV_M3B.md for the run). It is replaced by the scored method's value when that method ships.
export const SDC_SCALE_REL = 0.0565;

/// Pitch has no cross-session SDC yet (none was measured in bench/), so the app reports no reliable pitch change.
export const SDC_F0_REL: number | null = null;

export interface Reading {
  /** The estimate (a ratio-type quantity: scale, or F0 in Hz). */
  value: number;
  /** Its 95% range [lo, hi], or null when none was computed. */
  ci: [number, number] | null;
}

export interface Change {
  /** Natural-log ratio later/earlier. */
  logRatio: number;
  /** Relative change, later/earlier - 1. */
  rel: number;
  /** The threshold on the log scale: max(1.96 sqrt(se1^2 + se2^2), SDC). */
  threshold: number;
  reliable: boolean;
}

/// Standard error on the log scale from a 95% range: the range spans 2 * 1.96 se.
export function logSe(r: Reading): number {
  if (!r.ci) return NaN;
  const [lo, hi] = r.ci;
  if (!(lo > 0) || !(hi >= lo)) return NaN;
  return (Math.log(hi) - Math.log(lo)) / (2 * Z95);
}

/// The rule as one function. Work is on the log scale because the scale and F0 are ratio quantities; `sdcRel` is the
/// relative SDC (0.0565 = 5.65%). A reading without a range, or an SDC that is null, never gives a reliable change.
export function reliableChange(
  earlier: Reading,
  later: Reading,
  sdcRel: number | null,
): Change | null {
  if (!(earlier.value > 0) || !(later.value > 0)) return null;
  const logRatio = Math.log(later.value / earlier.value);
  const noise = Z95 * Math.hypot(logSe(earlier), logSe(later));
  const sdc = sdcRel === null ? NaN : Math.log1p(sdcRel);
  const threshold = Math.max(noise, sdc);
  return {
    logRatio,
    rel: Math.expm1(logRatio),
    threshold,
    // NaN thresholds (missing range or SDC) make the comparison false: no claim.
    reliable: Math.abs(logRatio) > threshold,
  };
}

/// Direction word for a reliable change.
export function direction(c: Change): 'up' | 'down' | 'none' {
  if (!c.reliable) return 'none';
  return c.logRatio > 0 ? 'up' : 'down';
}
