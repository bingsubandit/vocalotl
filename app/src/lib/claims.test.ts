import { describe, expect, it } from 'vitest';
import { claimsFor, comparableDay, otherSetupIds } from './claims';
import { mkSession } from './testkit';
import type { Session } from './storage';

const S = (id: string, d: string, o = {}, rate = 16000): Session => {
  const s = mkSession(id, `${d}T12:00:00Z`, o);
  s.device = { ...s.device, sampleRate: rate };
  return s;
};
const tight = (f0: number) => ({ f0MedianHz: f0, f0MedianCi: [f0 * 0.99, f0 * 1.01] as [number, number] });

describe('claims', () => {
  const a = S('a', '2026-01-01', { ...tight(168), scale: 0.94, scaleCi: [0.9, 0.98] });
  it('a rise below 3.8 st is no clear change, with the numbers', () => {
    const c = claimsFor(a, S('b', '2026-02-01', { ...tight(193), scale: 0.99, scaleCi: [0.95, 1.03] }));
    expect(c.comparable).toBe(true);
    expect(c.pitch).toMatchObject({ verdict: 'none', words: 'no clear change', nums: '168 → 193 Hz · +2.4 st' });
    expect(c.scale.verdict).toBe('none');
    expect(c.scale.nums).toBe('0.94 → 0.99 · +5%');
  });
  it('a larger rise or drop is clear', () => {
    const up = claimsFor(S('a', '2026-01-01', tight(150)), S('b', '2026-02-01', tight(193)));
    expect(up.pitch).toMatchObject({ verdict: 'up', words: 'clear rise', nums: '150 → 193 Hz · +4.4 st' });
    const down = claimsFor(S('a', '2026-01-01', tight(245)), S("b", "2026-02-01", tight(190)));
    expect(down.pitch.verdict).toBe('down');
    expect(down.pitch.words).toBe('clear drop');
    expect(claimsFor(a, S('c', '2026-02-01', { scale: 1.2, scaleCi: [1.18, 1.22] })).scale.verdict).toBe('up');
  });
  it('a different setup is not compared, whatever the size', () => {
    const c = claimsFor(S('a', '2026-01-01', tight(150)), S('b', '2026-02-01', tight(250), 48000));
    expect(c.comparable).toBe(false);
  });
  it('a session without pitch is "not measured" for pitch only', () => {
    const c = claimsFor(a, S('b', '2026-02-01', { f0MedianHz: NaN, f0MedianCi: null }));
    expect(c.pitch.verdict).toBe('missing');
    expect(c.pitch.words).toBe('not measured');
    expect(c.scale.verdict).not.toBe('missing');
  });
});

describe('other setups', () => {
  const l = [S('a', '2026-01-01', {}, 48000), S('b', '2026-01-10'), S('c', '2026-01-20')];
  it('marks the sessions that cannot be compared with the latest, and names the first one that can', () => {
    expect([...otherSetupIds(l)]).toEqual(['a']);
    expect(comparableDay(l)).toMatch(/10/);
    expect(comparableDay([l[0], l[2]])).toBeNull();
    expect(otherSetupIds([l[0]]).size).toBe(0);
  });
});
