<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  // The pitch x resonance plot: zoom and pan (d3-zoom), density regions at low zoom and dots above 2x, Delaunay picking with
  // an overlap chooser, you (diamond plus 95% region), your past sessions as a faded trail, keyboard and zoom controls.
  // Pure geometry lives in lib/mapgeom.ts; the filters give `mask`; selection is owned by the parent (`selected`).
  import { flushSync, onMount } from 'svelte';
  import { select } from 'd3-selection';
  import {
    zoom,
    zoomIdentity,
    zoomTransform,
    type ZoomTransform,
  } from 'd3-zoom';
  import 'd3-transition';
  import {
    boxFor,
    densityRegions,
    hitsYou,
    IDENTITY,
    makePicker,
    makeScales,
    markerD,
    markerPath,
    PICK_MOUSE,
    PICK_TOUCH,
    SIZE,
    toScreen,
    youEllipse,
    type Hit,
    type MapPast,
    type MapUser,
    type View,
  } from '../lib/mapgeom';
  import { ease, parseMs } from '../lib/mapmotion';
  import type { Reference } from '../lib/reference';
  import { player } from '../lib/player.svelte';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';

  type Props = {
    reference: Reference;
    user?: MapUser;
    past?: MapPast[];
    /** True for the speakers the filters leave. */
    mask: boolean[];
    selected: Hit | null;
    onselect: (h: Hit | null) => void;
    /** Zoom and pan on (wheel, drag, pinch, keys). Off: static, taps still pick. */
    interactive?: boolean;
    /** Preview: no ticks, no controls, no picking. */
    preview?: boolean;
    /** Zoom factor now (bindable: the toolbar shows it). */
    zoomK?: number;
    /** How many of the filtered voices lie inside the plot now (bindable). */
    inView?: number;
    /** The visible part of the whole map as fractions 0 to 1 of the plot (bindable: the overview draws it). */
    viewport?: { x0: number; y0: number; x1: number; y1: number };
    /** The ranges you can see are not the whole map. */
    zoomed?: boolean;
    /** Group and dataset of a voice, for the hover tip and the chooser. */
    describe: (i: number) => string;
    /** Preview only: a short pill below and right of your point (a session's date). */
    youLabel?: string;
    /** Gender labels (the corpus's self-reported labels) drawn as colours and shapes; off: every voice is one grey dot. */
    labels?: boolean;
    /** The goal's target area (a null axis: the whole axis) and where you started; both optional. */
    goal?: { f0: [number, number] | null; sc: [number, number] | null } | null;
    start?: { f0: number; scale: number } | null;
    /** Favourite voices (table indices), drawn as stars above everything else. */
    favs?: number[];
  };
  let {
    reference,
    user,
    past = [],
    mask,
    selected,
    onselect,
    interactive = true,
    preview = false,
    zoomK = $bindable(1),
    inView = $bindable(0),
    viewport = $bindable({ x0: 0, y0: 0, x1: 1, y1: 1 }),
    zoomed = $bindable(false),
    youLabel,
    describe,
    labels = true,
    goal = null,
    start = null,
    favs = [],
  }: Props = $props();

  const uid = $props.id();
  const GROUPS = [
    {
      label: 'F',
      name: 'Female',
      shape: 'circle' as const,
      color: 'var(--female)',
    },
    {
      label: 'M',
      name: 'Male',
      shape: 'triangle' as const,
      color: 'var(--male)',
    },
  ];
  // Label-free: one neutral group. `*` matches every voice.
  const NEUTRAL = {
    label: '*',
    name: 'Comparison voice',
    shape: 'circle' as const,
    color: 'var(--text-muted)',
  };
  const groups = $derived(labels ? GROUPS : [NEUTRAL]);
  const inGroup = (g: { label: string }, i: number) =>
    g.label === '*' || reference.label[i] === g.label;
  const STAR =
    'M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.12 2.12 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.12 2.12 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.12 2.12 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.12 2.12 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.12 2.12 0 0 0 1.597-1.16z';
  const MAX_K = 12;

  let wrap: HTMLDivElement | undefined = $state();
  let svg: SVGSVGElement | undefined = $state();
  let cw = $state(0);
  const W = $derived(cw || SIZE.w);
  // the mockup's plot: 1.1 times as tall as wide on a phone, 0.66 on a wide screen
  const H = $derived(
    Math.round(
      preview
        ? Math.min(Math.max(W * 0.7, 250), 520)
        : W < 480
          ? Math.min(Math.max(W * 1.1, 300), 460)
          : Math.min(Math.max(W * 0.66, 300), 600),
    ),
  );
  const box = $derived(
    preview ? { ...boxFor(W, H), l: 46, b: 40, r: 10, t: 8 } : boxFor(W, H),
  );
  const base = $derived(makeScales(reference, user, box, past));

  let view = $state.raw<View>(IDENTITY);
  const k = $derived(view.k);
  $effect(() => {
    zoomK = k;
    zoomed = k > 1.01 || view.x !== 0 || view.y !== 0;
  });
  // base-space pixel positions of every speaker
  const bx = $derived(Float64Array.from(reference.f0, (v) => base.x(v)));
  const by = $derived(Float64Array.from(reference.scale, (v) => base.y(v)));
  const ids = $derived(
    Array.from({ length: reference.n }, (_, i) => i).filter((i) => mask[i]),
  );
  const picker = $derived(
    makePicker(
      ids,
      (i) => bx[i],
      (i) => by[i],
    ),
  );
  // how many voices are inside the plot (the page header says "N of 2,023 voices in view")
  $effect(() => {
    const l = box.l;
    const r = W - box.r;
    const t = box.t;
    const b = H - box.b;
    let n = 0;
    for (const i of ids) {
      const x = k * bx[i] + view.x;
      const y = k * by[i] + view.y;
      if (x >= l && x <= r && y >= t && y <= b) n++;
    }
    inView = n;
    const pw = r - l;
    const ph = b - t;
    viewport = {
      x0: (l - view.x) / k / pw - l / pw,
      x1: (r - view.x) / k / pw - l / pw,
      y0: (t - view.y) / k / ph - t / ph,
      y1: (b - view.y) / k / ph - t / ph,
    };
  });
  // voices in pitch order, for the keyboard walk
  const order = $derived(
    [...ids].sort((a, b) => reference.f0[a] - reference.f0[b]),
  );

  // density regions (50% and 90%) of each group, in base px; drawn scaled by the zoom
  const regions = $derived(
    groups.map((g) => ({
      ...g,
      paths: densityRegions(
        ids
          .filter((i) => inGroup(g, i))
          .map((i) => [bx[i], by[i]] as [number, number]),
        W,
        H,
      ),
    })),
  );
  const smooth = (a: number, b: number, v: number) => {
    const t = Math.min(1, Math.max(0, (v - a) / (b - a)));
    return t * t * (3 - 2 * t);
  };
  // 1 to 2x: regions plus faint dots; above 2x: full dots (a short cross-fade around 2x)
  const fullDots = $derived(smooth(1.8, 2.3, k));
  const regionAlpha = $derived(1 - fullDots);
  const dotR = $derived(2 + 2.4 * fullDots);

  const groupIds = $derived(
    groups.map((g) => ids.filter((i) => inGroup(g, i))),
  );
  // One path per group, built in zoomed units (k * base) and moved by the group's translate while panning, so a pan does
  // not rebuild the strings: they are rebuilt when k changes or the pan leaves the current window (WIN px cells; the
  // culling box is the plot grown by one cell). A plain loop over typed positions, no reactive reads inside it.
  const WIN = 256;
  const wx = $derived(Math.floor(view.x / WIN));
  const wy = $derived(Math.floor(view.y / WIN));
  const dots = $derived.by(() => {
    const vk = k;
    const r = dotR;
    // zoomed coordinate z = vk * b is visible when z + view.x lies in the plot, for any view.x of the window
    const x0 = box.l - 6 - (wx + 1) * WIN;
    const x1 = W - box.r + 6 - wx * WIN;
    const y0 = box.t - 6 - (wy + 1) * WIN;
    const y1 = H - box.b + 6 - wy * WIN;
    const BX = bx;
    const BY = by;
    return groups.map((g, gi) => {
      let d = '';
      for (const i of groupIds[gi]) {
        const x = vk * BX[i];
        const y = vk * BY[i];
        if (x > x0 && x < x1 && y > y0 && y < y1)
          d += markerD(g.shape === 'circle' ? 'dot' : g.shape, x, y, r);
      }
      return { ...g, d };
    });
  });

  // axes follow the zoom: the visible domain of the base scales
  const dom = $derived({
    x: base.x.range().map((r) => base.x.invert((r - view.x) / k)),
    y: base.y.range().map((r) => base.y.invert((r - view.y) / k)),
  });
  const xScale = $derived(base.x.copy().domain(dom.x).range(base.x.range()));
  const yScale = $derived(base.y.copy().domain(dom.y).range(base.y.range()));
  const fmt = (v: number) =>
    Math.abs(v) >= 100 ? v.toFixed(0) : v < 10 ? +v.toFixed(2) : +v.toFixed(1);
  // log ticks come as 1 to 9 times a power of ten: keep each one at least 44 px from the last kept, so labels never touch
  const inside = (sc: { domain(): number[] }, t: number) => {
    const [a, b] = [...sc.domain()].sort((p, q) => p - q);
    return t >= a && t <= b;
  };
  const xTicks = $derived.by(() => {
    // the static preview names the same few round values as the mockup
    if (preview) return [100, 200, 300].filter((t) => inside(xScale, t));
    const out: number[] = [];
    let last = -Infinity;
    for (const t of xScale.ticks(W < 480 ? 4 : 7)) {
      if (xScale(t) - last >= 44) {
        out.push(t);
        last = xScale(t);
      }
    }
    return out;
  });
  const yTicks = $derived(
    preview
      ? [0.8, 1, 1.2].filter((t) => inside(yScale, t))
      : yScale.ticks(W < 480 ? 5 : 7),
  );
  /** The visible axis domain as printed text (also read by tests and screen readers). */
  const domainText = $derived(
    `${fmt(dom.x[0])} to ${fmt(dom.x[1])} Hz, resonance ${resPct(dom.y[1])} to ${resPct(dom.y[0])} %`,
  );

  const ell = $derived(
    user
      ? 'M' +
          youEllipse(
            user,
            (v) => base.x(v),
            (v) => base.y(v),
          )
            .map((p) => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`)
            .join('L') +
          'Z'
      : '',
  );
  const you = $derived(
    user ? { x: base.x(user.f0), y: base.y(user.scale) } : null,
  );
  const trail = $derived(
    past.map((p) => ({ ...p, x: base.x(p.f0), y: base.y(p.scale) })),
  );
  const trailLine = $derived(
    trail.length
      ? 'M' +
          [...trail, ...(you ? [you] : [])]
            .map((p) => `${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
            .join('L')
      : '',
  );

  // ---- zoom -------------------------------------------------------------------------------------------------------
  const zb = zoom<SVGSVGElement, unknown>().scaleExtent([1, MAX_K]);
  let pending: View | null = null;
  let raf = 0;
  /// Coalesce zoom events to one render per animation frame.
  function schedule(t: View) {
    pending = { k: t.k, x: t.x, y: t.y };
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      if (!pending) return;
      const t0 = performance.now();
      view = pending;
      pending = null;
      flushSync();
      (window as unknown as { __mapPerf?: number[] }).__mapPerf?.push(
        performance.now() - t0,
      );
    });
  }
  const reduced = () =>
    !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  const duration = () =>
    reduced()
      ? 0
      : parseMs(
          getComputedStyle(document.documentElement).getPropertyValue(
            '--dur-3',
          ),
        ) || 320;
  // Where the view is heading: repeated key presses compound on the target, not on a half-way animation frame.
  let target: ZoomTransform = zoomIdentity;
  function goto(t: ZoomTransform) {
    if (!svg) return;
    target = t;
    const ms = duration();
    const s = select(svg);
    if (ms) s.transition().duration(ms).ease(ease).call(zb.transform, t);
    else s.call(zb.transform, t);
  }

  $effect(() => {
    if (!svg || !interactive) return;
    zb.extent([
      [0, 0],
      [W, H],
    ]).translateExtent([
      [0, 0],
      [W, H],
    ]);
    zb.on('zoom', (e) => {
      if (e.sourceEvent) target = e.transform; // a user gesture (wheel, drag, pinch) interrupts any animation
      schedule(e.transform);
    });
    select(svg).call(zb);
    // keep the view legal after a resize
    select(svg).call(zb.transform, zoomTransform(svg));
    return () => {
      select(svg!).on('.zoom', null);
    };
  });
  $effect(() => {
    // not interactive: the view is the whole map
    if (!interactive) view = IDENTITY;
  });

  const clampK = (v: number) => Math.min(MAX_K, Math.max(1, v));
  const centre = $derived<[number, number]>([
    (box.l + W - box.r) / 2,
    (box.t + H - box.b) / 2,
  ]);
  function zoomBy(f: number) {
    if (!svg) return;
    const [cx, cy] = centre;
    const t = target;
    const nk = clampK(t.k * f);
    goto(
      zoomIdentity
        .translate(cx - ((cx - t.x) / t.k) * nk, cy - ((cy - t.y) / t.k) * nk)
        .scale(nk),
    );
  }
  export function resetView() {
    goto(zoomIdentity);
  }
  export function focus() {
    svg?.focus();
  }
  export function zoomIn() {
    zoomBy(1.6);
  }
  export function zoomOut() {
    zoomBy(1 / 1.6);
  }
  /// Zoom to at least 4x and put a reference voice in the middle of the plot.
  export function locate(i: number) {
    if (!svg || !interactive || !(i >= 0 && i < reference.n)) return;
    const nk = Math.max(target.k, 4);
    goto(
      zoomIdentity
        .translate(centre[0] - nk * bx[i], centre[1] - nk * by[i])
        .scale(nk),
    );
  }
  export function findMe() {
    if (!user || !you || !svg) return;
    const nk = Math.max(target.k, 4);
    goto(
      zoomIdentity
        .translate(centre[0] - nk * you.x, centre[1] - nk * you.y)
        .scale(nk),
    );
  }
  function pan(dx: number, dy: number) {
    if (!svg) return;
    const t = target;
    goto(zoomIdentity.translate(t.x + dx, t.y + dy).scale(t.k));
  }
  /// Pan, if needed, so a base-space point is inside the plot (and above a sheet).
  function reveal(bxp: number, byp: number) {
    if (!svg || !interactive) return;
    const [x, y] = toScreen(target, bxp, byp);
    const m = 36;
    const dx =
      x < box.l + m ? box.l + m - x : x > W - box.r - m ? W - box.r - m - x : 0;
    const bt = H - box.b - m;
    const dy = y < box.t + m ? box.t + m - y : y > bt ? bt - y : 0;
    if (dx || dy) pan(dx, dy);
  }
  $effect(() => {
    // a new selection (keyboard, chooser, list) is brought into view
    const s = selected;
    if (!s) return;
    if (s.kind === 'you' && you) reveal(you.x, you.y);
    else if (s.kind === 'ref') reveal(bx[s.index], by[s.index]);
  });

  // ---- picking ----------------------------------------------------------------------------------------------------
  let hover = $state<Hit | null>(null);
  let hoverN = $state(1);
  let pointer = $state(false);
  let touch = false;
  let choose = $state<{ x: number; y: number; ids: number[] } | null>(null);
  const local = (e: MouseEvent): [number, number] => {
    const r = svg!.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  };
  const current = (): View => view;
  function pickAt(px: number, py: number, radius: number): Hit | null {
    const v = current();
    if (you && hitsYou(v, you.x, you.y, px, py))
      return { kind: 'you', index: 0 };
    const i = picker.nearest(v, px, py, radius);
    return i === null ? null : { kind: 'ref', index: i };
  }
  function onmove(e: PointerEvent) {
    if (preview || e.pointerType !== 'mouse' || e.buttons) return;
    if ((e.target as Element).closest?.('.pastlink')) return;
    const [x, y] = local(e);
    const h = pickAt(x, y, PICK_MOUSE);
    if (h?.kind === hover?.kind && h?.index === hover?.index) return;
    hover = h;
    hoverN = h?.kind === 'ref' ? picker.here(current(), h.index).length : 1;
  }
  function onclick(e: MouseEvent) {
    if (preview) return;
    if ((e.target as Element).closest?.('.pastlink')) return; // a trail point is a link
    const [x, y] = local(e);
    const h = pickAt(x, y, touch ? PICK_TOUCH : PICK_MOUSE);
    choose = null;
    if (h?.kind === 'ref') {
      const here = picker.here(current(), h.index);
      if (here.length >= 2) {
        const [cx, cy] = toScreen(current(), bx[h.index], by[h.index]);
        choose = { x: cx, y: cy, ids: here };
        onselect(null);
        queueMicrotask(() =>
          wrap?.querySelector<HTMLButtonElement>('.chooser button')?.focus(),
        );
        return;
      }
    }
    onselect(h);
  }
  function key(e: KeyboardEvent) {
    if (preview || e.altKey || e.ctrlKey || e.metaKey) return;
    pointer = false;
    if ((e.target as Element).closest?.('.pastlink') && e.key === 'Enter')
      return; // Enter on a trail point opens its session
    if (e.key === 'Escape') {
      if (choose) choose = null;
      else onselect(null);
    } else if (
      (e.key === 'Enter' || e.key === ' ') &&
      selected?.kind === 'ref'
    ) {
      const c = reference.clip?.[selected.index];
      if (c) {
        e.preventDefault();
        player.toggle(c);
      }
    } else if (e.key === 'Home' && user) {
      e.preventDefault();
      onselect({ kind: 'you', index: 0 });
    } else if (
      e.shiftKey &&
      (e.key === 'ArrowRight' || e.key === 'ArrowLeft')
    ) {
      // step through the voices in pitch order: every voice is reachable from the keyboard
      e.preventDefault();
      if (!order.length) return;
      const d = e.key === 'ArrowRight' ? 1 : -1;
      const pos = selected?.kind === 'ref' ? order.indexOf(selected.index) : -1;
      const next =
        pos < 0
          ? Math.floor(order.length / 2)
          : Math.min(order.length - 1, Math.max(0, pos + d));
      onselect({ kind: 'ref', index: order[next] });
    } else if (
      interactive &&
      ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)
    ) {
      e.preventDefault();
      const s = 80;
      pan(
        e.key === 'ArrowLeft' ? s : e.key === 'ArrowRight' ? -s : 0,
        e.key === 'ArrowUp' ? s : e.key === 'ArrowDown' ? -s : 0,
      );
    } else if (interactive && (e.key === '+' || e.key === '=')) zoomBy(1.6);
    else if (interactive && (e.key === '-' || e.key === '_')) zoomBy(1 / 1.6);
    else if (interactive && e.key === '0') resetView();
  }

  const mark = (h: Hit | null) => {
    if (!h) return null;
    if (h.kind === 'you') {
      if (!you) return null;
      const [x, y] = toScreen(view, you.x, you.y);
      return { x, y, shape: 'you' as const, color: 'var(--text)' };
    }
    const g = groups.find((q) => inGroup(q, h.index));
    const [x, y] = toScreen(view, bx[h.index], by[h.index]);
    return {
      x,
      y,
      shape: g?.shape ?? ('circle' as const),
      color: g?.color ?? 'var(--ref-dot)',
    };
  };
  const hov = $derived(mark(hover));
  const sel = $derived(mark(selected));
  /** The pointer is over the selected mark: its ring and the inspector already say everything. */
  const hoverIsSel = $derived(
    !!selected &&
      hover?.kind === selected.kind &&
      hover.index === selected.index,
  );
  const hoverRef = $derived.by(() => {
    if (!hover || hover.kind !== 'ref') return null;
    const i = hover.index;
    const g = groups.find((q) => inGroup(q, i));
    const d = reference.dur?.[i] ?? 0;
    return {
      group: g?.name ?? '',
      shape: g?.shape ?? ('circle' as const),
      color: g?.color ?? 'var(--ref-dot)',
      corpus: reference.corpus?.[i] ?? '',
      f0: reference.f0[i].toFixed(0),
      scale: String(resPct(reference.scale[i])),
      clip: reference.clip?.[i]
        ? d > 0
          ? `a ${d.toFixed(1)} s clip`
          : 'a clip'
        : '',
    };
  });
  /** The trail point under the pointer or focus (its card shows). */
  let hoverPast = $state<number | null>(null);
  const dayOf = (iso?: string) =>
    iso
      ? new Date(iso).toLocaleDateString(undefined, {
          weekday: 'short',
          day: 'numeric',
          month: 'short',
          ...(new Date(iso).getFullYear() !== new Date().getFullYear()
            ? { year: 'numeric' }
            : {}),
        })
      : 'an earlier day';

  onMount(() => {
    const t = (e: PointerEvent) =>
      (touch = e.pointerType === 'touch' || e.pointerType === 'pen');
    svg?.addEventListener('pointerdown', t, { capture: true });
    return () => {
      svg?.removeEventListener('pointerdown', t, { capture: true });
      if (raf) cancelAnimationFrame(raf);
    };
  });
</script>

<div
  class="plot"
  class:preview
  bind:this={wrap}
  bind:clientWidth={cw}
  style:height="{H}px"
>
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <svg
    bind:this={svg}
    width={W}
    height={H}
    role={preview ? 'img' : 'application'}
    tabindex={preview ? undefined : 0}
    aria-label={
      preview
        ? 'Pitch and resonance map with your position'
        : 'Pitch and resonance map. Shift with the left or right arrow steps through the voices, plus and minus zoom, the arrow keys pan, 0 resets, Home jumps to you, Enter plays the selected voice.'
    }
    data-testid="plot"
    data-k={k.toFixed(3)}
    data-domain={domainText}
    class:static={!interactive}
    class:pointer
    onpointerdown={() => (pointer = true)}
    onpointermove={onmove}
    onpointerleave={() => (hover = null)}
    {onclick}
    onkeydown={key}
  >
    <defs>
      <clipPath id="clip-{uid}">
        <rect
          x={box.l}
          y={box.t}
          width={Math.max(0, W - box.l - box.r)}
          height={Math.max(0, H - box.t - box.b)}
        />
      </clipPath>
    </defs>
    {#each yTicks as t, ti (ti)}
      <line
        x1={box.l}
        x2={W - box.r}
        y1={yScale(t)}
        y2={yScale(t)}
        class="grid"
      />
      <text
        x={box.l - 8}
        y={yScale(t)}
        class="tick"
        text-anchor="end"
        dominant-baseline="middle"
        >{resPct(t)}</text
      >
    {/each}
    {#each xTicks as t, ti (ti)}
      <line
        x1={xScale(t)}
        x2={xScale(t)}
        y1={box.t}
        y2={H - box.b}
        class="grid"
      />
      <text x={xScale(t)} y={H - box.b + 18} class="tick" text-anchor="middle"
        >{fmt(t)}</text
      >
    {/each}
    <text
      x={(box.l + W - box.r) / 2}
      y={H - 6}
      class="axis"
      text-anchor="middle"
    >
      {preview ? 'Pitch' : 'Pitch (Hz)'}
    </text>
    <text
      transform="translate(13 {(box.t + H - box.b) / 2}) rotate(-90)"
      class="axis"
      text-anchor="middle"
    >
      {preview ? 'Resonance' : 'Resonance (%)'}
    </text>
    {#if !preview}
      <!-- what the directions mean, not who is where -->
      <text x={box.l} y={H - 6} class="axis dir">← lower</text>
      <text x={W - box.r} y={H - 6} class="axis dir" text-anchor="end">higher →</text>
      <text x={box.l + 6} y={box.t + 14} class="axis dir halo">↑ brighter</text>
      <text x={box.l + 6} y={H - box.b - 8} class="axis dir halo">↓ darker</text>
    {/if}
    <g clip-path="url(#clip-{uid})">
      <g
        transform="translate({view.x} {view.y}) scale({k})"
        opacity={regionAlpha}
        class="regions"
        aria-hidden="true"
      >
        {#each regions as g (g.label)}
          <path
            d={g.paths[1]}
            fill={g.color}
            fill-opacity="0.12"
            stroke={g.color}
            stroke-opacity="0.45"
            fill-rule="evenodd"
          />
          <path
            d={g.paths[0]}
            fill={g.color}
            fill-opacity="0.22"
            stroke={g.color}
            stroke-opacity="0.8"
            fill-rule="evenodd"
          />
        {/each}
      </g>
      {#if goal && (goal.f0 || goal.sc) && !preview}
        {@const gx0 = goal.f0 ? base.x(goal.f0[0]) : box.l}
        {@const gx1 = goal.f0 ? base.x(goal.f0[1]) : W - box.r}
        {@const gy0 = goal.sc ? base.y(goal.sc[1]) : box.t}
        {@const gy1 = goal.sc ? base.y(goal.sc[0]) : H - box.b}
        <g
          transform="translate({view.x} {view.y}) scale({k})"
          aria-hidden="true"
        >
          <rect
            x={gx0}
            y={gy0}
            width={Math.max(1, gx1 - gx0)}
            height={Math.max(1, gy1 - gy0)}
            rx={8 / k}
            class="gtarget"
            vector-effect="non-scaling-stroke"
            data-testid="map-target"
          />
        </g>
      {/if}
      {#if user && you}
        <g
          transform="translate({view.x} {view.y}) scale({k})"
          aria-hidden="true"
        >
          <path d={ell} class="region" data-testid="you-region" />
        </g>
      {/if}
      <g
        aria-hidden="true"
        class="dots"
        transform="translate({view.x} {view.y})"
        opacity={0.3 + 0.25 * fullDots}
      >
        {#each dots as g (g.label)}
          <!-- circles are zero-length round-capped segments (short path text); triangles are filled -->
          {#if g.shape === 'circle'}
            <path
              d={g.d}
              fill="none"
              stroke={g.color}
              stroke-width={2 * dotR}
              stroke-linecap="round"
            />
          {:else}
            <path d={g.d} fill={g.color} stroke={g.color} stroke-width="0.6" />
          {/if}
        {/each}
      </g>
      {#if trail.length}
        <g
          transform="translate({view.x} {view.y}) scale({k})"
          aria-hidden="true"
        >
          <path d={trailLine} class="trailline" />
        </g>
        {#each trail as p, i (i)}
          {@const [x, y] = toScreen(view, p.x, p.y)}
          {#if p.id && !preview}
            <!-- each earlier session is a link to its page: focusable, Enter opens it, hover or focus shows the card -->
            <a
              href="#/session/{encodeURIComponent(p.id)}"
              class="pastlink"
              data-testid="past"
              aria-label="Your session of {dayOf(p.date)}: {p.f0.toFixed(0)} Hz, resonance {fmtRes(p.scale)}. Open session"
              onpointerenter={() => {
                hoverPast = i;
                hover = null;
              }}
              onpointerleave={() => (hoverPast = null)}
              onfocus={() => (hoverPast = i)}
              onblur={() => (hoverPast = null)}
            >
              <circle cx={x} cy={y} r="14" class="hit" />
              <path
                d="M{x} {y - 6}l6 6l-6 6l-6 -6z"
                class="past"
                class:on={hoverPast === i}
              />
              {#if hoverPast === i}
                <circle cx={x} cy={y} r="14" class="ring" />
              {/if}
            </a>
          {:else}
            <path
              d="M{x} {y - 6}l6 6l-6 6l-6 -6z"
              class="past"
              data-testid="past"
              aria-hidden="true"
            >
              <title>
                {
                  p.date
                    ? `Earlier session, ${p.date.slice(0, 10)}`
                    : 'Earlier session'
                }
              </title>
            </path>
          {/if}
        {/each}
      {/if}
      {#if start && !preview && Number.isFinite(start.f0) && Number.isFinite(start.scale)}
        {@const [sx, sy] = toScreen(view, base.x(start.f0), base.y(start.scale))}
        <g aria-hidden="true" data-testid="map-start">
          <path d="M{sx} {sy - 7}l7 7l-7 7l-7 -7z" class="startmark" />
          <text x={sx - 12} y={sy + 4} text-anchor="end" class="startlab">Start</text>
        </g>
      {/if}
      {#if user && you}
        {@const [ux, uy] = toScreen(view, you.x, you.y)}

        <g transform="translate({ux} {uy})">
          <g class="drop">
            <circle r="15" class="halo-you" />
            <path
              d="M0 -10l10 10l-10 10l-10 -10z"
              class="you"
              data-testid="you"
            />
          </g>
          {#if !preview}
            <g class="youpill" transform="translate(14 -34)" aria-hidden="true">
              <rect x="0" y="0" width="46" height="26" rx="13" />
              <text x="23" y="17.5" text-anchor="middle">You</text>
            </g>
          {/if}
          {#if preview && youLabel}
            <g class="youlabel" transform="translate(14 22)" aria-hidden="true">
              <rect
                x="0"
                y="-12"
                width={youLabel.length * 7.4 + 20}
                height="24"
                rx="12"
              />
              <text x="10" y="4">{youLabel}</text>
            </g>
          {/if}
        </g>
      {/if}
      {#if hov && !preview && !hoverIsSel}
        <g transform="translate({hov.x} {hov.y})" aria-hidden="true">
          <g class="grow">
            {#if hov.shape === 'you'}
              <circle r="17" class="ring" />
            {:else}
              <path
                d={markerPath([[0, 0]], hov.shape, dotR * 1.6)}
                fill={hov.color}
                fill-opacity="0.9"
              />
              <circle
                r={dotR * 1.6 + 4}
                class="ring"
                style:stroke={hov.color}
              />
            {/if}
          </g>
        </g>
      {/if}
      {#if sel}
        <g
          transform="translate({sel.x} {sel.y})"
          aria-hidden="true"
          data-testid="selected-mark"
        >
          <g class="grow">
            {#if sel.shape === 'you'}
              <circle r="19" class="ring sel" />
            {:else}
              <path
                d={markerPath([[0, 0]], sel.shape, dotR * 1.6)}
                fill={sel.color}
              />
              <circle r={dotR * 1.6 + 9} class="ring sel" />
            {/if}
          </g>
        </g>
      {/if}
      <!-- favourites are drawn last, so a selected voice or you never hides a star -->
      {#each favs as fi (fi)}
        {@const [fx, fy] = toScreen(view, bx[fi], by[fi])}
        <g transform="translate({fx - 8} {fy - 8}) scale(.6667)" aria-hidden="true" data-testid="map-fav">
          <path d={STAR} class="favstar" />
        </g>
      {/each}
    </g>
  </svg>

  {#if hov && hoverRef && !hoverIsSel}
    <div
      class="ctip"
      aria-hidden="true"
      data-testid="hovercard"
      style="left:{hov.x}px;top:{hov.y}px;--tx:{hov.x > W - 270
        ? 'calc(-100% - 22px)'
        : '22px'};--ty:{hov.y > H * 0.78 ? 'calc(-100% + 24px)' : '-28px'}"
    >
      {#if hoverN >= 2}
        <div>
          <b>{hoverN} voices at this spot</b>
        </div>
        <div class="xs muted">Click to select</div>
      {:else if hoverRef.group}
        <div class="row">
          <svg width="14" height="14" viewBox="-8 -8 16 16" aria-hidden="true">
            <path
              d={markerPath([[0, 0]], hoverRef.shape, 5)}
              fill={hoverRef.color}
            />
          </svg>
          <b>{hoverRef.group}</b>
          {#if hoverRef.corpus}
            <span class="xs muted">{hoverRef.corpus}</span>
          {/if}
        </div>
        <div>
          <b>{hoverRef.f0} Hz</b> · <b>{hoverRef.scale}</b>
        </div>
        <div class="xs muted">
          Click to select{hoverRef.clip ? ` · has ${hoverRef.clip}` : ''}
        </div>
      {/if}
    </div>
  {:else if hov && hover?.kind === 'you' && user && !hoverIsSel}
    <div
      class="ctip"
      aria-hidden="true"
      style="left:{hov.x}px;top:{hov.y}px;--tx:22px;--ty:-28px"
    >
      <div><b>You</b></div>
      <div>
        <b>{user.f0.toFixed(0)} Hz</b> · <b>{fmtRes(user.scale)}</b>
      </div>
      <div class="xs muted">Click to select</div>
    </div>
  {/if}

  {#if hoverPast !== null && trail[hoverPast]?.id}
    {@const p = trail[hoverPast]}
    {@const [px, py] = toScreen(view, p.x, p.y)}
    <div
      class="ctip"
      aria-hidden="true"
      data-testid="pastcard"
      style="left:{px}px;top:{py}px;--tx:{px > W - 240
        ? 'calc(-100% - 24px)'
        : '24px'};--ty:{py > H * 0.7 ? 'calc(-100% + 20px)' : '-20px'}"
    >
      <div class="row">
        <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path
            d="M7 1.5L12.5 7L7 12.5L1.5 7Z"
            fill="none"
            stroke="currentColor"
            stroke-width="1.5"
          />
        </svg>
        <b>Your session</b>
        {#if p.date}
          <span class="xs muted">{dayOf(p.date)}</span>
        {/if}
      </div>
      <div>
        <b>{p.f0.toFixed(0)} Hz</b> · <b>{fmtRes(p.scale)}</b>
      </div>
      <div class="open">
        <ChevronRight size={14} aria-hidden="true" />Open session<kbd
          >click or Enter</kbd
        >
      </div>
    </div>
  {/if}

  {#if choose}
    <div
      class="chooser"
      role="group"
      aria-label="{choose.ids.length} voices at this spot"
      style="left:{Math.max(0, Math.min(choose.x, W - 240))}px;top:{Math.max(
        0,
        Math.min(choose.y + 12, H - 60 - Math.min(choose.ids.length, 4) * 44),
      )}px"
    >
      <strong>{choose.ids.length} voices at this spot</strong>
      {#each choose.ids as i (i)}
        <button
          type="button"
          class="choice"
          onclick={() => {
            choose = null;
            onselect({ kind: 'ref', index: i });
            svg?.focus();
          }}
        >
          <svg width="14" height="14" viewBox="-8 -8 16 16" aria-hidden="true">
            <path
              d={
                markerPath(
                  [[0, 0]],
                  !labels || reference.label[i] === 'F' ? 'circle' : 'triangle',
                  5,
                )
              }
              fill={
                !labels
                  ? 'var(--text-muted)'
                  : reference.label[i] === 'F'
                    ? 'var(--female)'
                    : 'var(--male)'
              }
            />
          </svg>
          {reference.f0[i].toFixed(0)} Hz, resonance {fmtRes(reference.scale[i])}
          <span class="muted">{describe(i)}</span>
        </button>
      {/each}
      <button
        type="button"
        class="choice closer"
        onclick={() => {
          choose = null;
          svg?.focus();
        }}
      >
        Close
      </button>
    </div>
  {/if}

  {#if !preview}<span class="sr-only" data-testid="domain">Showing {domainText}</span>{/if}
</div>

<style>
  .plot {
    position: relative;
    width: 100%;
    min-width: 0;
  }
  svg[data-testid="plot"] {
    display: block;
    background: transparent;
    touch-action: none;
    user-select: none;
    -webkit-user-select: none;
    cursor: grab;
  }
  svg.static,
  .preview svg {
    touch-action: pan-y pinch-zoom;
    cursor: pointer;
  }
  .youlabel rect {
    fill: var(--you);
  }
  .youlabel text {
    fill: var(--you-ring);
    font-size: 12px;
    font-weight: 600;
  }
  svg:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
  /* a pointer press focuses the map without a ring (a keyboard press brings it back) */
  svg.pointer,
  svg.pointer:focus,
  svg.pointer:focus-visible {
    outline: none;
  }
  .grid {
    stroke: var(--border-soft);
    stroke-width: 1;
    opacity: 0.6;
  }
  .tick,
  .axis {
    fill: var(--text-muted);
    font-size: 12.5px;
  }
  .axis {
    font-size: 13px;
  }
  .regions path {
    vector-effect: non-scaling-stroke;
    stroke-width: 1.2;
  }
  .trailline {
    fill: none;
    stroke: var(--text);
    stroke-opacity: 0.3;
    stroke-width: 1.5;
    stroke-dasharray: 4 4;
    vector-effect: non-scaling-stroke;
  }
  .past {
    fill: var(--surface);
    stroke: var(--text-muted);
    stroke-width: 1.5;
  }
  /* your 95% range: a soft teal band with a dashed outline, under the dots */
  .region {
    fill: var(--accent);
    fill-opacity: 0.1;
    stroke: var(--text);
    stroke-dasharray: 4 3;
    stroke-width: 1.25;
    vector-effect: non-scaling-stroke;
  }

  .halo-you {
    fill: var(--accent);
    fill-opacity: 0.22;
  }
  .you {
    fill: var(--text);
    stroke: var(--surface);
    stroke-width: 2.5;
    paint-order: stroke;
  }
  .ring {
    fill: none;
    stroke: var(--text);
    stroke-width: 2;
  }
  .ring.sel {
    stroke: var(--text);
    stroke-width: 2;
  }
  .grow {
    animation: grow var(--dur-1) var(--ease);
  }
  .drop {
    animation: drop var(--dur-3) var(--ease);
  }
  @keyframes grow {
    from {
      transform: scale(0.625);
    }
  }
  @keyframes drop {
    from {
      transform: translateY(-14px);
      opacity: 0;
    }
  }
  .ctip {
    position: absolute;
    z-index: var(--z-tooltip);
    transform: translate(var(--tx), var(--ty));
    pointer-events: none;
    min-width: 150px;
    padding: var(--sp-2) var(--sp-3);
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: var(--r-sm);
    box-shadow: var(--elev-2);
    font-size: var(--fs-sm);
  }
  .ctip .row {
    display: flex;
    flex-wrap: nowrap;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .ctip b {
    font-variant-numeric: tabular-nums;
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .ctip .open {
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
  .ctip kbd {
    margin-left: auto;
    padding-left: var(--sp-4);
    font: inherit;
    font-weight: var(--fw-medium);
    color: var(--text-muted);
  }
  .pastlink {
    cursor: pointer;
    outline: none;
  }
  .pastlink .hit {
    fill: transparent;
  }
  .pastlink:focus-visible .ring,
  .pastlink .ring {
    stroke: var(--text);
  }
  .pastlink:focus-visible .past,
  .past.on {
    stroke: var(--text);
  }
  .youpill rect {
    fill: var(--text);
  }
  .youpill text {
    fill: var(--bg);
    font-size: 13px;
    font-weight: 600;
  }
  .chooser {
    position: absolute;
    display: grid;
    gap: 2px;
    width: 15rem;
    max-height: 18rem;
    overflow: auto;
    padding: var(--space-2);
    background: var(--surface);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-md);
    box-shadow: var(--elev-2);
    font-size: var(--text-sm);
    animation: grow var(--dur-1) var(--ease);
  }
  .choice {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-2);
    min-height: var(--touch);
    padding: 0 var(--space-2);
    text-align: left;
    font: inherit;
    color: var(--text);
    background: transparent;
    border: 0;
    border-radius: var(--radius-sm);
    cursor: pointer;
    transition: background-color var(--dur-1) var(--ease);
  }
  .choice:hover {
    background: var(--accent-soft);
  }
  .choice.closer {
    color: var(--text-muted);
  }
  .muted {
    color: var(--text-muted);
  }
  .gtarget {
    fill: var(--accent-soft);
    fill-opacity: 0.55;
    stroke: var(--accent-data);
    stroke-width: 2;
    stroke-dasharray: 6 4;
  }
  .startmark {
    fill: var(--surface);
    stroke: var(--you);
    stroke-width: 2;
  }
  .startlab {
    font-size: 12px;
    font-weight: 600;
    fill: var(--text);
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 4px;
    stroke-linejoin: round;
  }
  .favstar {
    fill: var(--accent-data);
    stroke: var(--surface);
    stroke-width: 2.5;
  }
  .dir {
    fill: var(--text);
    font-weight: 600;
  }
  .halo {
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 4px;
    stroke-linejoin: round;
  }
</style>
