<script module lang="ts">
  export interface Pt {
    t: number;
    v: number;
    lo: number;
    hi: number;
  }
</script>

<script lang="ts">
  import { scaleLinear } from 'd3-scale';

  // Resonance over sessions, oldest to newest, with each 95% range as a faint band. One point alone shows a ghosted
  // line: a trend needs a second session. 2 px line, end dot with a surface ring (dataviz marks).
  let {
    points,
    label,
    testid = 'sparkline',
    showBand = true,
  }: {
    points: Pt[];
    label: string;
    testid?: string;
    /** The faint 95% range band behind the line (off for the compact Home version). */
    showBand?: boolean;
  } = $props();
  const W = 280;
  const H = 72;
  const P = 10;
  const ghost = $derived(points.length < 2);
  const xs = $derived(
    scaleLinear()
      .domain(
        points.length > 1 ? [points[0].t, points[points.length - 1].t] : [0, 1],
      )
      .range([P, W - P]),
  );
  const ys = $derived(
    scaleLinear()
      .domain([
        points.length
          ? Math.min(...points.map((p) => (showBand ? p.lo : p.v)))
          : 0,
        points.length
          ? Math.max(...points.map((p) => (showBand ? p.hi : p.v)))
          : 1,
      ])
      .nice()
      .range([H - P, P]),
  );
  const px = (p: Pt, i: number) =>
    points.length > 1 ? xs(p.t) : i ? W - P : W / 2;
  const line = $derived(
    points.map((p, i) => `${i ? 'L' : 'M'}${px(p, i)} ${ys(p.v)}`).join(' '),
  );
  const band = $derived(
    points.length > 1
      ? points
          .map((p, i) => `${i ? 'L' : 'M'}${px(p, i)} ${ys(p.hi)}`)
          .join(' ') +
          [...points]
            .reverse()
            .map((p, i) => `L${px(p, points.length - 1 - i)} ${ys(p.lo)}`)
            .join(' ') +
          'Z'
      : '',
  );
  const last = $derived(points[points.length - 1]);
</script>

<svg
  class="spark"
  viewBox="0 0 {W} {H}"
  role="img"
  aria-label={label}
  data-testid={testid}
>
  {#if ghost}
    <path
      class="ghost"
      d="M{P} {H * 0.65} C{W * 0.3} {H * 0.7} {W * 0.5} {H * 0.35} {W - P} {H * 0.3}"
    />
  {:else}
    {#if showBand}
      <path class="band" d={band} />
    {/if}
    <path class="trend" d={line} />
  {/if}
  {#if last}
    <circle
      class="end"
      cx={px(last, points.length - 1)}
      cy={ys(last.v)}
      r="5"
    />
  {/if}
</svg>

<style>
  .spark {
    display: block;
    width: 100%;
    max-width: 24rem;
    height: auto;
  }
  .trend,
  .ghost {
    fill: none;
    stroke: var(--accent);
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .ghost {
    opacity: 0.3;
    stroke-dasharray: 2 6;
  }
  .band {
    fill: var(--accent);
    opacity: 0.12;
  }
  .end {
    fill: var(--accent);
    stroke: var(--surface);
    stroke-width: 2;
  }
</style>
