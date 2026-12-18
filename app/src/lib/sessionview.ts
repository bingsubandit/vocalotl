// What a session's details page says about one session and about two sessions. Pure.
import type { AnalysisResult } from './analysis';
import type { Bands } from './bands';
import { reliableChange, SDC_F0_REL, SDC_SCALE_REL, setupOf, type Change } from './change';
import { semitones } from './progress';
import type { Session } from './storage';

/** A real minus sign, so negative numbers read as numbers. */
export const signed = (v: number, digits = 0) => {
  const r = Number(v.toFixed(digits));
  return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(digits)}`;
};

export interface Tile {
  id: string;
  label: string;
  /** ok: passed; warn: a problem or a note; skip: the check could not run on this recording. */
  status: 'ok' | 'warn' | 'skip';
  value: string;
}

/// The eight recording checks as tiles. They come from the stored check report and the passage statistics; a finding the
/// report lacks (older sessions, a recording too short) is "not checked", never "fine".
///
/// `noiseChecked` is false for a microphone session whose sound check was skipped (no `sessionCheck` is stored): the noise
/// tile then shows the same "not checked" state as a check that could not run.
export function checkTiles(r: AnalysisResult, noiseChecked = true): Tile[] {
  const c = r.checks;
  const fs = c?.findings ?? [];
  const st = (id: string) => fs.find((f) => f.id === id)?.status;
  const tile = (
    id: string,
    label: string,
    status: 'pass' | 'suspect' | 'inconclusive' | undefined,
    ok: string,
    bad: string,
  ): Tile =>
    status === 'pass'
      ? { id, label, status: 'ok', value: ok }
      : status === 'suspect'
        ? { id, label, status: 'warn', value: bad }
        : { id, label, status: 'skip', value: 'not checked' };
  // the suppressor finding is reported only when it fires, so the gate check decides "fine"
  const gateStatus =
    st('gate') === 'suspect' || st('nr-hangover') === 'suspect'
      ? 'suspect'
      : st('gate');
  const level = fs.find((f) => f.id === 'level');
  const creak = r.passage?.creakFrac ?? 0;
  const creaky = r.flags.some((f) => f.id === 'creaky');
  return [
    tile(
      'level',
      'Volume',
      st('level'),
      `${signed(level?.value ?? c?.peak_db ?? 0)} dB`,
      `${signed(level?.value ?? c?.peak_db ?? 0)} dB, too quiet`,
    ),
    tile(
      'clipping',
      'Too loud',
      st('clipping'),
      c?.clip_frac ? `${(c.clip_frac * 100).toFixed(2)}%` : 'none',
      `${((c?.clip_frac ?? 0) * 100).toFixed(1)}%`,
    ),
    tile(
      'noise',
      'Background noise',
      noiseChecked ? st('noise') : undefined,
      `Voice ${Math.round(c?.snr_db ?? 0)} dB louder than noise`,
      `Voice ${Math.round(c?.snr_db ?? 0)} dB louder than noise`,
    ),
    tile('gate', 'Quiet sound cut off', gateStatus, 'off', 'on'),
    tile('agc', 'Automatic volume', st('agc-release'), 'off', 'on'),
    tile('band', 'High sounds', st('bandlimit'), 'present', 'missing'),
    tile(
      'isolation',
      'Voice Isolation',
      // the detector only reports when it finds the signature; it ran whenever the band check could
      st('voice-isolation') ??
        (st('bandlimit') === 'pass' || st('bandlimit') === 'suspect'
          ? 'pass'
          : undefined),
      'off',
      'on',
    ),
    {
      id: 'creaky',
      label: 'Creaky voice',
      status: creaky ? 'warn' : 'ok',
      value: creak > 0 ? `${Math.round(creak * 100)}%` : 'none',
    },
  ];
}

export type Verdict =
  'female' | 'male' | 'both' | 'above' | 'below' | 'between';

/// A descriptive position rule (not a judgement): the central 80% (10th to 90th percentile) of each reference group is
/// its "typical range". Inside both ranges (they overlap): 'both'; inside one: that group; outside both: above or
/// below both, or in the gap between the two ranges.
export function verdict(
  value: number,
  female: Bands | null,
  male: Bands | null,
): Verdict | null {
  if (!Number.isFinite(value) || !female || !male) return null;
  const inF = value >= female.p10 && value <= female.p90;
  const inM = value >= male.p10 && value <= male.p90;
  if (inF && inM) return 'both';
  if (inF) return 'female';
  if (inM) return 'male';
  if (value > Math.max(female.p90, male.p90)) return 'above';
  if (value < Math.min(female.p10, male.p10)) return 'below';
  return 'between';
}

export interface Comparison {
  /** Pitch from `a` to `b`: the difference in semitones, null when either has no pitch. */
  pitch: { a: number; b: number; st: number; change: Change | null } | null;
  scale: { a: number; b: number; rel: number; change: Change | null };
}

/// The change from session `a` to a later session `b`. Resonance goes through the reliable-change rule (`change.ts`);
/// pitch is shown as a plain difference, with its own verdict (`pitch.change`, `SDC_F0_REL`) for when the design has a slot.
export function compare(a: Session, b: Session): Comparison {
  const ca = a.result.cues;
  const cb = b.result.cues;
  const pitchOk =
    Number.isFinite(ca.f0MedianHz) && Number.isFinite(cb.f0MedianHz);
  const change = reliableChange(
    { value: ca.scale, ci: ca.scaleCi, setup: setupOf(a) },
    { value: cb.scale, ci: cb.scaleCi, setup: setupOf(b) },
    SDC_SCALE_REL,
  );
  const pitchChange = pitchOk
    ? reliableChange(
        { value: ca.f0MedianHz, ci: ca.f0MedianCi, setup: setupOf(a) },
        { value: cb.f0MedianHz, ci: cb.f0MedianCi, setup: setupOf(b) },
        SDC_F0_REL,
      )
    : null;
  return {
    pitch: pitchOk
      ? {
          a: ca.f0MedianHz,
          b: cb.f0MedianHz,
          st: semitones(cb.f0MedianHz, ca.f0MedianHz),
          change: pitchChange,
        }
      : null,
    scale: {
      a: ca.scale,
      b: cb.scale,
      rel: (cb.scale / ca.scale - 1) * 100,
      change,
    },
  };
}
