// Blinded listening audit (data/validation/listening/README.md): the scale, the per-session order, the stored progress and the export.
// Internal research tool at `#/listen`. Nothing here knows a speaker, a label or a corpus: items are hashes.
import { LISTEN_DB } from './reset';
import { openDB, type IDBPDatabase } from 'idb';

export type Rating = number | 'unsure' | 'multi';
export interface Item {
  id: string;
  audio: string;
}
export interface Stored {
  seed: number;
  startedAt: string;
  ratings: Record<string, { rating: Rating; at: string }>;
}

export { LISTEN_DB };
export const EXPORT_FORMAT = 'vocalotl-listening-ratings/1';

/// The seven answers, LibriTTS-P's graded words (data/validation/listening/README.md): -3 very masculine to +3 very feminine, 0 the midpoint.
export const SCALE: { value: number; label: string }[] = [
  { value: -3, label: 'Very masculine' },
  { value: -2, label: 'Masculine' },
  { value: -1, label: 'Slightly masculine' },
  { value: 0, label: 'Gender-neutral' },
  { value: 1, label: 'Slightly feminine' },
  { value: 2, label: 'Feminine' },
  { value: 3, label: 'Very feminine' },
];

/// mulberry32: a small seeded generator (the same seed gives the same order).
export function prng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/// The order of one session: a Fisher-Yates shuffle with the session seed, then repeats of the same audio are pushed apart
/// (at least `gap` places) so a repeat is never heard right after its first showing.
export function order(items: Item[], seed: number, gap = 5): Item[] {
  const r = prng(seed);
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  const near = (k: number) => {
    for (let d = 1; d <= gap && k - d >= 0; d++)
      if (a[k - d].audio === a[k].audio) return true;
    return false;
  };
  for (let k = 0; k < a.length; k++) {
    if (!near(k)) continue;
    // swap with the next item that fits here and whose own place stays fine; deterministic scan
    for (let m = k + 1; m < a.length; m++) {
      [a[k], a[m]] = [a[m], a[k]];
      const ok = !near(k) && !near(m);
      if (ok) break;
      [a[k], a[m]] = [a[m], a[k]];
    }
  }
  return a;
}

let dbp: Promise<IDBPDatabase> | null = null;
function db() {
  dbp ??= openDB(LISTEN_DB, 1, {
    upgrade(d) {
      d.createObjectStore('state');
    },
  });
  return dbp;
}
/// Test hook: forget the opened connection.
export function resetListenDb() {
  dbp = null;
}
export async function loadStored(): Promise<Stored | null> {
  return (
    ((await (await db()).get('state', 'v1')) as Stored | undefined) ?? null
  );
}
export async function saveStored(s: Stored) {
  await (await db()).put('state', JSON.parse(JSON.stringify(s)), 'v1');
}
export async function clearStored() {
  await (await db()).delete('state', 'v1');
}

export function newSeed(): number {
  return crypto.getRandomValues(new Uint32Array(1))[0];
}

/// The export file: seed, and per rating the item hash, the value and the time. Ratings in the order given.
export function exportJson(s: Stored, total: number): string {
  return JSON.stringify(
    {
      schema: EXPORT_FORMAT,
      items: 'items.v1',
      seed: s.seed,
      startedAt: s.startedAt,
      exportedAt: new Date().toISOString(),
      total,
      ratings: Object.entries(s.ratings)
        .map(([item, r]) => ({ item, rating: r.rating, at: r.at }))
        .sort((a, b) => a.at.localeCompare(b.at)),
    },
    null,
    1,
  );
}

/// What to rate next: the first item of the session order without a rating.
export function nextIndex(ord: Item[], s: Stored): number {
  const i = ord.findIndex((it) => !(it.id in s.ratings));
  return i < 0 ? ord.length : i;
}
