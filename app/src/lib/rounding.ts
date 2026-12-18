// Rounding of reference-voice rows as they are drawn: pitch in whole Hz and the scale with two decimals ("188 Hz · 0.98").
// A row that would read exactly the same as another row of the same list gets one more digit (1 Hz decimal, 3 scale
// decimals), only that row group; every other row keeps the plain rounding.

export interface Rounded {
  f0: string;
  scale: string;
}

export function roundRows(rows: { f0: number; scale: number }[]): Rounded[] {
  const key = (r: { f0: number; scale: number }) =>
    `${r.f0.toFixed(0)}|${Math.round(r.scale * 100)}`;
  const coarse = rows.map(key);
  return rows.map((r, k) => {
    const tie = coarse.indexOf(coarse[k]) !== coarse.lastIndexOf(coarse[k]);
    return tie
      ? { f0: r.f0.toFixed(1), scale: `${(r.scale * 100).toFixed(1)} %` }
      : { f0: r.f0.toFixed(0), scale: `${Math.round(r.scale * 100)} %` };
  });
}
