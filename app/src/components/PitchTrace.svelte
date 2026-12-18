<script lang="ts">
  // The pitch trace (design: docs/design/mockups/practice-live.html): a log-pitch line of the counted readings with gaps where
  // there was no voice, open dots for unsure readings, a marked octave jump, the range as a shaded band and the newest
  // reading as a halo dot. `from` is the frame number at the left edge; the window is `spanS` seconds wide.
  import { HOP_S, type Frame } from '../lib/livepitch';
  import { complete, type Range } from '../lib/practice';
  let {
    frames,
    from,
    spanS = 10,
    range,
    current = false,
    playhead = null,
    leftLabel = '10 s ago',
    rightLabel = 'now',
    label,
    narrow = false,
  }: {
    frames: Frame[];
    from: number;
    spanS?: number;
    range: Range;
    /** Draw the halo on the newest counted reading. */
    current?: boolean;
    /** Seconds from the left edge, or null. */
    playhead?: number | null;
    leftLabel?: string;
    rightLabel?: string;
    label: string;
    narrow?: boolean;
  } = $props();

  const W = 800;
  const H = $derived(narrow ? 220 : 260);
  const P = { l: 44, r: 14, t: 12, b: 28 };
  const shown = $derived(frames.filter((f) => f.i >= from && (f.i - from) * HOP_S <= spanS));
  const line = $derived(complete(range) && range.aim !== 'explore');
  // Pitch domain: the range and the readings, padded, never narrower than 150 to 230 Hz.
  const dom = $derived.by(() => {
    const v = shown.filter((f) => f.st === 'ok').map((f) => f.f);
    if (line) {
      if (range.lo) v.push(range.lo);
      if (range.hi) v.push(range.hi);
    }
    let lo = Math.min(150, ...(v.length ? v : [150]));
    let hi = Math.max(230, ...(v.length ? v : [230]));
    lo = Math.floor((lo * 0.92) / 10) * 10;
    hi = Math.ceil((hi * 1.08) / 10) * 10;
    if (line && range.aim === 'raise' && range.lo) hi = Math.max(hi, Math.ceil((range.lo * 1.25) / 10) * 10);
    if (line && range.aim === 'lower' && range.hi) lo = Math.min(lo, Math.floor((range.hi * 0.8) / 10) * 10);
    return [lo, hi] as [number, number];
  });
  const lg = Math.log;
  const x = (i: number) => P.l + (((i - from) * HOP_S) / spanS) * (W - P.l - P.r);
  const y = (f: number) => {
    const c = Math.max(dom[0], Math.min(dom[1], f));
    return P.t + (1 - (lg(c) - lg(dom[0])) / (lg(dom[1]) - lg(dom[0]))) * (H - P.t - P.b);
  };
  const ticks = $derived.by(() => {
    const span = dom[1] - dom[0];
    const step = span > 200 ? 50 : span > 90 ? 20 : 10;
    const out: number[] = [];
    for (let t = Math.ceil(dom[0] / step) * step; t <= dom[1]; t += step) out.push(t);
    return out;
  });
  // Counted readings drawn as lines; a gap (no voice, a flagged frame or a missing frame) lifts the pen.
  const path = $derived.by(() => {
    let d = '';
    let prev = -10;
    for (const f of shown) {
      if (f.st !== 'ok') {
        prev = -10;
        continue;
      }
      d += `${f.i - prev > 2 ? 'M' : 'L'}${x(f.i).toFixed(1)} ${y(f.f).toFixed(1)}`;
      prev = f.i;
    }
    return d;
  });
  const unsure = $derived(shown.filter((f) => f.st === 'unsure' && f.f > 0));
  const oct = $derived(shown.filter((f) => f.st === 'oct').slice(-1));
  const last = $derived([...shown].reverse().find((f) => f.st === 'ok'));
  const newest = $derived(shown[shown.length - 1]);
  const halo = $derived(current && last && newest && newest.st === 'ok' ? last : null);
  const bandTop = $derived(range.aim === 'raise' ? P.t : range.hi ? y(range.hi) : P.t);
  const bandBot = $derived(range.aim === 'lower' ? H - P.b : range.lo ? y(range.lo) : H - P.b);
  const rangeText = $derived(
    range.aim === 'raise'
      ? `Aim above ${range.lo} Hz`
      : range.aim === 'lower'
        ? `Aim below ${range.hi} Hz`
        : `Your range ${range.lo}–${range.hi} Hz`,
  );
  const desc = $derived(
    `${label}${line ? `, ${rangeText}` : ''}. ${shown.filter((f) => f.st === 'ok').length === 0 ? 'No counted readings yet.' : ''}`,
  );
</script>

<div class="trace" data-testid="pitch-trace">
  <svg viewBox="0 0 {W} {H}" role="img" aria-label={desc}>
    {#each ticks as t (t)}
      <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} stroke="var(--grid)" />
      <text x={P.l - 8} y={y(t) + 4} text-anchor="end">{t}</text>
    {/each}
    <text x={P.l} y={H - 8}>{leftLabel}</text>
    <text x={W - P.r} y={H - 8} text-anchor="end">{rightLabel}</text>
    <line x1={P.l} x2={W - P.r} y1={H - P.b} y2={H - P.b} stroke="var(--axis)" />
    {#if line}
      <rect x={P.l} y={bandTop} width={W - P.l - P.r} height={Math.max(0, bandBot - bandTop)} fill="var(--accent-soft)" />
      {#if range.hi && range.aim !== 'raise'}
        <line x1={P.l} x2={W - P.r} y1={y(range.hi)} y2={y(range.hi)} stroke="var(--accent-data)" stroke-width="1.5" stroke-dasharray="6 4" />
      {/if}
      {#if range.lo && range.aim !== 'lower'}
        <line x1={P.l} x2={W - P.r} y1={y(range.lo)} y2={y(range.lo)} stroke="var(--accent-data)" stroke-width="1.5" stroke-dasharray="6 4" />
      {/if}
      <text
        x={P.l + 8}
        y={(range.aim === 'raise' ? y(range.lo ?? 0) : y(range.hi ?? 0)) - 6}
        style="fill:var(--accent-link,var(--accent));font-weight:600">{rangeText}</text
      >
    {/if}
    <path d={path} fill="none" stroke="var(--accent-data)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" />
    {#each unsure as f (f.i)}
      <circle cx={x(f.i)} cy={y(f.f)} r="4.5" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5" />
    {/each}
    {#each oct as f (f.i)}
      <g transform="translate({x(f.i)} {H - P.b - 4})">
        <path d="M-6 -6L0 0L6 -6" fill="none" stroke="var(--warn)" stroke-width="2.5" stroke-linecap="round" />
      </g>
      <text
        x={x(f.i) > W * 0.5 ? x(f.i) - 10 : x(f.i) + 10}
        y={H - P.b - 8}
        text-anchor={x(f.i) > W * 0.5 ? 'end' : 'start'}
        style="fill:var(--warn);font-weight:600">{narrow ? 'Octave jump?' : 'Possible octave jump, not counted'}</text
      >
    {/each}
    {#if halo}
      <circle cx={x(halo.i)} cy={y(halo.f)} r="11" fill="var(--you-halo)" />
      <circle cx={x(halo.i)} cy={y(halo.f)} r="6" fill="var(--accent-data)" stroke="var(--surface)" stroke-width="2.5" />
    {/if}
    {#if playhead !== null}
      <line x1={P.l + (playhead / spanS) * (W - P.l - P.r)} x2={P.l + (playhead / spanS) * (W - P.l - P.r)} y1={P.t} y2={H - P.b} stroke="var(--text)" stroke-width="2" />
    {/if}
    {#if shown.length === 0}
      <text x={(P.l + W - P.r) / 2} y={H / 2} text-anchor="middle" style="font-size:14px">Your pitch will appear here as you speak</text>
    {/if}
  </svg>
  <ul class="legend">
    <li>
      <svg width="26" height="10" aria-hidden="true"><path d="M1 5H25" stroke="var(--accent-data)" stroke-width="3" stroke-linecap="round" /></svg>Counted reading
    </li>
    <li>
      <svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5" /></svg>Unsure, not counted
    </li>
    <li>
      <svg width="26" height="10" aria-hidden="true"><path d="M1 5H8M18 5H25" stroke="var(--border-strong)" stroke-width="3" stroke-linecap="round" /></svg>Gap: no voice
    </li>
  </ul>
</div>

<style>
  .trace svg[role='img'] {
    display: block;
    width: 100%;
    height: auto;
  }
  text {
    font-family: var(--font-sans);
    fill: var(--text-muted);
    font-size: 12px;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-4);
    margin: var(--sp-2) 0 0;
    padding: 0;
    list-style: none;
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
</style>
