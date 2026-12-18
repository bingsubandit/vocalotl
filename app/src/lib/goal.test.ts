// The goal model: each starting point, the aims, the verdict rows, favourites, live range, validation, storage. Synthetic numbers only.
import { beforeEach, describe, expect, it } from 'vitest';
import {
  GOAL_KEY, PARTS, fmtPart, fromShown, unitOf, diffText, STARTS, bandAround, bandFromFavs, goalRows, hasAims, liveRange, loadGoal, newGoal, parseGoal, saveGoal,
  setAim, startAndLatest, comparableStart, targetBand, toggleFav, withBand, MAX_FAVS, type Goal, type StartId,
} from './goal';
import type { Reference } from './reference';
import { mkSession } from './testkit';

beforeEach(() => localStorage.clear());

const row = (g: Goal, part: string, base: Parameters<typeof mkSession>[2], now: Parameters<typeof mkSession>[2]) =>
  goalRows(g, mkSession('a', '2026-01-01T00:00:00Z', base), mkSession('b', '2026-02-01T00:00:00Z', now)).find((r) => r.part === part)!;

describe('starting points', () => {
  const aims = (id: StartId) => {
    const g = newGoal(id, { f0: 200, sc: 1.0 });
    return g.obj && Object.fromEntries(Object.entries(g.obj).map(([k, v]) => [k, v.o]));
  };
  it('Higher and brighter raises pitch, upper pitch and resonance', () => {
    expect(aims('higher')).toEqual({ f0: 'raise', p90: 'raise', var: 'ignore', sc: 'raise' });
  });
  it('Lower and darker lowers them', () => {
    expect(aims('lower')).toEqual({ f0: 'lower', p90: 'lower', var: 'ignore', sc: 'lower' });
  });
  it('A mix of both gives target bands around the start values and keeps variation', () => {
    expect(aims('mix')).toEqual({ f0: 'target', p90: 'ignore', var: 'keep', sc: 'target' });
    const g = newGoal('mix', { f0: 200, sc: 1.0 });
    expect(targetBand(g, 'f0')).toEqual([189, 212]);
    expect(targetBand(g, 'sc')).toEqual([0.97, 1.03]);
  });
  it('A mix of both without a start session uses fixed centres', () => {
    expect(targetBand(newGoal('mix'), 'sc')).toEqual([0.97, 1.03]);
  });
  it('Set each part yourself starts with every part ignored', () => {
    expect(aims('custom')).toEqual({ f0: 'ignore', p90: 'ignore', var: 'ignore', sc: 'ignore' });
    expect(hasAims(newGoal('custom'))).toBe(false);
  });
  it('Just explore has no objectives at all', () => {
    const g = newGoal('explore');
    expect(g.obj).toBeNull();
    expect(hasAims(g)).toBe(false);
  });
  it('every starting point has a short line, and ids are unique', () => {
    expect(new Set(STARTS.map((s) => s.id)).size).toBe(5);
    for (const s of STARTS) expect(s.line.length).toBeLessThan(40);
  });
  it('a new goal has an id, no start session and no favourites', () => {
    const g = newGoal('higher');
    expect(g.id).toBeTruthy();
    expect(g.baseId).toBeNull();
    expect(g.favs).toEqual([]);
  });
});

describe('aims and bands', () => {
  it('Target gives a band around the centre; the band is kept when set again', () => {
    let g = setAim(newGoal('custom'), 'f0', 'target', 180);
    expect(targetBand(g, 'f0')).toEqual(bandAround('f0', 180));
    g = withBand(g, 'f0', 170, 190);
    expect(setAim(g, 'f0', 'target')).toBe(g);
    expect(targetBand(g, 'f0')).toEqual([170, 190]);
  });
  it('leaving Target drops the band', () => {
    const g = setAim(setAim(newGoal('custom'), 'sc', 'target'), 'sc', 'raise');
    expect(targetBand(g, 'sc')).toBeNull();
    expect(hasAims(g)).toBe(true);
  });
  it('an Explore goal turns into a goal with aims when a part is set', () => {
    const g = setAim(newGoal('explore'), 'f0', 'raise');
    expect(g.obj?.f0.o).toBe('raise');
    expect(g.obj?.sc.o).toBe('ignore');
  });
});

describe('verdict rows', () => {
  it('Explore shows all four parts as numbers only', () => {
    const rows = goalRows(newGoal('explore'), mkSession('a', '2026-01-01T00:00:00Z'), mkSession('b', '2026-02-01T00:00:00Z', { f0MedianHz: 220 }));
    expect(rows.map((r) => r.part)).toEqual(['f0', 'p90', 'var', 'sc']);
    expect(rows[0].label).toMatch(/^[+−-]/);
    expect(rows.every((r) => r.tone === 'n')).toBe(true);
  });
  it('ignored parts have no row', () => {
    const g = setAim(newGoal('custom'), 'sc', 'raise');
    expect(goalRows(g, mkSession('a', '2026-01-01T00:00:00Z'), mkSession('b', '2026-02-01T00:00:00Z')).map((r) => r.part)).toEqual(['sc']);
  });
  it('no goal or no sessions: no rows', () => {
    expect(goalRows(null, mkSession('a', '2026-01-01T00:00:00Z'), mkSession('b', '2026-01-02T00:00:00Z'))).toEqual([]);
    expect(goalRows(newGoal('higher'), null, null)).toEqual([]);
  });
  it('the first session is the Start', () => {
    const s = mkSession('a', '2026-01-01T00:00:00Z');
    expect(goalRows(newGoal('higher'), s, s)[0].label).toBe('Start');
  });
  it('a target band says In, Above or Below target', () => {
    const g = withBand(setAim(newGoal('custom'), 'f0', 'target'), 'f0', 180, 200);
    expect(row(g, 'f0', {}, { f0MedianHz: 190 })).toMatchObject({ label: 'In target', tone: 'ok' });
    expect(row(g, 'f0', {}, { f0MedianHz: 210 })).toMatchObject({ label: 'Above target', detail: '10 Hz above' });
    expect(row(g, 'f0', {}, { f0MedianHz: 150 })).toMatchObject({ label: 'Below target', detail: '30 Hz below' });
  });
  it('Raise: a reliable rise is Higher and good; a small change is not clear yet', () => {
    const g = newGoal('higher');
    expect(row(g, 'f0', {}, { f0MedianHz: 260, f0MedianCi: [255, 265] })).toMatchObject({ label: 'Higher', tone: 'ok', icon: 'arrow-up' });
    expect(row(g, 'f0', {}, { f0MedianHz: 202 }).label).toBe('No clear change yet');
  });
  it('Raise: a reliable fall is Lower and not good', () => {
    expect(row(newGoal('higher'), 'f0', {}, { f0MedianHz: 150, f0MedianCi: [146, 154] })).toMatchObject({ label: 'Lower', tone: 'n' });
  });
  it('Lower: a reliable fall is good', () => {
    expect(row(newGoal('lower'), 'sc', {}, { scale: 0.8, scaleCi: [0.78, 0.82] })).toMatchObject({ label: 'Lower', tone: 'ok' });
  });
  it('Keep: no reliable change is Kept; a move is named', () => {
    const g = setAim(newGoal('custom'), 'f0', 'keep');
    expect(row(g, 'f0', {}, { f0MedianHz: 201 })).toMatchObject({ label: 'Kept', tone: 'ok' });
    expect(row(g, 'f0', {}, { f0MedianHz: 280, f0MedianCi: [275, 285] }).label).toBe('Moved up');
  });
  it('upper pitch and variation are differences only (no verdict)', () => {
    const g = setAim(setAim(newGoal('custom'), 'p90', 'raise'), 'var', 'keep');
    expect(row(g, 'p90', {}, { f0P90Hz: 300 })).toMatchObject({ tone: 'n', icon: 'move-up-right' });
    expect(row(g, 'var', {}, { f0SdSt: 4 }).tone).toBe('n');
  });
});

describe('start session', () => {
  const a = mkSession('a', '2026-01-01T00:00:00Z');
  const b = mkSession('b', '2026-02-01T00:00:00Z');
  const c = mkSession('c', '2026-03-01T00:00:00Z');
  it('falls back to the oldest session; the latest is now', () => {
    const r = startAndLatest(newGoal('higher'), [c, b, a]);
    expect(r.base?.id).toBe('a');
    expect(r.now?.id).toBe('c');
  });
  it('uses the chosen start session when it exists', () => {
    expect(startAndLatest({ ...newGoal('higher'), baseId: 'b' }, [c, b, a]).base?.id).toBe('b');
    expect(startAndLatest({ ...newGoal('higher'), baseId: 'gone' }, [c, b, a]).base?.id).toBe('a');
  });
  it('nothing recorded: nothing', () => {
    expect(startAndLatest(null, [])).toEqual({ base: null, now: null });
  });
  it('Home compares with the first earlier session of the latest one\'s text', () => {
    const other = { ...a, passage: 'bakery' } as typeof a;
    expect(comparableStart(newGoal('higher'), [c, b, other]).base?.id).toBe('b');
    expect(comparableStart(newGoal('higher'), [c, other]).base?.id).toBe('a');
    expect(comparableStart(newGoal('higher'), [c, b, a]).base?.id).toBe('a');
  });
});

describe('favourites', () => {
  const ref = { clip: ['a', 'b', 'c'], f0: [120, 200, 210], scale: [0.9, 1.1, 1.12] } as unknown as Reference;
  it('toggles and caps the list', () => {
    let g = toggleFav(newGoal('mix'), 'a');
    expect(g.favs).toEqual(['a']);
    g = toggleFav(g, 'a');
    expect(g.favs).toEqual([]);
    for (let i = 0; i < MAX_FAVS + 3; i++) g = toggleFav(g, 'v' + i);
    expect(g.favs).toHaveLength(MAX_FAVS);
  });
  it('a band spans the favourites; one voice gives a narrow band; none gives null', () => {
    expect(bandFromFavs(ref, ['b', 'c'], 'f0')).toEqual([200, 210]);
    expect(bandFromFavs(ref, ['b', 'c'], 'sc')).toEqual([1.1, 1.12].map((v) => v) as [number, number]);
    expect(bandFromFavs(ref, ['a'], 'f0')).toEqual(bandAround('f0', 120));
    expect(bandFromFavs(ref, ['zzz'], 'f0')).toBeNull();
    expect(bandFromFavs(null, ['a'], 'f0')).toBeNull();
  });
});

describe('live practice range', () => {
  const base = mkSession('a', '2026-01-01T00:00:00Z', { f0MedianHz: 200 });
  it('a pitch band is the range to hold', () => {
    const g = withBand(setAim(newGoal('custom'), 'f0', 'target'), 'f0', 180, 220);
    expect(liveRange(g, base)).toEqual({ aim: 'keep', lo: 180, hi: 220 });
  });
  it('Raise and Lower start from the start pitch', () => {
    expect(liveRange(newGoal('higher'), base)).toEqual({ aim: 'raise', lo: 200, hi: null });
    expect(liveRange(newGoal('lower'), base)).toEqual({ aim: 'lower', lo: null, hi: 200 });
  });
  it('Keep is one semitone either side', () => {
    expect(liveRange(setAim(newGoal('custom'), 'f0', 'keep'), base)).toEqual({ aim: 'keep', lo: 189, hi: 212 });
  });
  it('Explore, ignored pitch, no goal or no start: none', () => {
    expect(liveRange(newGoal('explore'), base)).toBeNull();
    expect(liveRange(newGoal('custom'), base)).toBeNull();
    expect(liveRange(null, base)).toBeNull();
    expect(liveRange(newGoal('higher'), null)).toBeNull();
  });
});

describe('validation and storage', () => {
  it('round-trips every starting point', () => {
    for (const s of STARTS) {
      const g = newGoal(s.id, { f0: 200, sc: 1 });
      expect(parseGoal(JSON.parse(JSON.stringify(g)))).toEqual(g);
    }
  });
  it('rejects what is not a goal', () => {
    const g = newGoal('mix');
    const bad: unknown[] = [
      null, 5, {}, { ...g, v: 2 }, { ...g, id: '' }, { ...g, name: 'x'.repeat(81) }, { ...g, start: 'other' }, { ...g, baseId: 3 },
      { ...g, obj: { ...g.obj, f0: { o: 'target', lo: 5, hi: 4 } } }, { ...g, obj: { ...g.obj, sc: { o: 'fly' } } }, { ...g, obj: 'x' },
      { ...g, obj: { f0: g.obj!.f0 } },
    ];
    for (const b of bad) expect(parseGoal(b)).toBeNull();
  });
  it('drops unknown fields and non-text favourites; caps favourites', () => {
    const p = parseGoal({ ...newGoal('mix'), extra: 1, favs: ['a', 3, ...Array.from({ length: 30 }, (_, i) => 'v' + i)] })!;
    expect(p).not.toHaveProperty('extra');
    expect(p.favs).toHaveLength(MAX_FAVS);
    expect(p.favs[0]).toBe('a');
  });
  it('saves, loads and clears', () => {
    const g = newGoal('higher');
    expect(saveGoal(g)).toBe(true);
    expect(loadGoal()).toEqual(g);
    expect(saveGoal(null)).toBe(true);
    expect(localStorage.getItem(GOAL_KEY)).toBeNull();
  });
  it('a corrupt stored goal reads as none; a refused write says so', () => {
    localStorage.setItem(GOAL_KEY, '{nope');
    expect(loadGoal()).toBeNull();
    expect(saveGoal(newGoal('higher'), { setItem: () => { throw new Error('quota'); }, removeItem: () => {} })).toBe(false);
  });
});

describe('resonance is shown as a percentage', () => {
  it('shows the stored scale x 100 and reads typed percentages back', () => {
    expect(fmtPart(PARTS.sc, 1.15)).toBe('115');
    expect(unitOf(PARTS.sc)).toBe('%');
    expect(fromShown(PARTS.sc, 110)).toBe(1.1);
    expect(fromShown(PARTS.f0, 190)).toBe(190);
    expect(diffText('sc', 0.96, 1.15)).toBe('96 → 115 %');
  });
  it('a target miss is said in percentage points', () => {
    const g = withBand(setAim(newGoal('custom'), 'sc', 'target'), 'sc', 1.1, 1.2);
    expect(row(g, 'sc', {}, { scale: 1.25 })).toMatchObject({ label: 'Above target', detail: '5 % above' });
  });
});
