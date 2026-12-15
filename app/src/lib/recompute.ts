// Versioning (docs/plan.md M3b, "Versioning (lead decision)"): when the app's measurement method is newer than a
// session's, the session is recomputed from its stored recording; a session without a recording keeps its old numbers
// (the charts mark the break). Pure bookkeeping around an injected analysis function, so it is testable without WASM.
import type { AnalysisResult } from './analysis';
import { METHOD_VERSION, methodOf } from './method';
import { assessPassage } from './quality';
import { STORE_RATE, fromInt16 } from './pcm';
import { loadAudio, saveSession, type Session } from './storage';

export interface Outdated {
  /** Sessions on an older method that still have a recording. */
  recomputable: Session[];
  /** Sessions on an older method with no recording: they keep their numbers. */
  stuck: Session[];
}

export function outdated(
  sessions: Session[],
  current = METHOD_VERSION,
): Outdated {
  const old = sessions.filter((s) => methodOf(s) < current);
  return {
    recomputable: old.filter((s) => s.audio),
    stuck: old.filter((s) => !s.audio),
  };
}

/// The new numbers, with the old session's recording checks. The stored audio is already 16 kHz mono, so a fresh
/// check of it would not see the original device's band limit or clipping; the checks of the live recording stay.
export function mergeRecompute(
  old: AnalysisResult,
  fresh: AnalysisResult,
): AnalysisResult {
  const passage = { ...fresh.passage, clipFrac: old.passage.clipFrac };
  return {
    cues: fresh.cues,
    passage,
    checks: old.checks,
    flags: assessPassage(passage, old.checks),
    scaleCriterion: fresh.scaleCriterion,
  };
}

export interface RecomputeOutcome {
  done: number;
  failed: number;
  skipped: number;
}

export async function recomputeAll(
  sessions: Session[],
  analyze: (audio: Float32Array, rate: number) => Promise<AnalysisResult>,
  opts: {
    current?: number;
    onProgress?: (done: number, total: number) => void;
  } = {},
): Promise<RecomputeOutcome> {
  const current = opts.current ?? METHOD_VERSION;
  const { recomputable, stuck } = outdated(sessions, current);
  const out: RecomputeOutcome = { done: 0, failed: 0, skipped: stuck.length };
  for (const [i, s] of recomputable.entries()) {
    try {
      const rec = await loadAudio(s.id);
      if (!rec) throw new Error('no recording');
      const fresh = await analyze(fromInt16(rec.pcm), rec.rate || STORE_RATE);
      await saveSession({
        ...s,
        result: mergeRecompute(s.result, fresh),
        methodVersion: current,
        scaleCriterion: fresh.scaleCriterion,
      });
      out.done++;
    } catch (e) {
      console.warn('recompute failed for', s.id, e);
      out.failed++;
    }
    opts.onProgress?.(i + 1, recomputable.length);
  }
  return out;
}
