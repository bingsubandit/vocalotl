<script lang="ts">
  // One part on its own axis: where you started (dashed), where you are now (diamond with its 95% range) and what the goal
  // asks: a target band (two draggable ends when `editable`), an arrow for Raise or Lower, a zone for Keep.
  // Mockups: docs/design/mockups/goal-edit.html (bandEditor, dirStrip), home-goal.html.
  import { scaleLinear } from 'd3-scale';
  import { hzTicks } from '../lib/progress';
  import { PARTS, fmtPart, unitOf, type Objective, type PartId } from '../lib/goal';
  import './goals.css';

  let {
    part,
    obj,
    base,
    now,
    ci = null,
    baseCi = null,
    editable = false,
    labels = false,
    onband,
    focusEnd = null,
  }: {
    part: PartId;
    obj: Objective | 'explore';
    base: number | null;
    now: number | null;
    ci?: [number, number] | null;
    baseCi?: [number, number] | null;
    /** Target ends can be dragged and moved with the arrow keys. */
    editable?: boolean;
    /** "Start" and "Now" written above their marks (the editor; Home has a legend). */
    labels?: boolean;
    onband?: (lo: number, hi: number) => void;
    focusEnd?: 'lo' | 'hi' | null;
  } = $props();

  const meta = $derived(PARTS[part]);
  let cw = $state(0);
  const W = $derived(Math.max(240, cw || 320));
  const PAD = 12;
  const H = $derived(labels ? 78 : 56);
  const Y = $derived(labels ? 38 : 26);

  const band = $derived(obj !== 'explore' && obj.o === 'target' ? { lo: obj.lo, hi: obj.hi } : null);
  let frozen = $state<[number, number] | null>(null);
  const dom = $derived.by((): [number, number] => {
    if (frozen) return frozen;
    const vs = [meta.dom[0], meta.dom[1]];
    for (const v of [base, now, ci?.[0], ci?.[1], band?.lo, band?.hi, baseCi?.[0], baseCi?.[1]])
      if (v !== null && v !== undefined && Number.isFinite(v) && v > 0) vs.push(v);
    let lo = Math.min(...vs);
    let hi = Math.max(...vs);
    // a little room beyond the outermost value, on the axis's own scale
    if (meta.log) {
      const pad = Math.exp(Math.log(hi / lo) * 0.04);
      lo = Math.min(meta.dom[0], lo / pad);
      hi = Math.max(meta.dom[1], hi * pad);
    } else {
      const pad = (hi - lo) * 0.04;
      lo = Math.min(meta.dom[0], lo - pad);
      hi = Math.max(meta.dom[1], hi + pad);
    }
    return [lo, hi];
  });
  const x = $derived.by(() => {
    const [a, b] = dom;
    const span = W - 2 * PAD;
    return meta.log
      ? (v: number) => PAD + ((Math.log(Math.min(b, Math.max(a, v))) - Math.log(a)) / (Math.log(b) - Math.log(a))) * span
      : (v: number) => PAD + ((Math.min(b, Math.max(a, v)) - a) / (b - a)) * span;
  });
  const inv = (px: number) => {
    const [a, b] = dom;
    const f = Math.min(1, Math.max(0, (px - PAD) / (W - 2 * PAD)));
    return meta.log ? Math.exp(Math.log(a) + f * (Math.log(b) - Math.log(a))) : a + f * (b - a);
  };
  const ticks = $derived(
    meta.log ? hzTicks(dom[0], dom[1]) : scaleLinear().domain(dom).ticks(W < 380 ? 4 : 5),
  );
  const tickText = (t: number) => fmtPart(meta, t);

  const xs = $derived(base === null ? null : x(base));
  const xn = $derived(now === null ? null : x(now));
  // Start and Now labels: centred over their marks; when the marks are close each label leans away from the other so they
  // never overlap, and both stay clear of the target ends (which sit on the axis line, below the labels).
  const close = $derived(xs !== null && xn !== null && Math.abs(xs - xn) < 52);
  const startAnchor = $derived(close && xs !== null && xn !== null ? (xs <= xn ? 'end' : 'start') : 'middle');
  const nowAnchor = $derived(close ? (startAnchor === 'end' ? 'start' : 'end') : 'middle');
  const startDx = $derived(startAnchor === 'end' ? -4 : startAnchor === 'start' ? 4 : 0);
  const nowDx = $derived(nowAnchor === 'end' ? -4 : nowAnchor === 'start' ? 4 : 0);

  const label = $derived.by(() => {
    const u = unitOf(meta);
    const f = (v: number) => `${fmtPart(meta, v)}${u ? ' ' + u : ''}`;
    const bits = [meta.name];
    if (band) bits.push(`target ${f(band.lo)} to ${f(band.hi)}`);
    else if (obj !== 'explore' && obj.o === 'raise') bits.push('aim higher than the start');
    else if (obj !== 'explore' && obj.o === 'lower') bits.push('aim lower than the start');
    else if (obj !== 'explore' && obj.o === 'keep') bits.push('stay near the start');
    if (base !== null) bits.push(`start ${f(base)}`);
    if (now !== null) bits.push(`now ${f(now)}`);
    return bits.join(', ');
  });

  // ---- target ends
  const GAP = 2; // steps between the ends
  const round = (v: number) => Number((Math.round(v / meta.step) * meta.step).toFixed(meta.sdec + 1));
  let host: HTMLDivElement | undefined = $state();
  function setEnd(which: 'lo' | 'hi', v: number) {
    if (!band) return;
    const [a, b] = dom;
    const min = GAP * meta.step;
    let lo = band.lo;
    let hi = band.hi;
    v = Math.min(b, Math.max(a, round(v)));
    if (which === 'lo') lo = Math.min(v, hi - min);
    else hi = Math.max(v, lo + min);
    if (lo !== band.lo || hi !== band.hi) onband?.(lo, hi);
  }
  function down(e: PointerEvent, which: 'lo' | 'hi') {
    if (!editable) return;
    frozen = dom;
    const el = e.currentTarget as HTMLElement;
    el.setPointerCapture(e.pointerId);
    el.focus();
    const move = (ev: PointerEvent) => {
      if (!host) return;
      const r = host.getBoundingClientRect();
      setEnd(which, inv(((ev.clientX - r.left) / r.width) * W));
    };
    const up = () => {
      frozen = null;
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerup', up);
      el.removeEventListener('pointercancel', up);
    };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
    e.preventDefault();
  }
  function key(e: KeyboardEvent, which: 'lo' | 'hi') {
    if (!band) return;
    const cur = which === 'lo' ? band.lo : band.hi;
    const s = meta.step;
    const d =
      e.key === 'ArrowRight' || e.key === 'ArrowUp' ? s : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -s : e.key === 'PageUp' ? 10 * s : e.key === 'PageDown' ? -10 * s : 0;
    if (e.key === 'Home') setEnd(which, dom[0]);
    else if (e.key === 'End') setEnd(which, dom[1]);
    else if (d) setEnd(which, cur + d);
    else return;
    e.preventDefault();
  }
  const ending = $derived(`${unitOf(meta) ? ' ' + unitOf(meta) : ''}`);
  const stateRef: { v: 'lo' | 'hi' | null } = { v: null };
  $effect(() => {
    if (focusEnd && host && stateRef.v !== focusEnd) {
      stateRef.v = focusEnd;
      host.querySelector<HTMLElement>(`[data-end="${focusEnd}"]`)?.focus();
    }
  });
</script>

<div class="g-band" bind:this={host} bind:clientWidth={cw} data-testid="strip-{part}">
  <svg viewBox="0 0 {W} {H}" role="img" aria-label={label} style="height:{H}px">
    {#each ticks as t (t)}
      {#if editable}
        <line x1={x(t)} x2={x(t)} y1={Y - 14} y2={Y + 14} stroke="var(--grid)" />
      {/if}
      <text x={x(t)} y={H - 2} text-anchor="middle">{tickText(t)}</text>
    {/each}
    <line x1={PAD} x2={W - PAD} y1={Y} y2={Y} stroke="var(--axis)" stroke-width="4" stroke-linecap="round" />
    {#if band}
      <rect
        x={x(band.lo)}
        y={Y - 12}
        width={Math.max(2, x(band.hi) - x(band.lo))}
        height="24"
        rx="6"
        fill="var(--accent-soft)"
        stroke="var(--accent-data)"
        stroke-width="1.5"
        data-testid="strip-band"
      />
    {/if}
    {#if obj !== 'explore' && (obj.o === 'raise' || obj.o === 'lower') && xs !== null}
      {@const d = obj.o === 'raise' ? 1 : -1}
      {@const ex = Math.min(W - PAD - 2, Math.max(PAD + 2, xs + d * W * 0.22))}
      <line x1={xs} x2={ex} y1={Y} y2={Y} stroke="var(--accent-data)" stroke-width="4" />
      <path
        d="M{ex - d * 10} {Y - 8}L{ex} {Y}L{ex - d * 10} {Y + 8}"
        fill="none"
        stroke="var(--accent-data)"
        stroke-width="3"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    {/if}
    {#if obj !== 'explore' && obj.o === 'keep' && xs !== null}
      {@const lo = baseCi ? x(baseCi[0]) - 6 : xs - 10}
      {@const hi = baseCi ? x(baseCi[1]) + 6 : xs + 10}
      <rect x={lo} y={Y - 10} width={Math.max(8, hi - lo)} height="20" rx="6" fill="var(--accent-soft)" stroke="var(--accent-data)" stroke-dasharray="3 3" />
    {/if}
    {#if xs !== null}
      <line x1={xs} x2={xs} y1={Y - 16} y2={Y + 16} stroke="var(--text-muted)" stroke-width="1.5" stroke-dasharray="4 3" data-testid="strip-start" />
      {#if labels}
        <text x={xs + startDx} y={Y - 24} text-anchor={startAnchor} style="font-weight:600" data-testid="strip-start-label">Start</text>
      {/if}
    {/if}
    {#if xn !== null && now !== null}
      {#if ci}
        <line x1={x(ci[0])} x2={x(ci[1])} y1={Y} y2={Y} stroke="var(--you)" stroke-width="2" />
      {/if}
      <path d="M{xn} {Y - 7}L{xn + 7} {Y}L{xn} {Y + 7}L{xn - 7} {Y}Z" fill="var(--you)" stroke="var(--you-ring)" stroke-width="2" data-testid="strip-now" />
      {#if labels}
        <text x={xn + nowDx} y={Y - 24} text-anchor={nowAnchor} style="font-weight:600;fill:var(--text)" data-testid="strip-now-label">Now</text>
      {/if}
    {/if}
  </svg>
  {#if editable && band}
    {#each [{ k: 'lo' as const, v: band.lo, w: 'lower end' }, { k: 'hi' as const, v: band.hi, w: 'upper end' }] as e (e.k)}
      <span
        role="slider"
        tabindex="0"
        class="thumb"
        data-end={e.k}
        data-testid="thumb-{part}-{e.k}"
        aria-label="{meta.name} target, {e.w}"
        aria-valuemin={Number(dom[0].toFixed(3))}
        aria-valuemax={Number(dom[1].toFixed(3))}
        aria-valuenow={e.v}
        aria-valuetext="{fmtPart(meta, e.v)}{ending}"
        style="left:{(x(e.v) / W) * 100}%;top:{Y}px"
        onpointerdown={(ev) => down(ev, e.k)}
        onkeydown={(ev) => key(ev, e.k)}
      ></span>
    {/each}
  {/if}
</div>
