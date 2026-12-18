// Filter chips of the map: group (Female/Male), dataset (LibriSpeech/VCTK) and "has clip". One mask drives the dots, the
// contours, the chip counts and the table view, so they cannot disagree.
import type { Reference } from './reference';

export interface Filters {
  female: boolean;
  male: boolean;
  librispeech: boolean;
  vctk: boolean;
  /** Only voices that have a clip. */
  clipOnly: boolean;
  /** Only your favourite voices (the goal's list). */
  favOnly: boolean;
}
export const ALL_ON: Filters = {
  female: true,
  male: true,
  librispeech: true,
  vctk: true,
  clipOnly: false,
  favOnly: false,
};

const groupOk = (ref: Reference, i: number, f: Filters) =>
  (ref.label[i] === 'F' && f.female) || (ref.label[i] === 'M' && f.male);
const dataOk = (ref: Reference, i: number, f: Filters) => {
  const c = ref.corpus?.[i];
  if (c === 'LibriSpeech') return f.librispeech;
  if (c === 'VCTK') return f.vctk;
  return f.librispeech && f.vctk; // corpus unknown: shown only when both datasets are on
};
const clipOk = (ref: Reference, i: number, f: Filters) =>
  !f.clipOnly || !!ref.clip?.[i];

const favOk = (ref: Reference, i: number, f: Filters, favs: ReadonlySet<string>) =>
  !f.favOnly || favs.has(ref.clip?.[i] ?? '\0');

/// True for every speaker that passes all the chip groups. `favs`: clip names of the favourite voices.
export function visibleMask(
  ref: Reference,
  f: Filters,
  favs: ReadonlySet<string> = new Set(),
): boolean[] {
  const m: boolean[] = [];
  for (let i = 0; i < ref.n; i++)
    m.push(
      groupOk(ref, i, f) &&
        dataOk(ref, i, f) &&
        clipOk(ref, i, f) &&
        favOk(ref, i, f, favs),
    );
  return m;
}

export interface Counts {
  female: number;
  male: number;
  librispeech: number;
  vctk: number;
  clip: number;
  shown: number;
  total: number;
}

/// Live chip counts: each chip counts the voices in it that pass the OTHER chip groups, so a count says what turning that
/// chip on would show. `shown` is the number of voices passing everything.
export function chipCounts(ref: Reference, f: Filters): Counts {
  const c: Counts = {
    female: 0,
    male: 0,
    librispeech: 0,
    vctk: 0,
    clip: 0,
    shown: 0,
    total: ref.n,
  };
  for (let i = 0; i < ref.n; i++) {
    const g = groupOk(ref, i, f);
    const d = dataOk(ref, i, f);
    const k = clipOk(ref, i, f);
    if (g && d && k) c.shown++;
    if (d && k) {
      if (ref.label[i] === 'F') c.female++;
      else if (ref.label[i] === 'M') c.male++;
    }
    if (g && k) {
      if (ref.corpus?.[i] === 'LibriSpeech') c.librispeech++;
      else if (ref.corpus?.[i] === 'VCTK') c.vctk++;
    }
    if (g && d && ref.clip?.[i]) c.clip++;
  }
  return c;
}
