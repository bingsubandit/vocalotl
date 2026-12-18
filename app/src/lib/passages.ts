// The texts a person can read (docs/design/passages-review-1.md, docs/research/extra-passages.md). The manifest of the
// files is crates/align/data/passages.json (passages.test.ts keeps the two in step). Each text has a word graph for the
// aligner and a mark (icon, `passageIcons.ts`) that names it everywhere: picker, result, chart, list.

export type PassageId = 'rainbow' | 'wind' | 'bakery' | 'storm';

export interface PassageInfo {
  id: PassageId;
  /** One or two words. */
  name: string;
  /** Lucide icon name (`passageIcons.ts` maps it to a component). */
  icon: string;
  /** Files under data/: the text and its word graph. */
  text: string;
  graph: string;
}

export const PASSAGES: readonly PassageInfo[] = [
  { id: 'rainbow', name: 'Rainbow', icon: 'rainbow', text: 'rainbow.txt', graph: 'rainbow.graph' },
  { id: 'wind', name: 'North Wind', icon: 'wind', text: 'wind.txt', graph: 'wind.graph' },
  { id: 'bakery', name: 'Bakery', icon: 'croissant', text: 'bakery.txt', graph: 'bakery.graph' },
  { id: 'storm', name: 'Storm', icon: 'cloud-rain-wind', text: 'storm.txt', graph: 'storm.graph' },
];

/// A session without a `passage` is a Rainbow reading (every session before passages existed).
export const DEFAULT_PASSAGE: PassageId = 'rainbow';

export const isPassageId = (v: unknown): v is PassageId =>
  typeof v === 'string' && PASSAGES.some((p) => p.id === v);

export const passageInfo = (id: PassageId | undefined): PassageInfo =>
  PASSAGES.find((p) => p.id === (id ?? DEFAULT_PASSAGE)) ?? PASSAGES[0];

/// The passage a session was read from.
export const passageOf = (s: { passage?: PassageId }): PassageId =>
  s.passage ?? DEFAULT_PASSAGE;

/// Sessions per passage (the dots of the picker, the counts of the Progress control).
export function passageCounts(sessions: { passage?: PassageId }[]): Record<PassageId, number> {
  const n = { rainbow: 0, wind: 0, bakery: 0, storm: 0 } as Record<PassageId, number>;
  for (const s of sessions) n[passageOf(s)]++;
  return n;
}

// The text last read, remembered in this browser (listed in reset.ts). Blocked storage: it lasts until the page closes.
export const PASSAGE_KEY = 'vocalotl-passage';
let memory: PassageId | null = null;

export function loadLastPassage(): PassageId | null {
  try {
    const v = localStorage.getItem(PASSAGE_KEY);
    if (isPassageId(v)) return v;
  } catch {
    /* blocked storage */
  }
  return memory;
}

export function saveLastPassage(id: PassageId) {
  memory = id;
  try {
    localStorage.setItem(PASSAGE_KEY, id);
  } catch {
    /* blocked storage: kept in memory */
  }
}
