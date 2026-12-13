import 'fake-indexeddb/auto';
import { beforeEach, describe, expect, it } from 'vitest';
import {
  clearStored,
  exportJson,
  loadStored,
  nextIndex,
  order,
  prng,
  resetListenDb,
  saveStored,
  SCALE,
  type Item,
  type Stored,
} from './listen';

const items: Item[] = Array.from({ length: 40 }, (_, i) => ({
  id: `i${i}`,
  audio: `a${i % 30}`, // ten audio files appear twice (repeats)
}));

describe('order', () => {
  it('is deterministic for a seed and differs between seeds', () => {
    const a = order(items, 7).map((i) => i.id);
    expect(order(items, 7).map((i) => i.id)).toEqual(a);
    expect(order(items, 8).map((i) => i.id)).not.toEqual(a);
    expect([...a].sort()).toEqual(items.map((i) => i.id).sort());
  });
  it('never puts a repeat of the same audio within 5 places', () => {
    for (const seed of [1, 2, 3, 99, 12345]) {
      const o = order(items, seed);
      for (let k = 0; k < o.length; k++)
        for (let d = 1; d <= 5 && k - d >= 0; d++)
          expect(o[k - d].audio).not.toBe(o[k].audio);
    }
  });
  it('prng is in [0, 1) and repeatable', () => {
    const r = prng(1);
    const xs = [r(), r(), r()];
    expect(xs.every((x) => x >= 0 && x < 1)).toBe(true);
    const r2 = prng(1);
    expect([r2(), r2(), r2()]).toEqual(xs);
  });
});

describe('scale and export', () => {
  it('has seven answers from -3 (masculine) to +3 (feminine) with the midpoint 0', () => {
    expect(SCALE.map((s) => s.value)).toEqual([-3, -2, -1, 0, 1, 2, 3]);
    expect(SCALE[0].label).toMatch(/masculine/i);
    expect(SCALE[6].label).toMatch(/feminine/i);
  });
  it('exports item hashes, values and times, and nothing else about an item', () => {
    const s: Stored = {
      seed: 5,
      startedAt: '2026-12-13T10:00:00Z',
      ratings: {
        b: { rating: 'unsure', at: '2026-12-13T10:02:00Z' },
        a: { rating: -2, at: '2026-12-13T10:01:00Z' },
      },
    };
    const j = JSON.parse(exportJson(s, 62));
    expect(j.schema).toBe('vocalotl-listening-ratings/1');
    expect(j.seed).toBe(5);
    expect(j.total).toBe(62);
    expect(j.ratings).toEqual([
      { item: 'a', rating: -2, at: '2026-12-13T10:01:00Z' },
      { item: 'b', rating: 'unsure', at: '2026-12-13T10:02:00Z' },
    ]);
  });
});

describe('storage', () => {
  beforeEach(async () => {
    resetListenDb();
    await clearStored();
  });
  it('keeps progress and resumes at the first unrated item of the order', async () => {
    expect(await loadStored()).toBeNull();
    const s: Stored = { seed: 3, startedAt: 'x', ratings: {} };
    const ord = order(items, s.seed);
    s.ratings[ord[0].id] = { rating: 1, at: 'a' };
    s.ratings[ord[1].id] = { rating: 'multi', at: 'b' };
    await saveStored(s);
    resetListenDb(); // a new sitting: a new connection
    const back = await loadStored();
    expect(back?.ratings[ord[1].id].rating).toBe('multi');
    expect(nextIndex(order(items, back!.seed), back!)).toBe(2);
  });
});
