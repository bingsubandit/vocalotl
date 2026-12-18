// What Home says about a list of sessions (newest first): the latest, the oldest session of the latest one's text (baseline), the change in resonance
// since the first session, and the points for the sparkline. Pure.
import type { Session } from './storage';
import { passageOf } from './passages';
import { reliableChange, SDC_SCALE_REL, setupOf, type Change } from './change';

export interface HomeSummary {
  latest: Session;
  first: Session;
  /** Change in resonance from the first to the latest session; null with fewer than two sessions. */
  change: Change | null;
  points: { t: number; v: number; lo: number; hi: number }[];
}

/// The session the latest one is compared with, by the rule Progress uses: the oldest session of the latest one's text (a
/// session without a text is Rainbow); when the latest is the only one of its text, the oldest session on the same microphone
/// (another text), else the oldest, so the card says why: text or mic.
export function comparableFirst(newestFirst: Session[]): Session {
  const latest = newestFirst[0];
  const earlier = newestFirst.slice(1).reverse();
  const mic = (s: Session) => setupOf(s).split('|').slice(1).join('|');
  return (
    earlier.find((s) => passageOf(s) === passageOf(latest)) ??
    earlier.find((s) => mic(s) === mic(latest)) ??
    earlier[0] ??
    latest
  );
}

export function summarize(sessionsNewestFirst: Session[]): HomeSummary | null {
  if (!sessionsNewestFirst.length) return null;
  const latest = sessionsNewestFirst[0];
  const first = comparableFirst(sessionsNewestFirst);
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
