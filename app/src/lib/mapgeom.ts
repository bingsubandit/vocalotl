// Geometry of the pitch x resonance map (pure functions; the SVG is drawn in components/VoiceMap.svelte).
import { scaleLinear, scaleLog } from 'd3-scale';
import { extent } from 'd3-array';
import type { Reference } from './reference';

export interface MapUser {
  f0: number;
  /** 95% range of the median pitch (null if none). */
  f0Ci: [number, number] | null;
  scale: number;
  /** 95% range of the scale. */
  ci: [number, number];
}
export const SIZE = { w: 640, h: 440, l: 64, r: 16, t: 16, b: 52 };

export function makeScales(ref: Reference, user?: MapUser) {
  const xs = [...ref.f0, ...(user ? [user.f0, ...(user.f0Ci ?? [])] : [])];
  const ys = [...ref.scale, ...(user ? [user.ci[0], user.ci[1]] : [])];
  const [x0, x1] = extent(xs) as [number, number];
  const [y0, y1] = extent(ys) as [number, number];
  const x = scaleLog()
    .domain([x0 * 0.92, x1 * 1.08])
    .range([SIZE.l, SIZE.w - SIZE.r]);
  const y = scaleLinear()
    .domain([y0 - 0.02, y1 + 0.02])
    .range([SIZE.h - SIZE.b, SIZE.t])
    .nice();
  return { x, y };
}

/// One SVG path for a group of markers (circle, triangle or square), so thousands of dots stay light.
export function markerPath(
  points: [number, number][],
  shape: 'circle' | 'triangle' | 'square' | 'cross',
  r = 3,
): string {
  const f = (v: number) => v.toFixed(1);
  return points
    .map(([cx, cy]) => {
      switch (shape) {
        case 'circle':
          return `M${f(cx - r)} ${f(cy)}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
        case 'triangle':
          return `M${f(cx)} ${f(cy - r)}L${f(cx + r)} ${f(cy + r * 0.8)}L${f(cx - r)} ${f(cy + r * 0.8)}Z`;
        case 'square':
          return `M${f(cx - r * 0.85)} ${f(cy - r * 0.85)}h${f(r * 1.7)}v${f(r * 1.7)}h${f(-r * 1.7)}Z`;
        case 'cross':
          return `M${f(cx - r)} ${f(cy - r)}L${f(cx + r)} ${f(cy + r)}M${f(cx - r)} ${f(cy + r)}L${f(cx + r)} ${f(cy - r)}`;
      }
    })
    .join('');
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
  const s = [...v].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(p * s.length))];
};

/// Median and 10th to 90th percentile of pitch and scale per label group (for the table view).
export function summarize(ref: Reference, label: string): GroupSummary {
  const f: number[] = [];
  const sc: number[] = [];
  for (let i = 0; i < ref.n; i++) {
    if (ref.label[i] === label) {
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
