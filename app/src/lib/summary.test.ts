import { describe, expect, it } from 'vitest';
import { summarize } from './summary';
import type { Session } from './storage';

const s = (day: number, scale: number, w = 0.02): Session =>
  ({
    id: String(day),
    createdAt: new Date(2026, 11, day).toISOString(),
    source: 'file',
    device: { userAgent: '', sampleRate: 16000 },
    appVersion: 't',
    result: {
      cues: { scale, scaleCi: [scale - w, scale + w] },
    },
  }) as unknown as Session;

describe('summarize', () => {
  it('is null without sessions', () => {
    expect(summarize([])).toBeNull();
  });
  it('one session: no change claim', () => {
    const r = summarize([s(1, 1)])!;
    expect(r.change).toBeNull();
    expect(r.points).toHaveLength(1);
  });
  it('compares the newest with the oldest and orders points oldest first', () => {
    const r = summarize([s(9, 1.15), s(5, 1.08), s(1, 1.0)])!;
    expect(r.latest.id).toBe('9');
    expect(r.first.id).toBe('1');
    expect(r.change!.reliable).toBe(true);
    expect(r.points.map((p) => p.v)).toEqual([1.0, 1.08, 1.15]);
  });
  it('a small change is not reliable', () => {
    expect(summarize([s(9, 1.03), s(1, 1.0)])!.change!.reliable).toBe(false);
  });
  it('a large change between two different microphones is not comparable and makes no claim', () => {
    const mic = (day: number, scale: number, id: string) =>
      ({
        ...s(day, scale),
        source: 'microphone',
        device: { userAgent: 'u', settings: { deviceId: id }, sampleRate: 48000 },
      }) as unknown as Session;
    const r = summarize([mic(9, 1.3, 'b'), mic(1, 1.0, 'a')])!;
    expect(r.change!.comparable).toBe(false);
    expect(r.change!.reliable).toBe(false);
    expect(summarize([mic(9, 1.3, 'a'), mic(1, 1.0, 'a')])!.change!.reliable).toBe(true);
  });
  it('compares with the first earlier session of the same text, not the first overall', () => {
    const t = (day: number, scale: number, passage?: 'bakery') =>
      ({ ...s(day, scale), ...(passage ? { passage } : {}) }) as unknown as Session;
    const r = summarize([t(9, 1.3), t(5, 1.2), t(3, 1.0, 'bakery'), t(1, 1.0)])!;
    expect(r.first.id).toBe('1');
    const r2 = summarize([t(9, 1.3), t(5, 1.2), t(1, 1.0, 'bakery')])!;
    expect(r2.first.id).toBe('5');
    expect(r2.change!.comparable).toBe(true);
    const r3 = summarize([t(9, 1.3), t(1, 1.0, 'bakery')])!;
    expect(r3.change!.why).toBe('text');
  });
});
