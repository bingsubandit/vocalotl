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
  it('different effective methods: no verdict, flagged', () => {
    const fuse = {
      ...s(9, 1.3),
      methodVersion: 2,
      scaleCriterion: 'fuse',
    } as Session;
    const m1 = { ...s(1, 1.0), methodVersion: 1 } as Session;
    const r = summarize([fuse, m1])!;
    expect(r.methodDiffers).toBe(true);
    expect(r.change!.reliable).toBe(false);
    const fb = { ...fuse, scaleCriterion: 'm0avg' } as Session;
    const same = summarize([fb, m1])!;
    expect(same.methodDiffers).toBe(false);
    expect(same.change!.reliable).toBe(true);
  });
});
