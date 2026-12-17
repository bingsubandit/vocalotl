// What Home says about a list of sessions (newest first): the latest, the first (baseline), the change in resonance
// since the first session, and the points for the sparkline. Pure.
import type { Session } from './storage';
import { reliableChange, SDC_SCALE_REL, setupOf, type Change } from './change';

export interface HomeSummary {
  latest: Session;
  first: Session;
  /** Change in resonance from the first to the latest session; null with fewer than two sessions. */
  change: Change | null;
  points: { t: number; v: number; lo: number; hi: number }[];
}

export function summarize(sessionsNewestFirst: Session[]): HomeSummary | null {
  if (!sessionsNewestFirst.length) return null;
  const latest = sessionsNewestFirst[0];
  const first = sessionsNewestFirst[sessionsNewestFirst.length - 1];
  const rd = (s: Session) => ({
    value: s.result.cues.scale,
    ci: s.result.cues.scaleCi,
    setup: setupOf(s),
  });
  return {
    latest,
    first,
    change:
      sessionsNewestFirst.length < 2
        ? null
        : reliableChange(rd(first), rd(latest), SDC_SCALE_REL),
    points: [...sessionsNewestFirst].reverse().map((s) => ({
      t: Date.parse(s.createdAt),
      v: s.result.cues.scale,
      lo: s.result.cues.scaleCi[0],
      hi: s.result.cues.scaleCi[1],
    })),
  };
}
