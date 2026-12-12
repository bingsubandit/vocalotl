<script lang="ts">
  import { scaleLinear, scaleLog } from 'd3-scale';
  import type { Bands } from '../lib/bands';

  // One horizontal strip for one measure: the middle 80% (faint) and middle half (stronger) of the reference
  // Female and Male speakers on two rows, and your value as an ink diamond with its 95% whisker on a third row.
  // Marks follow the dataviz anatomy: bars at most 24 px thick with rounded ends, hairline axis, a 2 px surface ring
  // on the marker. Colour is backed by the row labels and the text summary in the aria-label.
  let {
    name,
    unit = '',
    value,
    ci,
    female,
    male,
    log = false,
    digits = 0,
  }: {
    name: string;
    unit?: string;
    value: number;
    ci: [number, number] | null;
    female: Bands | null;
    male: Bands | null;
    log?: boolean;
    digits?: number;
  } = $props();
  const fmt = (v: number) => v.toFixed(digits);
  const W = 320;
  const GUT = 54;
  const H = 86;
  const lo = $derived(
    Math.min(
      female?.p10 ?? Infinity,
      male?.p10 ?? Infinity,
      ci?.[0] ?? value,
      value,
    ),
  );
  const hi = $derived(
    Math.max(
      female?.p90 ?? -Infinity,
      male?.p90 ?? -Infinity,
      ci?.[1] ?? value,
      value,
    ),
  );
  const x = $derived(
    log
      ? scaleLog()
          .domain([lo / 1.12, hi * 1.12])
          .range([GUT, W - 10])
      : scaleLinear()
          .domain([lo - (hi - lo) * 0.06, hi + (hi - lo) * 0.06])
          .range([GUT, W - 10]),
  );
  const ticks = $derived(
    log
      ? [70, 100, 150, 200, 300, 400].filter((t) => {
          const [a, b] = x.domain();
          return t > a * 1.05 && t < b / 1.05;
        })
      : x.ticks(4),
  );
  const rows = $derived(
    [
      { b: female, y: 14, name: 'Female', color: 'var(--female)' },
      { b: male, y: 34, name: 'Male', color: 'var(--male)' },
    ].filter((r) => r.b),
  );
  const summary = $derived(
    `${name}: you ${fmt(value)}${unit}${ci ? `, 95% range ${fmt(ci[0])} to ${fmt(ci[1])}` : ''}. Middle half of ` +
      rows
        .map(
          (r) =>
            `${r.name.toLowerCase()} reference speakers ${fmt(r.b!.p25)} to ${fmt(r.b!.p75)}`,
        )
        .join(', ') +
      '.',
  );
</script>

<svg
  class="strip"
  viewBox="0 0 {W} {H}"
  role="img"
  aria-label={summary}
  data-testid="strip"
>
  {#each ticks as t (t)}
    <line class="grid" x1={x(t)} x2={x(t)} y1="6" y2="62" />
    <text class="tick" x={x(t)} y={H - 6} text-anchor="middle">{t}</text>
  {/each}
  {#each rows as r (r.name)}
    <text class="lab" x="0" y={r.y + 4}>{r.name}</text>
    <rect
      class="wash"
      x={x(r.b!.p10)}
      y={r.y - 5}
      width={x(r.b!.p90) - x(r.b!.p10)}
      height="10"
      rx="4"
      fill={r.color}
    />
    <rect
      class="core"
      x={x(r.b!.p25)}
      y={r.y - 5}
      width={x(r.b!.p75) - x(r.b!.p25)}
      height="10"
      rx="4"
      fill={r.color}
    />
    <line
      class="med"
      x1={x(r.b!.p50)}
      x2={x(r.b!.p50)}
      y1={r.y - 5}
      y2={r.y + 5}
      stroke="var(--surface)"
    />
  {/each}
  <text class="lab you" x="0" y="54">You</text>
  {#if ci}
    <line class="whisker" x1={x(ci[0])} x2={x(ci[1])} y1="50" y2="50" />
    <line class="cap" x1={x(ci[0])} x2={x(ci[0])} y1="45" y2="55" />
    <line class="cap" x1={x(ci[1])} x2={x(ci[1])} y1="45" y2="55" />
  {/if}
  <path
    class="me"
    transform="translate({x(value)} 50)"
    d="M0 -7 L7 0 L0 7 L-7 0 Z"
  />
</svg>

<style>
  .strip {
    display: block;
    width: 100%;
    height: auto;
    max-width: 20rem;
    overflow: visible;
  }
  .grid {
    stroke: var(--border-soft);
    stroke-width: 1;
  }
  .tick,
  .lab {
    font-size: var(--text-sm);
    fill: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }
  .you {
    fill: var(--text);
    font-weight: 600;
  }
  .wash {
    opacity: 0.2;
  }
  .core {
    opacity: 0.55;
  }
  .med {
    stroke-width: 2;
  }
  .whisker,
  .cap {
    stroke: var(--text);
    stroke-width: 2;
    stroke-linecap: round;
  }
  .me {
    fill: var(--text);
    stroke: var(--surface);
    stroke-width: 2;
    stroke-linejoin: round;
    paint-order: stroke;
  }
</style>
