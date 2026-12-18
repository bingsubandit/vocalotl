// The goal in export/import, and the Compare and List helpers. Synthetic data only.
import { beforeEach, describe, expect, it } from 'vitest';
import { exportJson, parseExportFull } from './storage';
import { newGoal, setAim } from './goal';
import { goalState, importGoal, setGoal, starVoice } from './goalStore.svelte';
import { toggleFav } from './goal';
import { samePitch, sameResonance } from './compare';
import { closestList } from './maplist';
import type { Reference } from './reference';
import { mkSession } from './testkit';

beforeEach(() => {
  localStorage.clear();
  setGoal(null);
});

describe('goal in export and import', () => {
  it('the goal travels in the export file and comes back checked', () => {
    const g = setAim(newGoal('custom'), 'f0', 'raise');
    const p = parseExportFull(exportJson([mkSession('a', '2026-01-01T00:00:00Z')], undefined, [], g));
    expect(p.goal).toEqual(g);
  });
  it('a file without a goal, or with a broken one, has none', () => {
    expect(parseExportFull(exportJson([mkSession('a', '2026-01-01T00:00:00Z')])).goal).toBeNull();
    const text = JSON.stringify({ format: 'vocalotl-sessions/1', sessions: [], goal: { v: 1, id: 'x' } });
    expect(parseExportFull(text).goal).toBeNull();
  });
  it('importing applies a goal when there is none, or a newer one; never an older one', () => {
    const mine = { ...newGoal('higher'), updatedAt: 1000 };
    expect(importGoal({ ...mine, name: 'Imported' })).toBe(true);
    expect(goalState.goal?.name).toBe('Imported');
    expect(importGoal({ ...mine, name: 'Older', updatedAt: 500 })).toBe(false);
    expect(importGoal({ ...mine, name: 'Newer', updatedAt: 2000 })).toBe(true);
    expect(goalState.goal?.name).toBe('Newer');
    expect(importGoal(null)).toBe(false);
  });
  it('setting the goal keeps it in storage; clearing removes it', () => {
    setGoal(newGoal('lower'));
    expect(localStorage.getItem('vocalotl-goal')).toContain('"start":"lower"');
    setGoal(null);
    expect(localStorage.getItem('vocalotl-goal')).toBeNull();
  });
  it('starring needs a goal', () => {
    expect(starVoice('c1', toggleFav)).toBe(false);
    setGoal(newGoal('mix'));
    expect(starVoice('c1', toggleFav)).toBe(true);
    expect(goalState.goal?.favs).toEqual(['c1']);
  });
});

function grid(): Reference {
  const r: Reference = { n: 0, f0: [], scale: [], lo: [], hi: [], label: [], corpus: [], clip: [] };
  let k = 0;
  for (let f = 100; f <= 300; f += 10)
    for (let s = 0.8; s <= 1.3; s += 0.02) {
      r.f0.push(f);
      r.scale.push(Math.round(s * 100) / 100);
      r.label.push(k % 2 ? 'F' : 'M');
      r.corpus.push('VCTK');
      r.clip!.push('c' + k++);
    }
  r.n = r.f0.length;
  return r;
}

describe('Compare voices', () => {
  const ref = grid();
  it('same pitch: four voices near the pitch, darker to brighter, with distinct clips', () => {
    const v = samePitch(ref, 180, 1.0);
    expect(v).toHaveLength(4);
    for (const x of v) expect(Math.abs(Math.log(x.f0 / 180))).toBeLessThan(0.06);
    expect(v.map((x) => x.sc)).toEqual([...v.map((x) => x.sc)].sort((a, b) => a - b));
    expect(new Set(v.map((x) => x.clip)).size).toBe(4);
  });
  it('same resonance: four voices near the resonance, lower to higher; the second set avoids the first', () => {
    const used = new Set<number>();
    const a = samePitch(ref, 180, 1.0, used);
    const b = sameResonance(ref, 180, 1.0, used);
    expect(b).toHaveLength(4);
    for (const x of b) expect(Math.abs(x.sc - 1.0)).toBeLessThan(0.03);
    expect(b.map((x) => x.f0)).toEqual([...b.map((x) => x.f0)].sort((p, q) => p - q));
    for (const x of b) expect(a.some((y) => y.i === x.i)).toBe(false);
  });
  it('a reference without clips gives no voices', () => {
    expect(samePitch({ ...ref, clip: undefined }, 180, 1)).toEqual([]);
  });
});

describe('Map list', () => {
  const ref = grid();
  const you = { f0: 180, scale: 1.0, f0Ci: [175, 186] as [number, number], ci: [0.98, 1.02] as [number, number] };
  it('lists the closest voices first, with the difference and its range', () => {
    const rows = closestList(ref, ref.f0.map(() => true), you, 5);
    expect(rows).toHaveLength(5);
    expect(rows[0].f0).toBe(180);
    expect(rows[0].scale).toBe(1);
    expect(rows[0].st[0]).toBeCloseTo(0, 5);
    expect(rows[0].st[1]).toBeLessThan(rows[0].st[2]);
  });
  it('only voices that pass the filters; empty reference gives none', () => {
    const only = ref.f0.map((f) => f > 250);
    expect(closestList(ref, only, you, 3).every((r) => r.f0 > 250)).toBe(true);
    expect(closestList({ ...ref, n: 0 }, [], you, 3)).toEqual([]);
  });
});
