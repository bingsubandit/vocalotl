// Geometry of the pitch x resonance map (pure functions; the SVG is drawn in components/VoiceMap.svelte).
import { scaleLinear, scaleLog } from 'd3-scale';
import { extent } from 'd3-array';
import type { Reference } from './reference';

export interface MapUser {
  f0: number;
  scale: number;
  ci: [number, number];
}
export const SIZE = { w: 640, h: 440, l: 64, r: 16, t: 16, b: 52 };

export function makeScales(ref: Reference, user?: MapUser) {
  const xs = [...ref.f0, ...(user ? [user.f0] : [])];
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
