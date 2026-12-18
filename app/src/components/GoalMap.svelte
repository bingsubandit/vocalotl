<script lang="ts">
  import { resPct } from '../lib/resonance';
  // A small static map of the comparison voices (grey: no labels here) with your goal on it: the target area, where you
  // started, where you are (with the 95% range), favourite voices as stars, and lettered picks on the compare page.
  // Mockups: docs/design/mockups/goal-edit.html, goal-mix.html (freeMap). The full map is the Map page.
  import type { Reference } from '../lib/reference';

  export interface MapPick {
    f0: number;
    sc: number;
    l: string;
  }
  let {
    reference,
    goal = null,
    start = null,
    you = null,
    favs = [],
    picks = [],
    strips = null,
    xd = [115, 260],
    yd = [0.86, 1.18],
    xticks = [120, 150, 180, 210, 240],
    h = 260,
    label,
  }: {
    reference: Reference | null;
    /** Target bands; null on an axis: the whole axis. */
    goal?: { f0: [number, number] | null; sc: [number, number] | null } | null;
    start?: { f0: number; sc: number } | null;
    you?: { f0: number; sc: number; f0ci: [number, number] | null; scci: [number, number] | null } | null;
    /** Favourite voices as [pitch, scale]. */
    favs?: [number, number][];
    picks?: MapPick[];
    /** Grey bands: the pitch range and resonance range of the voices being compared. */
    strips?: { f0: [number, number] | null; sc: [number, number] | null } | null;
    xd?: [number, number];
    yd?: [number, number];
    xticks?: number[];
    h?: number;
    label: string;
  } = $props();

  let cw = $state(0);
  const W = $derived(Math.max(260, cw || 320));
  const P = { l: 52, r: 14, t: 20, b: 46 };
  // the axes widen to hold you, your start and the target, so nothing is drawn outside the frame
  const dx = $derived.by((): [number, number] => {
    const v = [xd[0], xd[1]];
    for (const q of [start?.f0, you?.f0, you?.f0ci?.[0], you?.f0ci?.[1], goal?.f0?.[0], goal?.f0?.[1]]) if (q && q > 0) v.push(q);
    return [Math.min(...v) * (v.length > 2 ? 0.97 : 1), Math.max(...v) * (v.length > 2 ? 1.03 : 1)];
  });
  const dy = $derived.by((): [number, number] => {
    const v = [yd[0], yd[1]];
    for (const q of [start?.sc, you?.sc, you?.scci?.[0], goal?.sc?.[0], goal?.sc?.[1]]) if (q && q > 0) v.push(q);
    return [Math.min(...v) - (v.length > 2 ? 0.02 : 0), Math.max(...v) + (v.length > 2 ? 0.02 : 0)];
  });
  const lx = $derived((v: number) => P.l + ((Math.log(Math.min(dx[1], Math.max(dx[0], v))) - Math.log(dx[0])) / (Math.log(dx[1]) - Math.log(dx[0]))) * (W - P.l - P.r));
  const ly = $derived((v: number) => h - P.b - ((Math.min(dy[1], Math.max(dy[0], v)) - dy[0]) / (dy[1] - dy[0])) * (h - P.t - P.b));
  const dots = $derived.by(() => {
    if (!reference) return '';
    let d = '';
    for (let i = 0; i < reference.n; i++) {
      const f = reference.f0[i];
      const s = reference.scale[i];
      if (f < dx[0] || f > dx[1] || s < dy[0] || s > dy[1]) continue;
      d += `M${lx(f).toFixed(1)} ${ly(s).toFixed(1)}h0`;
    }
    return d;
  });
  const xt = $derived(xticks.filter((t) => t >= dx[0] && t <= dx[1]));
  const yt = $derived.by(() => {
    const out: number[] = [];
    for (let v = Math.ceil(dy[0] / 0.05) * 0.05; v <= dy[1] + 1e-9; v += 0.05) out.push(Number(v.toFixed(2)));
    return out;
  });
  const STAR =
    'M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.12 2.12 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.12 2.12 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.12 2.12 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.12 2.12 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.12 2.12 0 0 0 1.597-1.16z';
  const halo = 'paint-order:stroke;stroke:var(--surface);stroke-width:4px;stroke-linejoin:round;font-weight:600';
</script>

<div class="gm" bind:clientWidth={cw}>
  <svg viewBox="0 0 {W} {h}" role="img" aria-label={label} style="height:{h}px" data-testid="goal-map">
    {#each xt as t (t)}
      <line x1={lx(t)} x2={lx(t)} y1={P.t} y2={h - P.b} stroke="var(--grid)" />
      <text x={lx(t)} y={h - P.b + 16} text-anchor="middle" class="tk">{t}</text>
    {/each}
    {#each yt as t (t)}
      <line x1={P.l} x2={W - P.r} y1={ly(t)} y2={ly(t)} stroke="var(--grid)" />
      <text x={P.l - 8} y={ly(t) + 4} text-anchor="end" class="tk">{resPct(t)}</text>
    {/each}
    {#if strips?.f0}
      <rect x={lx(strips.f0[0])} y={P.t} width={lx(strips.f0[1]) - lx(strips.f0[0])} height={h - P.t - P.b} fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="3 3" />
    {/if}
    {#if strips?.sc}
      <rect x={P.l} y={ly(strips.sc[1])} width={W - P.l - P.r} height={ly(strips.sc[0]) - ly(strips.sc[1])} fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="3 3" />
    {/if}
    <path d={dots} fill="none" stroke="var(--text-muted)" stroke-opacity=".28" stroke-width="3.6" stroke-linecap="round" />
    {#if goal && (goal.f0 || goal.sc)}
      {@const x0 = lx(goal.f0 ? goal.f0[0] : dx[0])}
      {@const x1 = lx(goal.f0 ? goal.f0[1] : dx[1])}
      {@const y0 = ly(goal.sc ? goal.sc[1] : dy[1])}
      {@const y1 = ly(goal.sc ? goal.sc[0] : dy[0])}
      <rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} rx="8" fill="var(--accent-soft)" fill-opacity=".55" stroke="var(--accent-data)" stroke-width="2" stroke-dasharray="6 4" data-testid="goal-map-target" />
    {/if}
    {#if start}
      <path d="M{lx(start.f0)} {ly(start.sc) - 7}L{lx(start.f0) + 7} {ly(start.sc)}L{lx(start.f0)} {ly(start.sc) + 7}L{lx(start.f0) - 7} {ly(start.sc)}Z" fill="var(--surface)" stroke="var(--you)" stroke-width="2" />
    {/if}
    {#if you}
      {#if you.f0ci && you.scci}
        {@const a = lx(you.f0ci[0])}
        {@const b = lx(you.f0ci[1])}
        {@const t = ly(Math.min(dy[1], you.scci[1]))}
        {@const bt = ly(you.scci[0])}
        <rect x={a} y={t} width={Math.max(4, b - a)} height={Math.max(4, bt - t)} rx={Math.min(b - a, bt - t) / 2} fill="var(--you-halo)" fill-opacity=".35" stroke="var(--you)" stroke-width="1.25" stroke-dasharray="4 3" />
      {/if}
    {/if}
    {#each picks as p (p.l)}
      <circle cx={lx(p.f0)} cy={ly(p.sc)} r="11" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5" />
      <text x={lx(p.f0)} y={ly(p.sc) + 4} text-anchor="middle" style="fill:var(--text);font-weight:700;font-size:11px">{p.l}</text>
    {/each}
    {#if you}
      {@const cx = lx(you.f0)}
      {@const cy = ly(you.sc)}
      <circle {cx} {cy} r="14" fill="var(--you-halo)" />
      <path d="M{cx} {cy - 9}L{cx + 9} {cy}L{cx} {cy + 9}L{cx - 9} {cy}Z" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2.5" />
      <g transform="translate({Math.min(cx + 14, W - P.r - 44)} {Math.min(cy + 24, h - P.b - 8)})">
        <rect x="0" y="-15" width="44" height="22" rx="11" fill="var(--you)" />
        <text x="22" y="0" text-anchor="middle" style="fill:var(--you-ring);font-weight:700;font-size:12px">You</text>
      </g>
    {/if}
    <!-- stars last: never hidden under a selected voice or you (round 1 critique) -->
    {#each favs as f, i (i)}
      <g transform="translate({lx(f[0]) - 8} {ly(f[1]) - 8}) scale(.6667)" data-testid="goal-map-fav">
        <path d={STAR} fill="var(--accent-data)" stroke="var(--surface)" stroke-width="2.5" />
      </g>
    {/each}
    <text x={(P.l + W - P.r) / 2} y={h - 8} text-anchor="middle" class="ax">Pitch (Hz)</text>
    <text x={P.l} y={h - 8} class="ax">← lower</text>
    <text x={W - P.r} y={h - 8} text-anchor="end" class="ax">higher →</text>
    <g transform="translate(13 {(P.t + h - P.b) / 2}) rotate(-90)"><text text-anchor="middle" class="ax">Resonance</text></g>
    <text x={P.l + 6} y={P.t + 14} style={halo} class="ax2">↑ brighter</text>
    <text x={P.l + 6} y={h - P.b - 8} style={halo} class="ax2">↓ darker</text>
  </svg>
</div>

<style>
  .gm {
    width: 100%;
  }
  svg {
    display: block;
    width: 100%;
    overflow: visible;
  }
  text {
    font-family: var(--font-sans);
    font-size: 12px;
    fill: var(--text-muted);
  }
  .ax {
    font-weight: 600;
    fill: var(--text);
  }
  .ax2 {
    fill: var(--text);
  }
</style>
