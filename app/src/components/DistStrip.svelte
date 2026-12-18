<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  import { scaleLinear, scaleLog } from 'd3-scale';
  import { kde } from '../lib/kde';
  import type { Bands } from '../lib/bands';
  import type { Reference } from '../lib/reference';

  // One measure against the reference voices: the Female density above the axis, the Male density mirrored below it
  // (kernel density, Silverman bandwidth; pitch on a log axis), the middle half of each as a thick bar, and your value
  // as an ink diamond with its 95% range and a line across both. Colour is backed by the legend of the card and by the
  // text in aria-label; shapes are the same as on the map.
  let {
    metric,
    reference,
    value,
    ci,
    female,
    male,
    label,
    p90,
    labels = false,
  }: {
    metric: 'f0' | 'scale';
    reference: Reference | null;
    value: number;
    ci: [number, number] | null;
    female: Bands | null;
    male: Bands | null;
    label: string;
    /** Upper range of the pitch (9 in 10 voiced moments are below it): a short tick on the axis. */
    p90?: number | null;
    /** Draw "Female" and "Male" at their ridges (the result and session pages). */
    labels?: boolean;
  } = $props();

  // drawn at the width it is shown at, so the text is a real 11 px
  let W = $state(320);
  const A = 36; // half height of a ridge
  const MID = $derived(labels ? 62 : 44);
  const H = $derived(MID + A + (labels ? 48 : 38));
  const PAD = 8;
  const log = $derived(metric === 'f0');
  const dom = $derived.by(() => {
    const d = log ? [80, 320] : [0.78, 1.32];
    const lo = Math.min(d[0], ci?.[0] ?? value, value);
    const hi = Math.max(d[1], ci?.[1] ?? value, value, p90 ?? value);
    return [lo, hi] as [number, number];
  });
  const x = $derived(
    (log ? scaleLog() : scaleLinear()).domain(dom).range([PAD, W - PAD]),
  );
  const grid = $derived(
    Array.from({ length: 81 }, (_, i) =>
      log
        ? dom[0] * Math.pow(dom[1] / dom[0], i / 80)
        : dom[0] + ((dom[1] - dom[0]) * i) / 80,
    ),
  );
  const dens = (g: 'F' | 'M') => {
    if (!reference) return grid.map(() => 0);
    const vals = reference[metric].filter((_, i) => reference.label[i] === g);
    // pitch is smoothed on the log axis, where its distribution is symmetric
    return log ? kde(vals.map(Math.log), grid.map(Math.log)) : kde(vals, grid);
  };
  const dF = $derived(dens('F'));
  const dM = $derived(dens('M'));
  const peak = $derived(Math.max(1e-9, ...dF, ...dM));
  const ridge = (d: number[], sgn: -1 | 1) =>
    `M${x(grid[0])} ${MID + sgn * 3}` +
    d
      .map(
        (v, i) =>
          `L${x(grid[i]).toFixed(1)} ${(MID + sgn * (3 + (v / peak) * (A - 3))).toFixed(1)}`,
      )
      .join('') +
    `L${x(grid[80])} ${MID + sgn * 3}Z`;
  // the tick sets of the mockup: five or six labels when the strip is wide enough, three or four when narrow
  const ticks = $derived(
    log
      ? W < 420
        ? [100, 150, 200, 300]
        : [100, 150, 200, 250, 300]
      : W < 420
        ? [0.8, 1.0, 1.2]
        : [0.8, 0.9, 1.0, 1.1, 1.2, 1.3],
  );
  // the group name sits at the median of its ridge, moved aside when your marker is there
  const labelX = (g: Bands | null) => {
    if (!g) return null;
    let v = x(g.p50);
    if (Math.abs(v - x(value)) < 40) v = x(value) + (v < x(value) ? -44 : 44);
    return v;
  };
  const fmt = (v: number) => (log ? v.toFixed(0) : String(resPct(v)));
  const summary = $derived(
    `${label}: you ${fmt(value)}${ci ? `, 95% range ${fmt(ci[0])} to ${fmt(ci[1])}` : ''}. Middle half of ` +
      [
        female &&
          `female comparison voices ${fmt(female.p25)} to ${fmt(female.p75)}`,
        male && `male comparison voices ${fmt(male.p25)} to ${fmt(male.p75)}`,
      ]
        .filter(Boolean)
        .join(', ') +
      '.' +
      (p90 && Number.isFinite(p90) ? ` Upper range (p90) ${fmt(p90)}.` : ''),
  );
</script>

<div class="wrap" bind:clientWidth={W}>
  <svg
    class="dist"
    width={W}
    height={H}
    viewBox="0 0 {W} {H}"
    role="img"
    aria-label={summary}
    data-testid="dist-strip"
  >
    {#each ticks as t (t)}
      <line class="gl" x1={x(t)} x2={x(t)} y1={MID - A - 4} y2={MID + A + 4} />
      <text class="tick" x={x(t)} y={H - 4} text-anchor="middle"
        >{log ? t : resPct(t)}</text
      >
    {/each}
    {#if reference}
      <path
        d={ridge(dF, -1)}
        fill="var(--female-band)"
        stroke="var(--female)"
        stroke-width="1.5"
      />
      <path
        d={ridge(dM, 1)}
        fill="var(--male-band)"
        stroke="var(--male)"
        stroke-width="1.5"
      />
    {/if}
    {#if female}
      <line
        x1={x(female.p25)}
        x2={x(female.p75)}
        y1={MID - 3}
        y2={MID - 3}
        stroke="var(--female)"
        stroke-width="4"
        stroke-linecap="round"
      />
    {/if}
    {#if male}
      <line
        x1={x(male.p25)}
        x2={x(male.p75)}
        y1={MID + 3}
        y2={MID + 3}
        stroke="var(--male)"
        stroke-width="4"
        stroke-linecap="round"
      />
    {/if}
    <line class="ax" x1={PAD} x2={W - PAD} y1={MID} y2={MID} />
    {#if ci}
      <rect
        x={x(ci[0])}
        y={MID - 7}
        width={Math.max(0, x(ci[1]) - x(ci[0]))}
        height="14"
        rx="7"
        fill="var(--you-halo)"
      />
    {/if}
    <line
      x1={x(value)}
      x2={x(value)}
      y1={MID - A - 4}
      y2={MID + A + 4}
      stroke="var(--you)"
      stroke-width="1.5"
    />
    {#if labels}
      {@const fx = labelX(female)}
      {@const mx = labelX(male)}
      {#if fx !== null}
        <text
          class="glabel"
          x={fx}
          y={MID - A - 10}
          text-anchor="middle"
          fill="var(--female-text)"
          >Female</text
        >
      {/if}
      {#if mx !== null}
        <text
          class="glabel"
          x={mx}
          y={MID + A + 20}
          text-anchor="middle"
          fill="var(--male-text)"
          >Male</text
        >
      {/if}
    {/if}
    {#if p90 && Number.isFinite(p90)}
      <line
        class="p90"
        x1={x(p90)}
        x2={x(p90)}
        y1={MID - 9}
        y2={MID + 9}
        data-testid="p90-tick"
      />
      <text class="tick" x={x(p90) + 6} y={MID + 27}>p90</text>
    {/if}
    <path
      d="M{x(value)} {MID - 8}L{x(value) + 8} {MID}L{x(value)} {MID + 8}L{x(value) - 8} {MID}Z"
      fill="var(--you)"
      stroke="var(--you-ring)"
      stroke-width="2"
    />
  </svg>
</div>

<style>
  .wrap {
    width: 100%;
  }
  .dist {
    display: block;
  }
  .gl {
    stroke: var(--grid);
    stroke-width: 1;
  }
  .ax {
    stroke: var(--axis);
    stroke-width: 1;
  }
  .p90 {
    stroke: var(--text);
    stroke-width: 2;
  }
  .glabel {
    font-size: 12px;
    font-weight: 600;
  }
  .tick {
    fill: var(--text-muted);
    font-size: 11px;
  }
</style>
