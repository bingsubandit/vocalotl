<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  import type { Component } from 'svelte';
  import { Tween } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import { tweenMs } from '../lib/motion';
  import type { Spread } from '../lib/bands';
  import {
    timeAxis,
    xScale,
    yScale,
    type Band,
    type Kind,
    type Pt,
  } from '../lib/progress';

  // One time chart card of the Progress page (design v3, mockups/progress.html). Two are stacked and share the date axis
  // (the same `domain`, the same margins) and the hovered or focused session: a guide line and a ring on both, one card
  // with both values on the chart being used. Each session is a dot with a vertical capsule for its 95% range; the start
  // is a dashed line, the target a tinted band with dotted edges. The right margin names
  // Start and Target and shows the typical female
  // (circle) and male (triangle) range of the reference voices. Hover, tap, focus and the arrow keys select a session;
  // a click, a second tap or Enter opens it.
  let {
    kind,
    title,
    icon: Icon,
    sub,
    unit,
    digits,
    pts,
    domain,
    baseline,
    target,
    female = null,
    male = null,
    other = new Set<string>(),
    faint = [],
    selected = $bindable(null),
    origin = $bindable(null),
    tipOf,
    onopen,
  }: {
    kind: Kind;
    title: string;
    icon: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    sub: string;
    unit: string;
    digits: number;
    pts: Pt[];
    domain: [number, number];
    baseline: number | null;
    target: Band | null;
    female?: Spread | null;
    male?: Spread | null;
    /** Sessions recorded on another microphone or setup than the latest: drawn hollow and dashed. */
    other?: Set<string>;
    /** Sessions of another text: faint dashed squares, never joined and not opened (not compared with these). */
    faint?: Pt[];
    selected: string | null;
    /** Which chart the user is working in: only that one shows the card (both show the guide line). */
    origin: Kind | null;
    /** The card of a session: its line of text, and both values. */
    tipOf: (
      id: string,
    ) => {
      when: string;
      items: { label: string; value: string; range: string }[];
    } | null;
    onopen: (id: string) => void;
  } = $props();

  let w = $state(320);
  const phone = $derived(w < 500);
  const ML = $derived(phone ? 40 : 52);
  const MR = $derived(phone ? 82 : 86);
  const MT = 14;
  const MB = 30;
  const H = $derived(w < 640 ? 200 : 230);
  const PH = $derived(H - MT - MB);
  const pw = $derived(Math.max(100, w - ML - MR));
  const x = $derived(xScale(domain, 0, pw));
  const y = $derived(
    yScale(
      kind,
      pts,
      [
        ...(baseline ? [baseline] : []),
        ...(target ?? []),
        ...faint.map((p) => p.v),
      ],
      PH,
    ),
  );
  const f = (v: number) =>
    kind === 'scale' ? String(resPct(v)) : v.toFixed(digits);
  const ys = (v: number) => y.scale(v);
  const clamp = (v: number) => Math.max(0, Math.min(PH, v));

  // The target band eases to its new edges when you change it.
  const tlo = new Tween(NaN, { easing: cubicOut });
  const thi = new Tween(NaN, { easing: cubicOut });
  $effect(() => {
    const t = target;
    if (!t) return;
    const first = !Number.isFinite(tlo.current);
    const d = first ? 0 : tweenMs(450);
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
  const bandTop = $derived(tband ? clamp(ys(tband.hi)) : 0);
  const bandBot = $derived(tband ? clamp(ys(tband.lo)) : 0);

  // Labels in the right margin: the Target label moves off the Start label when the two would touch.
  const startY = $derived(baseline ? ys(baseline) : 0);
  const LAB_GAP = 20;
  const labInside = (v: number) => Math.min(PH - 6, Math.max(6, v));
  const targetLabY = $derived.by(() => {
    if (!tband) return 0;
    const mid = labInside((bandTop + bandBot) / 2);
    if (!baseline) return mid;
    const s = labInside(startY);
    if (Math.abs(mid - s) >= LAB_GAP) return mid;
    // too close: the Target label steps away from Start, to the other side when there is no room
    const away = mid <= s ? s - LAB_GAP : s + LAB_GAP;
    return away < 6 || away > PH - 6 ? (mid <= s ? s + LAB_GAP : s - LAB_GAP) : away;
  });
  const startLabY = $derived(labInside(startY));
  const mx = $derived(pw + 14);
  const line = $derived(
    pts.map((p, i) => `${i ? 'L' : 'M'}${x(p.t)} ${ys(p.v)}`).join(' '),
  );
  const axis = $derived(timeAxis(domain, pw));
  const sel = $derived(pts.find((p) => p.id === selected) ?? null);
  const tipOn = $derived(sel !== null && origin === kind);
  const card = $derived(sel ? tipOf(sel.id) : null);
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
    `${dateStr(p.t)}: ${title.toLowerCase()} ${f(p.v)}${unit ? ` ${unit}` : ''}${rangeStr(p)}.`;

  let pointer = $state<'mouse' | 'touch'>('mouse');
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
    const p = nearest(e.clientX, e.currentTarget as Element);
    // a second tap on the session that is already selected opens it
    if (pointer === 'touch' && p && p.id === selected && origin === kind)
      onopen(p.id);
    selected = p?.id ?? null;
    origin = kind;
  }
  function onclick() {
    if (pointer === 'mouse' && sel) onopen(sel.id);
  }
  function onleave() {
    if (pointer === 'mouse') selected = null;
  }
  function onfocus(e: FocusEvent) {
    // a keyboard focus shows the crosshair and card straight away: the selected session if there is one, else the latest
    if (pts.length && (e.currentTarget as Element).matches(':focus-visible')) {
      if (!selected || !pts.some((p) => p.id === selected))
        selected = pts[pts.length - 1].id;
      origin = kind;
    }
  }
  function onkey(e: KeyboardEvent) {
    const i = sel ? pts.indexOf(sel) : -1;
    let j: number | null = null;
    if (e.key === 'ArrowRight') j = Math.min(pts.length - 1, i + 1);
    else if (e.key === 'ArrowLeft')
      j = Math.max(0, i < 0 ? pts.length - 1 : i - 1);
    else if (e.key === 'Home') j = 0;
    else if (e.key === 'End') j = pts.length - 1;
    else if (e.key === 'Enter' && sel) {
      e.preventDefault();
      onopen(sel.id);
      return;
    } else if (e.key === 'Escape') {
      selected = null;
      return;
    }
    if (j === null) return;
    e.preventDefault();
    selected = pts[j]?.id ?? null;
    origin = kind;
  }
  const label = $derived(
    `${title} over time, ${pts.length} sessions. Left and right arrow keys move between sessions; Enter opens the selected one.${sel ? ` ${summary(sel)}` : ''}`,
  );
  // The card sits left of the hovered point (right of it near the left edge), under the dot, never over it.
  const tipX = $derived(sel ? ML + x(sel.t) : 0);
  const tipY = $derived(sel ? MT + ys(sel.v) : 0);
  let tipW = $state(240);
  const tipLeft = $derived(tipX > w / 2);
  // left edge of the card: beside the point, kept inside the chart's width
  const tipPos = $derived(
    Math.max(0, Math.min(w - tipW, tipLeft ? tipX - 14 - tipW : tipX + 14)),
  );
  const tipAbove = $derived(tipY + 18 + 120 > H + 40);
  const glyph = (cx: number, cy: number, r: number) =>
    `M${cx} ${cy - r}L${cx + r * 0.95} ${cy + r * 0.7}L${cx - r * 0.95} ${cy + r * 0.7}Z`;
</script>

<section
  class="card chartcard"
  aria-labelledby="ch-{kind}"
  data-testid="chart-{kind}"
>
  <div class="card-head">
    <span class="ico"><Icon size={16} aria-hidden="true" /></span>
    <h2 id="ch-{kind}">{title}</h2>
    <span class="xs muted">{sub}</span>
  </div>
  <!-- A focusable group: the arrow keys move between sessions (one tab stop per chart, not one per dot). -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="plot"
    class:link={!!sel}
    role="group"
    tabindex="0"
    aria-label={label}
    onkeydown={onkey}
    {onfocus}
    bind:clientWidth={w}
  >
    <svg
      width={w}
      height={H}
      role="presentation"
      onpointermove={onmove}
      onpointerdown={ondown}
      onpointerleave={onleave}
      {onclick}
    >
      <g transform="translate({ML} {MT})">
        {#each y.ticks as t (t)}
          <line class="gl" x1="0" x2={pw} y1={ys(t)} y2={ys(t)} />
          <text class="tick" x="-8" y={ys(t)} text-anchor="end" dy="0.32em"
            >{kind === 'scale' ? resPct(t) : t}</text
          >
        {/each}
        {#each axis as a (a.t)}
          {#if a.line}
            <line class="gl" x1={x(a.t)} x2={x(a.t)} y1="0" y2={PH} />
          {/if}
          <text class="tick" x={x(a.t) + 4} y={PH + 20}>{a.label}</text>
        {/each}
        {#if tband}
          <rect
            class="target"
            data-testid="target-{kind}"
            x="0"
            width={pw}
            y={bandTop}
            height={Math.max(1, bandBot - bandTop)}
          />
          <line class="tedge" x1="0" x2={pw} y1={bandTop} y2={bandTop} />
          <line class="tedge" x1="0" x2={pw} y1={bandBot} y2={bandBot} />
        {/if}
        {#if baseline}
          <line class="base" x1="0" x2={pw} y1={startY} y2={startY} />
        {/if}
        {#each [{ g: female, off: 0, c: 'female' }, { g: male, off: 12, c: 'male' }] as r (r.c)}
          {#if r.g}
            {@const lo = ys(r.g.p75) > PH}
            {@const hi = ys(r.g.p25) < 0}
            {#if lo || hi}
              {@const yy = lo ? PH - 4 : 4}
              {@const d = lo ? 1 : -1}
              <path
                class="chev"
                d="M{mx + r.off - 5} {yy - 5 * d}L{mx + r.off} {yy}L{mx +
                  r.off +
                  5} {yy - 5 * d}"
                stroke="var(--{r.c})"
              />
            {:else}
              <line
                class="thin"
                x1={mx + r.off}
                x2={mx + r.off}
                y1={clamp(ys(r.g.p95))}
                y2={clamp(ys(r.g.p05))}
                stroke="var(--{r.c})"
              />
              <line
                class="thick"
                x1={mx + r.off}
                x2={mx + r.off}
                y1={clamp(ys(r.g.p75))}
                y2={clamp(ys(r.g.p25))}
                stroke="var(--{r.c})"
              />
            {/if}
            {#if r.c === 'female'}
              <circle cx={mx} cy={PH + 14} r="4" fill="var(--female)" />
            {:else}
              <path d={glyph(mx + 12, PH + 14, 5)} fill="var(--male)" />
            {/if}
          {/if}
        {/each}
        {#if baseline}
          <text class="mlab" x={mx + 24} y={startLabY} dy="0.32em" data-testid="lab-start-{kind}">Start</text>
        {/if}
        {#if tband}
          <text class="mlab tl" x={mx + 24} y={targetLabY} dy="0.32em" data-testid="lab-target-{kind}"
            >Target</text
          >
        {/if}
        {#if sel}
          <line class="guide" x1={x(sel.t)} x2={x(sel.t)} y1="0" y2={PH} />
        {/if}
        {#each faint as p (p.id)}
          <rect
            class="faint"
            x={x(p.t) - 5}
            y={clamp(ys(p.v)) - 5}
            width="10"
            height="10"
            rx="2"
            aria-hidden="true"
            data-testid="faint-{kind}"
          />
        {/each}
        <path class="trend" d={line} pathLength="1" />
        {#each pts as p, i (p.id)}
          {@const top = ys(p.hi ?? p.v)}
          <g
            class="pt"
            class:sel={p.id === selected}
            style:--i={Math.min(i, 12)}
            data-testid="pt-{kind}"
          >
            {#if p.lo !== null && p.hi !== null}
              <rect
                class="bar"
                x={x(p.t) - 4}
                y={Math.max(0, top)}
                width="8"
                height={Math.max(8, Math.min(PH, ys(p.lo)) - Math.max(0, top))}
                rx="4"
              />
              {#if top < 0}
                <path
                  class="clip"
                  d="M{x(p.t) - 5} 6L{x(p.t)} 0L{x(p.t) + 5} 6"
                />
              {/if}
              {#if ys(p.lo) > PH}
                <path
                  class="clip"
                  d="M{x(p.t) - 5} {PH - 6}L{x(p.t)} {PH}L{x(p.t) + 5} {PH - 6}"
                />
              {/if}
            {/if}
            {#if p.id === selected}
              <circle class="ring" cx={x(p.t)} cy={ys(p.v)} r="10" />
            {/if}
            <circle
              class="dot"
              class:other={other.has(p.id)}
              cx={x(p.t)}
              cy={ys(p.v)}
              r={i === pts.length - 1 ? 7 : 5.5}
            />
          </g>
        {/each}
      </g>
    </svg>
    {#if pts.length === 0}
      <p class="none muted small">No sessions in this period.</p>
    {/if}
    {#if sel && tipOn && card}
      <div
        class="ctip"
        class:above={tipAbove}
        role="status"
        data-testid="tip-{kind}"
        style:left="{tipPos}px"
        bind:clientWidth={tipW}
        style:top="{tipY + (tipAbove ? -18 : 18)}px"
      >
        <div class="xs muted">{card.when}</div>
        <div class="vals">
          {#each card.items as it (it.label)}
            <div>
              <div class="xs muted">{it.label}</div>
              <b class="num">{it.value}</b>
              {#if it.range}
                <span class="xs muted num">{it.range}</span>
              {/if}
            </div>
          {/each}
        </div>
        <div class="open">
          <ChevronRight size={14} aria-hidden="true" />Open session<kbd
            >{pointer === 'touch' ? 'tap again' : 'click or Enter'}</kbd
          >
        </div>
      </div>
    {/if}
  </div>
</section>

<style>
  .chartcard {
    position: relative;
    padding: var(--sp-4) var(--sp-5);
    min-width: 0;
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-1);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .card-head .ico {
    display: grid;
    color: var(--text-muted);
  }
  .card:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .plot {
    position: relative;
    border-radius: var(--r-md);
    touch-action: pan-y;
  }
  .plot.link {
    cursor: pointer;
  }
  .plot:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 2px;
  }
  svg {
    display: block;
    overflow: visible;
  }
  .gl {
    stroke: var(--border);
    stroke-width: 1;
  }
  .tick,
  .mlab {
    font-size: var(--fs-xs);
    fill: var(--text-muted);
  }
  .mlab {
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    fill: var(--text);
  }
  .mlab.tl {
    fill: var(--accent-link, var(--accent));
  }
  .target {
    fill: var(--accent-soft);
  }
  .tedge {
    stroke: var(--accent-data);
    stroke-dasharray: 2 3;
  }
  .base {
    stroke: var(--text-muted);
    stroke-width: 1.5;
    stroke-dasharray: 6 4;
  }
  .guide {
    stroke: var(--text);
    stroke-opacity: 0.35;
  }
  .thin {
    stroke-width: 2;
    stroke-opacity: 0.5;
  }
  .thick {
    stroke-width: 6;
    stroke-linecap: round;
  }
  .chev {
    fill: none;
    stroke-width: 2.5;
    stroke-linecap: round;
  }
  .trend {
    fill: none;
    stroke: var(--accent-data);
    stroke-width: 2.5;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-dasharray: 1;
    animation: draw var(--dur-chart) var(--ease-standard) backwards;
  }
  @keyframes draw {
    from {
      stroke-dashoffset: 1;
    }
  }
  .bar {
    fill: var(--accent-data);
    fill-opacity: 0.28;
  }
  .clip {
    fill: none;
    stroke: var(--accent-data);
    stroke-width: 1.5;
  }
  .dot {
    fill: var(--accent-data);
    stroke: var(--surface);
    stroke-width: 2;
  }
  .faint {
    fill: none;
    stroke: var(--warn);
    stroke-width: 1.5;
    stroke-dasharray: 2 2;
    opacity: 0.8;
    pointer-events: none;
  }
  .dot.other {
    fill: var(--surface);
    stroke: var(--text-muted);
    stroke-dasharray: 3 2;
  }
  .ring {
    fill: none;
    stroke: var(--accent-data);
    stroke-width: 2;
  }
  .pt {
    animation: pop var(--dur-chart) var(--ease-standard) backwards;
    animation-delay: calc(var(--i) * 30ms);
  }
  @keyframes pop {
    from {
      opacity: 0;
    }
  }
  .none {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    margin: 0;
  }
  .ctip {
    position: absolute;
    z-index: var(--z-tooltip);
    width: max-content;
    max-width: min(17rem, 70vw);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--r-sm);
    box-shadow: var(--elev-2);
    padding: var(--sp-2) var(--sp-3);
    font-size: var(--fs-sm);
    pointer-events: none;
    animation: fade var(--dur-fast) var(--ease-standard);
  }
  .ctip.above {
    transform: translateY(-100%);
  }
  .vals {
    display: flex;
    gap: var(--sp-4);
  }
  .open {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: var(--sp-2);
    padding-top: var(--sp-2);
    border-top: 1px solid var(--border);
    color: var(--accent-link, var(--accent));
    font-weight: var(--fw-semibold);
    font-size: var(--fs-xs);
    white-space: nowrap;
  }
  .open kbd {
    margin-left: auto;
    padding-left: var(--sp-4);
    font: inherit;
    font-weight: var(--fw-medium);
    color: var(--text-muted);
  }
  @keyframes fade {
    from {
      opacity: 0;
    }
  }
  @media (max-width: 639px) {
    .chartcard {
      padding: var(--sp-3);
    }
  }
</style>
