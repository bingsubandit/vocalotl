// Geometry of the pitch x resonance map (pure functions; the SVG is drawn in components/VoiceMap.svelte).
import { scaleLinear, scaleLog } from 'd3-scale';
import { extent } from 'd3-array';
import { contours } from 'd3-contour';
import { Delaunay } from 'd3-delaunay';
import type { Reference } from './reference';

export interface MapUser {
  /** The session this point is (for the link to its page). */
  id?: string;
  /** ISO date of the session. */
  date?: string;
  f0: number;
  /** 95% range of the median pitch (null if none). */
  f0Ci: [number, number] | null;
  scale: number;
  /** 95% range of the scale. */
  ci: [number, number];
}
/// An earlier session shown as a faded trail point.
export interface MapPast {
  /** The session (a trail point links to its page). */
  id?: string;
  f0: number;
  scale: number;
  /** ISO date, for the hover title. */
  date?: string;
}
export const SIZE = { w: 640, h: 440, l: 64, r: 16, t: 16, b: 52 };

/// Plot box in CSS px: the map measures its container, so ticks are always readable and radii are real pixels.
export interface Box {
  w: number;
  h: number;
  l: number;
  r: number;
  t: number;
  b: number;
}
export function boxFor(w: number, h: number): Box {
  const narrow = w < 480;
  return { w, h, l: narrow ? 58 : 64, r: 14, t: 14, b: narrow ? 46 : 52 };
}

/// Base (zoom 1) scales over every reference speaker, you and your past sessions; filters do not change them.
export function makeScales(
  ref: Reference,
  user?: MapUser,
  box: Box = SIZE,
  past: MapPast[] = [],
) {
  const xs = [
    ...ref.f0,
    ...past.map((p) => p.f0),
    ...(user ? [user.f0, ...(user.f0Ci ?? [])] : []),
  ];
  const ys = [
    ...ref.scale,
    ...past.map((p) => p.scale),
    ...(user ? [user.ci[0], user.ci[1]] : []),
  ];
  // no data at all (nothing loaded yet): a finite placeholder domain, never NaN
  const [x0, x1] = (xs.length ? extent(xs) : [100, 300]) as [number, number];
  const [y0, y1] = (ys.length ? extent(ys) : [0.8, 1.3]) as [number, number];
  const x = scaleLog()
    .domain([x0 * 0.92, x1 * 1.08])
    .range([box.l, box.w - box.r]);
  const y = scaleLinear()
    .domain([y0 - 0.02, y1 + 0.02])
    .range([box.h - box.b, box.t])
    .nice();
  return { x, y };
}

export interface View {
  k: number;
  x: number;
  y: number;
}
export const IDENTITY: View = { k: 1, x: 0, y: 0 };
/// Screen position of a base position under a zoom view (d3-zoom: p' = k p + (x, y)).
export const toScreen = (v: View, bx: number, by: number): [number, number] => [
  v.k * bx + v.x,
  v.k * by + v.y,
];
export const toBase = (v: View, sx: number, sy: number): [number, number] => [
  (sx - v.x) / v.k,
  (sy - v.y) / v.k,
];

/// Picking radii (px, on the zoomed screen) and the overlap radius: voices closer than this to the picked one are "here".
export const PICK_MOUSE = 14;
export const PICK_TOUCH = 24;
export const PICK_YOU = 24;
export const OVERLAP_PX = 6;

export interface Picker {
  /// Nearest of the indexed voices to a screen position within `radius` px, or null.
  nearest(v: View, sx: number, sy: number, radius: number): number | null;
  /// Indices of the indexed voices within OVERLAP_PX (screen px) of voice `i`, nearest first, `i` included.
  here(v: View, i: number): number[];
}

/// Delaunay picker over the given voices (reference indices, e.g. the ones the filters leave). Built once per filter or
/// size change on base positions: the zoom is a uniform scale plus shift, so a nearest search on the inverse-mapped
/// pointer in base space is the same search as on zoomed screen coordinates, and the radius is divided by k.
export function makePicker(
  ids: number[],
  bx: (i: number) => number,
  by: (i: number) => number,
): Picker {
  const pts = ids.map((i) => [bx(i), by(i)] as [number, number]);
  const del = pts.length ? Delaunay.from(pts) : null;
  return {
    nearest(v, sx, sy, radius) {
      if (!del) return null;
      const [px, py] = toBase(v, sx, sy);
      const j = del.find(px, py);
      if (j < 0) return null;
      const d = Math.hypot(pts[j][0] - px, pts[j][1] - py) * v.k;
      return d <= radius ? ids[j] : null;
    },
    here(v, i) {
      const j = ids.indexOf(i);
      if (j < 0) return [i];
      const out: { id: number; d: number }[] = [];
      for (let m = 0; m < pts.length; m++) {
        const d =
          Math.hypot(pts[m][0] - pts[j][0], pts[m][1] - pts[j][1]) * v.k;
        if (d <= OVERLAP_PX) out.push({ id: ids[m], d });
      }
      return out.sort((a, b) => a.d - b.d || a.id - b.id).map((o) => o.id);
    },
  };
}

/// A distinct-looking test for You: the user's marker wins within PICK_YOU px.
export function hitsYou(
  v: View,
  ux: number,
  uy: number,
  sx: number,
  sy: number,
  r = PICK_YOU,
): boolean {
  const [x, y] = toScreen(v, ux, uy);
  return Math.hypot(x - sx, y - sy) <= r;
}

/// Joint 95% region of you as a closed polygon in data space (ln f0, scale) mapped through x and y.
/// The two 95% ranges come from separate bootstraps, so the errors are taken as independent: with sigma = half-width / 1.96
/// per side, the joint 95% ellipse has semi-axes sqrt(chi2_2(0.95)) sigma = sqrt(-2 ln 0.05) sigma = 2.448 sigma. The two
/// sides of an asymmetric range give a half-ellipse each (so the region always contains the point and respects the skew).
export const CHI2_2_95 = -2 * Math.log(0.05);
export function youEllipse(
  user: MapUser,
  x: (v: number) => number,
  y: (v: number) => number,
  steps = 72,
): [number, number][] {
  const f = Math.sqrt(CHI2_2_95) / 1.96;
  const lx = Math.log(user.f0);
  const [lo, hi] = user.f0Ci ?? [user.f0, user.f0];
  const ax = [f * (lx - Math.log(lo)), f * (Math.log(hi) - lx)]; // left, right
  const ay = [f * (user.scale - user.ci[0]), f * (user.ci[1] - user.scale)]; // down, up
  const out: [number, number][] = [];
  for (let i = 0; i < steps; i++) {
    const a = (2 * Math.PI * i) / steps;
    const c = Math.cos(a);
    const s = Math.sin(a);
    out.push([
      x(Math.exp(lx + (c < 0 ? ax[0] : ax[1]) * c)),
      y(user.scale + (s < 0 ? ay[0] : ay[1]) * s),
    ]);
  }
  return out;
}

/// "3.2 semitones higher (+20%)": a ratio r of a voice to you, as semitones (12 log2 r) and percent change.
export function compareRatio(r: number): {
  semitones: number;
  percent: number;
} {
  return { semitones: 12 * Math.log2(r), percent: (r - 1) * 100 };
}

/// Highest-density regions of a point cloud (px): a Gaussian kernel density estimate on a grid, Scott's rule bandwidth
/// h = sigma n^(-1/(d+4)) per axis (d = 2), and for each mass fraction p the level t with the grid cells >= t holding p of
/// the density (the p highest-density region); d3-contour traces the level. Returns SVG path data in px, one per mass.
export function densityRegions(
  points: [number, number][],
  w: number,
  h: number,
  masses: number[] = [0.5, 0.9],
  cell = 4,
): string[] {
  const n = points.length;
  if (n < 3) return masses.map(() => '');
  const nx = Math.ceil(w / cell);
  const ny = Math.ceil(h / cell);
  const sd = (k: 0 | 1) => {
    const m = points.reduce((a, p) => a + p[k], 0) / n;
    return Math.sqrt(points.reduce((a, p) => a + (p[k] - m) ** 2, 0) / n);
  };
  const bw = (k: 0 | 1) => Math.max(sd(k) * n ** (-1 / 6), cell) / cell;
  const hx = bw(0);
  const hy = bw(1);
  const grid = new Float64Array(nx * ny);
  const rx = Math.ceil(3 * hx);
  const ry = Math.ceil(3 * hy);
  for (const [px, py] of points) {
    const cx = px / cell - 0.5;
    const cy = py / cell - 0.5;
    for (
      let j = Math.max(0, Math.floor(cy) - ry);
      j <= Math.min(ny - 1, Math.ceil(cy) + ry);
      j++
    ) {
      const wy = Math.exp(-0.5 * ((j - cy) / hy) ** 2);
      for (
        let i = Math.max(0, Math.floor(cx) - rx);
        i <= Math.min(nx - 1, Math.ceil(cx) + rx);
        i++
      )
        grid[j * nx + i] += wy * Math.exp(-0.5 * ((i - cx) / hx) ** 2);
    }
  }
  const sorted = Float64Array.from(grid).sort().reverse();
  const total = sorted.reduce((a, v) => a + v, 0);
  const levels = masses.map((p) => {
    let acc = 0;
    for (let i = 0; i < sorted.length; i++) {
      acc += sorted[i];
      if (acc >= p * total) return sorted[i];
    }
    return sorted[sorted.length - 1];
  });
  const gen = contours().size([nx, ny]);
  const values = Array.from(grid);
  return levels
    .map((t) => gen.contour(values, t))
    .map((mp) =>
      mp.coordinates
        .map((poly) =>
          poly
            .map(
              (ring) =>
                'M' +
                ring
                  .map(
                    ([a, b]) =>
                      `${(a * cell).toFixed(1)} ${(b * cell).toFixed(1)}`,
                  )
                  .join('L') +
                'Z',
            )
            .join(''),
        )
        .join(''),
    );
}

/// Sum of the ring areas (px^2) of an SVG path made only of M/L/Z rings; for tests.
export function pathArea(d: string): number {
  let total = 0;
  for (const ring of d.split('M').filter(Boolean)) {
    const pts = ring
      .replace('Z', '')
      .split('L')
      .map((p) => p.split(' ').map(Number));
    let a = 0;
    for (let i = 0; i < pts.length; i++) {
      const [x1, y1] = pts[i];
      const [x2, y2] = pts[(i + 1) % pts.length];
      a += x1 * y2 - x2 * y1;
    }
    total += Math.abs(a) / 2;
  }
  return total;
}

const r1 = (v: number) => Math.round(v * 10) / 10;

/// Path data of one marker (circle, triangle, square or cross) centred on (cx, cy), to 0.1 px.
export function markerD(
  shape: 'circle' | 'triangle' | 'square' | 'cross' | 'dot',
  cx: number,
  cy: number,
  r: number,
): string {
  switch (shape) {
    case 'dot': // a zero-length segment: drawn with a round line cap of width 2r, a quarter of the path text of a circle
      return `M${r1(cx)} ${r1(cy)}h0`;
    case 'circle':
      return `M${r1(cx - r)} ${r1(cy)}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
    case 'triangle':
      return `M${r1(cx)} ${r1(cy - r)}L${r1(cx + r)} ${r1(cy + r * 0.8)}L${r1(cx - r)} ${r1(cy + r * 0.8)}Z`;
    case 'square':
      return `M${r1(cx - r * 0.85)} ${r1(cy - r * 0.85)}h${r1(r * 1.7)}v${r1(r * 1.7)}h${r1(-r * 1.7)}Z`;
    case 'cross':
      return `M${r1(cx - r)} ${r1(cy - r)}L${r1(cx + r)} ${r1(cy + r)}M${r1(cx - r)} ${r1(cy + r)}L${r1(cx + r)} ${r1(cy - r)}`;
  }
}

/// One SVG path for a group of markers (circle, triangle or square), so thousands of dots stay light.
export function markerPath(
  points: [number, number][],
  shape: 'circle' | 'triangle' | 'square' | 'cross',
  r = 3,
): string {
  let d = '';
  for (const [cx, cy] of points) d += markerD(shape, cx, cy, r);
  return d;
}

/// Reference points of one corpus label, in map coordinates.
export function groupPoints(
  ref: Reference,
  label: string,
  x: (v: number) => number,
  y: (v: number) => number,
): [number, number][] {
  const out: [number, number][] = [];
  for (let i = 0; i < ref.n; i++)
    if (ref.label[i] === label) out.push([x(ref.f0[i]), y(ref.scale[i])]);
  return out;
}

export interface Hit {
  kind: 'you' | 'ref';
  index: number;
}

/// The mark nearest to a pointer position (svg units): You first within `youR`, else the nearest reference dot
/// within `r`. A nearest-point search, so the pointer only has to be closest, not on the dot.
export function nearestMark(
  ref: Reference,
  user: MapUser | undefined,
  x: (v: number) => number,
  y: (v: number) => number,
  px: number,
  py: number,
  r = 14,
  youR = 22,
): Hit | null {
  if (user && Math.hypot(x(user.f0) - px, y(user.scale) - py) <= youR)
    return { kind: 'you', index: 0 };
  let best = -1;
  let bd = r;
  for (let i = 0; i < ref.n; i++) {
    const d = Math.hypot(x(ref.f0[i]) - px, y(ref.scale[i]) - py);
    if (d < bd) {
      bd = d;
      best = i;
    }
  }
  return best >= 0 ? { kind: 'ref', index: best } : null;
}

export interface GroupSummary {
  label: string;
  n: number;
  f0Median: number;
  f0Lo: number;
  f0Hi: number;
  scaleMedian: number;
  scaleLo: number;
  scaleHi: number;
}

const quantile = (v: number[], p: number) => {
  if (!v.length) return NaN;
  const s = [...v].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(p * s.length))];
};

/// Median and 10th to 90th percentile of pitch and scale per label group (for the table view).
export function summarize(
  ref: Reference,
  label: string,
  mask?: boolean[],
): GroupSummary {
  const f: number[] = [];
  const sc: number[] = [];
  for (let i = 0; i < ref.n; i++) {
    if (ref.label[i] === label && (!mask || mask[i])) {
      f.push(ref.f0[i]);
      sc.push(ref.scale[i]);
    }
  }
  return {
    label,
    n: f.length,
    f0Median: quantile(f, 0.5),
    f0Lo: quantile(f, 0.1),
    f0Hi: quantile(f, 0.9),
    scaleMedian: quantile(sc, 0.5),
    scaleLo: quantile(sc, 0.1),
    scaleHi: quantile(sc, 0.9),
  };
}
