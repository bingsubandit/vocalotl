<script lang="ts">
  import { Tween } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';
  import { tweenMs } from '../lib/motion';
  import {
    xScale,
    yScale,
    type Band,
    type Kind,
    type Pt,
  } from '../lib/progress';

  // One time chart of the Progress page. Two of them are stacked and share the date axis (the same `domain`, the
  // same margins, the date labels on the lower one) and the selected session. Each session is a dot with a vertical
  // bar for its 95% range; the baseline is a dashed line, the target a tinted band with its own label, a flagged
  // session is a hollow ring (shape, not only colour), a method change is a dotted break. Hover, tap, focus and the
  // arrow keys select a session and show its numbers.
  let {
    kind,
    title,
    unit,
    digits,
    pts,
    domain,
    baseline,
    target,
    breaks,
    axis,
    selected = $bindable(null),
    origin = $bindable(null),
    flagNote,
  }: {
    kind: Kind;
    title: string;
    unit: string;
    digits: number;
    pts: Pt[];
    domain: [number, number];
    baseline: number | null;
    target: Band | null;
    breaks: number[];
    axis: boolean;
    selected: string | null;
    /** Which chart the user is working in: only that one shows the tooltip (both show the guide line). */
    origin: Kind | null;
    /** Short text for flagged points (resonance chart). */
    flagNote?: string;
  } = $props();

  const ML = 46;
  const MR = 64;
  const MT = 14;
  const PH = 150;
  const MB = $derived(axis ? 30 : 8);
  let w = $state(320);
  const pw = $derived(Math.max(100, w - ML - MR));
  const x = $derived(xScale(domain, 0, pw));
  const y = $derived(
    yScale(kind, pts, [...(baseline ? [baseline] : []), ...(target ?? [])], PH),
  );
  const f = (v: number) => v.toFixed(digits);

  // The target band eases to its new edges when you change it.
  const tlo = new Tween(NaN, { easing: cubicOut });
  const thi = new Tween(NaN, { easing: cubicOut });
  $effect(() => {
    const t = target;
    if (!t) return;
    const first = !Number.isFinite(tlo.current);
    const d = first ? 0 : tweenMs(320);
    void tlo.set(t[0], { duration: d });
    void thi.set(t[1], { duration: d });
  });
  const tband = $derived(
    target && Number.isFinite(tlo.current)
      ? { lo: tlo.current, hi: thi.current }
      : target
        ? { lo: target[0], hi: target[1] }
        : null,
  );

  // The labels sit right of the plot; the Target label moves off the Baseline label when the two would touch.
  const targetLabY = $derived.by(() => {
    if (!tband) return 0;
    const mid = (y.scale(tband.hi) + y.scale(tband.lo)) / 2;
    if (!baseline) return mid;
    const b = y.scale(baseline);
    return Math.abs(mid - b) < 16 ? (mid <= b ? b - 16 : b + 16) : mid;
  });
  const line = $derived(
    pts.map((p, i) => `${i ? 'L' : 'M'}${x(p.t)} ${y.scale(p.v)}`).join(' '),
  );
  const xticks = $derived(x.ticks(Math.max(2, Math.floor(pw / 90))));
  const xfmt = $derived(x.tickFormat());
  const sel = $derived(pts.find((p) => p.id === selected) ?? null);
  const tipOn = $derived(sel !== null && origin === kind);
  const dateStr = (t: number) =>
    new Date(t).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  const rangeStr = (p: Pt) =>
    p.lo !== null && p.hi !== null
      ? ` (95% range ${f(p.lo)} to ${f(p.hi)})`
      : '';
  const summary = (p: Pt) =>
    `${dateStr(p.t)}: ${title.toLowerCase()} ${f(p.v)}${unit ? ` ${unit}` : ''}${rangeStr(p)}.${p.flag && flagNote ? ` ${flagNote}` : ''}`;

  let pointer: 'mouse' | 'touch' = 'mouse';
  function nearest(clientX: number, el: Element): Pt | null {
    const r = el.getBoundingClientRect();
    const px = clientX - r.left - ML;
    let best: Pt | null = null;
    let bd = Infinity;
    for (const p of pts) {
      const d = Math.abs(x(p.t) - px);
      if (d < bd) {
        bd = d;
        best = p;
      }
    }
    return best;
  }
  function onmove(e: PointerEvent) {
    pointer = e.pointerType === 'mouse' ? 'mouse' : 'touch';
    if (pointer === 'mouse') {
      selected = nearest(e.clientX, e.currentTarget as Element)?.id ?? null;
      origin = kind;
    }
  }
  function ondown(e: PointerEvent) {
    pointer = e.pointerType === 'mouse' ? 'mouse' : 'touch';
    selected = nearest(e.clientX, e.currentTarget as Element)?.id ?? null;
    origin = kind;
  }
  function onleave() {
    if (pointer === 'mouse') selected = null;
  }
  function onkey(e: KeyboardEvent) {
    const i = sel ? pts.indexOf(sel) : -1;
    let j: number | null = null;
    if (e.key === 'ArrowRight') j = Math.min(pts.length - 1, i + 1);
    else if (e.key === 'ArrowLeft')
      j = Math.max(0, i < 0 ? pts.length - 1 : i - 1);
    else if (e.key === 'Home') j = 0;
    else if (e.key === 'End') j = pts.length - 1;
    else if (e.key === 'Escape') {
      selected = null;
      return;
    }
    if (j === null) return;
    e.preventDefault();
    selected = pts[j]?.id ?? null;
    origin = kind;
  }
  const label = $derived(
    `${title} over time, ${pts.length} sessions. Use the left and right arrow keys to move between sessions.`,
  );
  const tipX = $derived(
    sel ? Math.min(w - 100, Math.max(100, ML + x(sel.t))) : 0,
  );
  const tipY = $derived(sel ? MT + y.scale(sel.v) : 0);
  const below = $derived(tipY < 90);
</script>

<div class="chart" bind:clientWidth={w} data-testid="chart-{kind}">
  <h3 class="ct">
    {title}<span class="small muted unit">{unit ? `(${unit})` : ''}</span>
  </h3>
  <!-- A focusable group: the arrow keys move between sessions (one tab stop per chart, not one per dot). -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="plot"
    role="group"
    tabindex="0"
    aria-label={label}
    onkeydown={onkey}
  >
    <svg
      width={w}
      height={MT + PH + MB}
      role="presentation"
      onpointermove={onmove}
      onpointerdown={ondown}
      onpointerleave={onleave}
    >
      <g transform="translate({ML} {MT})">
        {#each y.ticks as t (t)}
          <line class="grid" x1="0" x2={pw} y1={y.scale(t)} y2={y.scale(t)} />
          <text class="tick" x="-8" y={y.scale(t)} text-anchor="end" dy="0.32em"
            >{kind === 'scale' ? t.toFixed(2) : t}</text
          >
        {/each}
        {#if tband}
          <rect
            class="target"
            data-testid="target-{kind}"
            x="0"
            width={pw}
            y={y.scale(tband.hi)}
            height={Math.max(1, y.scale(tband.lo) - y.scale(tband.hi))}
          />
          <text
            class="lab target-lab"
            x={pw - 4}
            y={y.scale(tband.hi) + 14}
            text-anchor="end"
            >Target</text
          >
        {/if}
        {#if baseline}
          <line
            class="base"
            x1="0"
            x2={pw}
            y1={y.scale(baseline)}
            y2={y.scale(baseline)}
          />
          <text class="lab" x={pw + 8} y={y.scale(baseline)} dy="0.32em"
            >Baseline</text
          >
        {/if}
        {#each breaks as b, i (b)}
          <line class="brk" x1={x(b)} x2={x(b)} y1="0" y2={PH} />
          {#if i === 0}
            <text class="lab" x={x(b) + 4} y="11">Method updated</text>
          {/if}
        {/each}
        {#if sel}
          <line class="guide" x1={x(sel.t)} x2={x(sel.t)} y1="0" y2={PH} />
        {/if}
        <path class="trend" d={line} pathLength="1" />
        {#each pts as p, i (p.id)}
          <g
            class="pt"
            class:sel={p.id === selected}
            style:--i={Math.min(i, 12)}
            data-testid="pt-{kind}"
            data-flag={p.flag ? 'true' : 'false'}
          >
            {#if p.lo !== null && p.hi !== null}
              <line
                class="bar"
                x1={x(p.t)}
                x2={x(p.t)}
                y1={y.scale(p.hi)}
                y2={y.scale(p.lo)}
              />
            {/if}
            <circle
              class="dot"
              class:hollow={p.flag}
              cx={x(p.t)}
              cy={y.scale(p.v)}
              r={p.flag ? 6 : 5}
            />
          </g>
        {/each}
        {#if axis}
          <line class="axis" x1="0" x2={pw} y1={PH} y2={PH} />
          {#each xticks as t (+t)}
            <text class="tick" x={x(+t)} y={PH + 18} text-anchor="middle"
              >{xfmt(t)}</text
            >
          {/each}
        {/if}
      </g>
    </svg>
    {#if sel && tipOn}
      <div
        class="tip"
        class:below
        role="status"
        data-testid="tip-{kind}"
        style:left="{tipX}px"
        style:top="{tipY + (below ? 14 : -10)}px"
      >
        <strong class="num">{dateStr(sel.t)}</strong>
        <span class="num"
          >{f(sel.v)}{unit ? ` ${unit}` : ''}{rangeStr(sel)}</span
        >
        {#if sel.flag && flagNote}
          <span class="small">{flagNote}</span>
        {/if}
      </div>
    {/if}
  </div>
</div>

<style>
  .chart {
    position: relative;
    min-width: 0;
  }
  .ct {
    margin: 0 0 var(--space-1);
    font-size: var(--text-md);
  }
  .unit {
    margin-left: var(--space-1);
    font-weight: 400;
  }
  .plot {
    position: relative;
    border-radius: var(--radius-md);
    touch-action: pan-y;
  }
  .plot:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
  svg {
    display: block;
    overflow: visible;
  }
  .grid {
    stroke: var(--border-soft);
    stroke-width: 1;
  }
  .axis {
    stroke: var(--axis);
    stroke-width: 1;
  }
  .tick,
  .lab {
    font-size: var(--text-sm);
    fill: var(--text-muted);
  }
  .lab {
    /* a surface halo keeps a label readable where it crosses a line or a dot */
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 4px;
    stroke-linejoin: round;
  }
  .target {
    fill: var(--accent);
    opacity: 0.14;
  }
  .target-lab {
    fill: var(--accent);
    font-weight: 600;
  }
  .base {
    stroke: var(--text-muted);
    stroke-width: 1.5;
    stroke-dasharray: 5 4;
  }
  .brk {
    stroke: var(--text-muted);
    stroke-width: 1.5;
    stroke-dasharray: 1 4;
    stroke-linecap: round;
  }
  .guide {
    stroke: var(--text-muted);
    stroke-width: 1;
  }
  .trend {
    fill: none;
    stroke: var(--accent);
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
    opacity: 0.6;
    stroke-dasharray: 1;
    animation: draw var(--dur-3) var(--ease) backwards;
  }
  @keyframes draw {
    from {
      stroke-dashoffset: 1;
    }
  }
  .bar {
    stroke: var(--accent);
    stroke-width: 8;
    stroke-linecap: round;
    opacity: 0.4;
  }
  .dot {
    fill: var(--accent);
    stroke: var(--surface);
    stroke-width: 2;
    transform-box: fill-box;
    transform-origin: center;
    transition: transform var(--dur-1) var(--ease);
  }
  .dot.hollow {
    fill: var(--surface);
    stroke: var(--accent);
    stroke-width: 3;
  }
  .pt {
    animation: pop var(--dur-3) var(--ease) backwards;
    animation-delay: calc(var(--i) * 30ms);
  }
  .pt.sel .dot {
    transform: scale(1.5);
  }
  @keyframes pop {
    from {
      opacity: 0;
      transform: translateY(6px);
    }
  }
  .tip {
    position: absolute;
    z-index: 3;
    transform: translate(-50%, -100%);
    display: grid;
    gap: 2px;
    width: max-content;
    max-width: min(15rem, 70vw);
    padding: var(--space-2) var(--space-3);
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-md);
    box-shadow: var(--elev-2);
    font-size: var(--text-sm);
    pointer-events: none;
    animation: fade var(--dur-1) var(--ease);
  }
  .tip.below {
    transform: translate(-50%, 0);
  }
  @keyframes fade {
    from {
      opacity: 0;
    }
  }
</style>
