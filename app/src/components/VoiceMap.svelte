<script lang="ts">
  import {
    groupPoints,
    makeScales,
    markerPath,
    nearestMark,
    SIZE,
    summarize,
    type Hit,
    type MapUser,
  } from '../lib/mapgeom';
  import { nearestVoices, type Reference } from '../lib/reference';
  import { player } from '../lib/player.svelte';
  import ClipButton from './ClipButton.svelte';
  import Dialog from '../design/Dialog.svelte';
  import Button from '../design/Button.svelte';
  import Table2 from '@lucide/svelte/icons/table-2';
  import ChartScatter from '@lucide/svelte/icons/chart-scatter';

  let { reference, user: given }: { reference: Reference; user?: MapUser } =
    $props();
  // No pitch (too little steady voice) or no scale: you are absent from the map, with a note.
  const user = $derived(
    given && Number.isFinite(given.f0) && Number.isFinite(given.scale)
      ? given
      : undefined,
  );
  const sc = $derived(makeScales(reference, user));
  const xTicks = $derived(
    [70, 100, 150, 200, 300, 400].filter(
      (t) => t >= sc.x.domain()[0] && t <= sc.x.domain()[1],
    ),
  );
  const yTicks = $derived(sc.y.ticks(6));
  const GROUPS = [
    {
      label: 'F',
      shape: 'circle' as const,
      color: 'var(--female)',
      name: 'Female',
    },
    {
      label: 'M',
      shape: 'triangle' as const,
      color: 'var(--male)',
      name: 'Male',
    },
  ];
  const groups = $derived(
    GROUPS.map((g) => ({
      ...g,
      n: reference.label.filter((l) => l === g.label).length,
      d: markerPath(groupPoints(reference, g.label, sc.x, sc.y), g.shape, 2.6),
    })),
  );
  const summaries = $derived(GROUPS.map((g) => summarize(reference, g.label)));

  let hit = $state<Hit | null>(null);
  let view = $state<'plot' | 'table'>('plot');
  let svg: SVGSVGElement | undefined = $state();
  let tipEl: HTMLDivElement | undefined = $state();
  const inTip = (t: EventTarget | null) =>
    t instanceof Node && !!tipEl?.contains(t);
  const clipOf = (h: Hit | null) =>
    h?.kind === 'ref' ? (reference.clip?.[h.index] ?? '') : '';
  const near = $derived(
    user ? nearestVoices(reference, user.f0, user.scale, 5) : [],
  );
  const GROUP_NAME = (i: number) =>
    GROUPS.find((g) => g.label === reference.label[i])?.name ??
    'Reference speaker';
  // "Female, LibriSpeech": the corpus part is left out (with its comma) when the table has none.
  const describeVoice = (i: number) =>
    [GROUP_NAME(i), reference.corpus?.[i]].filter(Boolean).join(', ');
  // keyboard walk: reference speakers in pitch order
  const order = $derived(
    [...Array(reference.n).keys()].sort(
      (a, b) => reference.f0[a] - reference.f0[b],
    ),
  );

  function locate(e: MouseEvent) {
    if (!svg) return;
    const r = svg.getBoundingClientRect();
    const k = SIZE.w / r.width;
    hit = nearestMark(
      reference,
      user,
      sc.x,
      sc.y,
      (e.clientX - r.left) * k,
      (e.clientY - r.top) * k,
      14 * k,
      24 * k,
    );
  }
  function key(e: KeyboardEvent) {
    if (e.key === 'Escape') hit = null;
    else if ((e.key === 'Enter' || e.key === ' ') && clipOf(hit)) {
      e.preventDefault();
      player.toggle(clipOf(hit));
    } else if (e.key === 'Home' && user) hit = { kind: 'you', index: 0 };
    else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      e.preventDefault();
      const d = e.key === 'ArrowRight' ? 1 : -1;
      const pos =
        hit?.kind === 'ref'
          ? order.indexOf(hit.index)
          : Math.floor(order.length / 2);
      const next = Math.min(order.length - 1, Math.max(0, pos + (hit ? d : 0)));
      hit = { kind: 'ref', index: order[next] };
    }
  }
  const fmtCi = (c: [number, number] | null, d: number) =>
    c ? ` (95% range ${c[0].toFixed(d)} to ${c[1].toFixed(d)})` : '';
  const tip = $derived.by(() => {
    if (!hit) return null;
    if (hit.kind === 'you' && user) {
      return {
        x: sc.x(user.f0),
        y: sc.y(user.scale),
        clip: '',
        what: '',
        lead: `You: ${user.f0.toFixed(0)} Hz, scale ${user.scale.toFixed(2)}`,
        rest: `Pitch${fmtCi(user.f0Ci, 0)}; scale${fmtCi(user.ci, 2)}`,
      };
    }
    const i = hit.index;
    return {
      x: sc.x(reference.f0[i]),
      y: sc.y(reference.scale[i]),
      lead: `${reference.f0[i].toFixed(0)} Hz, scale ${reference.scale[i].toFixed(2)}`,
      rest: describeVoice(i),
      clip: reference.clip?.[i] ?? '',
      what: `${reference.f0[i].toFixed(0)} Hz, scale ${reference.scale[i].toFixed(2)}`,
    };
  });
</script>

<div class="map">
  {#if given && !user}
    <p class="small muted" role="note">
      Your pitch could not be measured, so you are not shown on the map.
    </p>
  {/if}
  <ul class="legend" aria-label="Legend">
    {#each groups as g (g.label)}
      <li>
        <svg width="16" height="16" viewBox="-8 -8 16 16" aria-hidden="true">
          <path
            d={markerPath([[0, 0]], g.shape, 5)}
            fill={g.color}
            fill-opacity="0.75"
            stroke={g.color}
          />
        </svg>
        {g.name} ({g.n})
      </li>
    {/each}
    {#if user}
      <li>
        <svg width="16" height="16" viewBox="-8 -8 16 16" aria-hidden="true">
          <path d="M0 -7L7 0L0 7L-7 0Z" class="you" />
        </svg>
        You, with 95% ranges
      </li>
    {/if}
  </ul>
  <div class="row small">
    <Button
      icon={view === 'plot' ? Table2 : ChartScatter}
      aria-pressed={view === 'table'}
      onclick={() => (view = view === 'plot' ? 'table' : 'plot')}
    >
      {view === 'plot' ? 'Show as table' : 'Show as plot'}
    </Button>
    <Dialog title="About the Female and Male labels" trigger="About the labels">
      <p>
        Female and Male are the labels in the metadata of the reference corpora
        (LibriSpeech and VCTK). They are the datasets' self-reported labels, and
        may not match how each person describes themselves.
      </p>
    </Dialog>
  </div>

  {#if view === 'plot'}
    <div class="plotwrap">
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
      <svg
        bind:this={svg}
        viewBox="0 0 {SIZE.w} {SIZE.h}"
        role="application"
        tabindex="0"
        aria-label="Pitch and resonance map. Arrow keys step through reference speakers, Home jumps to you."
        onpointermove={locate}
        onpointerdown={locate}
        onclick={(e) => {
          locate(e);
          const c = clipOf(hit);
          if (c) player.toggle(c);
        }}
        onpointerleave={
          (e) =>
            e.pointerType === 'mouse' &&
            !inTip(e.relatedTarget) &&
            (hit = null)
        }
        onkeydown={key}
        onblur={(e) => inTip(e.relatedTarget) || (hit = null)}
      >
        {#each yTicks as t (t)}
          <line
            x1={SIZE.l}
            x2={SIZE.w - SIZE.r}
            y1={sc.y(t)}
            y2={sc.y(t)}
            class="grid"
          />
          <text
            x={SIZE.l - 8}
            y={sc.y(t)}
            class="tick"
            text-anchor="end"
            dominant-baseline="middle"
            >{t.toFixed(2)}</text
          >
        {/each}
        {#each xTicks as t (t)}
          <line
            x1={sc.x(t)}
            x2={sc.x(t)}
            y1={SIZE.t}
            y2={SIZE.h - SIZE.b}
            class="grid"
          />
          <text
            x={sc.x(t)}
            y={SIZE.h - SIZE.b + 18}
            class="tick"
            text-anchor="middle"
            >{t}</text
          >
        {/each}
        <text
          x={(SIZE.l + SIZE.w - SIZE.r) / 2}
          y={SIZE.h - 8}
          class="axis"
          text-anchor="middle"
        >
          Typical pitch (Hz, log scale)
        </text>
        <text
          transform="translate(16 {(SIZE.t + SIZE.h - SIZE.b) / 2}) rotate(-90)"
          class="axis"
          text-anchor="middle"
        >
          Resonance scale
        </text>
        {#each groups as g (g.label)}
          <path
            d={g.d}
            fill={g.color}
            fill-opacity="0.3"
            stroke={g.color}
            stroke-opacity="0.55"
            stroke-width="0.8"
          />
        {/each}
        {#if user}
          {@const ux = sc.x(user.f0)}
          {@const uy = sc.y(user.scale)}
          {#if user.f0Ci}
            <line
              x1={sc.x(user.f0Ci[0])}
              x2={sc.x(user.f0Ci[1])}
              y1={uy}
              y2={uy}
              class="ci"
            />
            <line
              x1={sc.x(user.f0Ci[0])}
              x2={sc.x(user.f0Ci[0])}
              y1={uy - 6}
              y2={uy + 6}
              class="ci"
            />
            <line
              x1={sc.x(user.f0Ci[1])}
              x2={sc.x(user.f0Ci[1])}
              y1={uy - 6}
              y2={uy + 6}
              class="ci"
            />
          {/if}
          <line
            x1={ux}
            x2={ux}
            y1={sc.y(user.ci[0])}
            y2={sc.y(user.ci[1])}
            class="ci"
          />
          <line
            x1={ux - 6}
            x2={ux + 6}
            y1={sc.y(user.ci[0])}
            y2={sc.y(user.ci[0])}
            class="ci"
          />
          <line
            x1={ux - 6}
            x2={ux + 6}
            y1={sc.y(user.ci[1])}
            y2={sc.y(user.ci[1])}
            class="ci"
          />
          <path
            d="M{ux} {uy - 9}l9 9l-9 9l-9 -9z"
            class="you"
            data-testid="you"
          />
        {/if}
        {#if tip}
          <circle cx={tip.x} cy={tip.y} r="9" class="halo" />
        {/if}
      </svg>
      {#if tip}
        <div
          class="tip"
          role="status"
          bind:this={tipEl}
          onpointerleave={
            (e) =>
              e.pointerType === 'mouse' &&
              e.relatedTarget !== svg &&
              (hit = null)
          }
          onfocusout={
            (e) =>
              !inTip(e.relatedTarget) &&
              e.relatedTarget !== svg &&
              (hit = null)
          }
          style="left:{(tip.x / SIZE.w) * 100}%;top:{(tip.y / SIZE.h) * 100}%;--tx:{tip.x > SIZE.w * 0.6 ? 'calc(-100% - 12px)' : '12px'};--ty:{tip.y < SIZE.h * 0.25 ? '14px' : '-110%'}"
        >
          <strong>{tip.lead}</strong>
          <span>{tip.rest}</span>
          {#if tip.clip}
            <ClipButton clip={tip.clip} what={tip.what} />
          {/if}
        </div>
      {/if}
    </div>
  {:else}
    <table class="data">
      <caption class="sr-only">
        Reference speakers and you
      </caption>
      <thead>
        <tr>
          <th scope="col">Group</th>
          <th scope="col">n</th>
          <th scope="col">Pitch, median (10th to 90th), Hz</th>
          <th scope="col">Scale, median (10th to 90th)</th>
        </tr>
      </thead>
      <tbody>
        {#each summaries as g (g.label)}
          <tr>
            <th scope="row">{GROUPS.find((x) => x.label === g.label)?.name}</th>
            <td>{g.n}</td>
            <td>
              {g.f0Median.toFixed(0)} ({g.f0Lo.toFixed(0)} to
              {g.f0Hi.toFixed(0)})
            </td>
            <td>
              {g.scaleMedian.toFixed(2)} ({g.scaleLo.toFixed(2)} to
              {g.scaleHi.toFixed(2)})
            </td>
          </tr>
        {/each}
        {#if user}
          <tr>
            <th scope="row">You (95% range)</th>
            <td>1</td>
            <td>{user.f0.toFixed(0)}{fmtCi(user.f0Ci, 0)}</td>
            <td>{user.scale.toFixed(2)}{fmtCi(user.ci, 2)}</td>
          </tr>
        {/if}
      </tbody>
    </table>
  {/if}
  {#if near.length}
    <section class="near" aria-labelledby="near-h">
      <h3 id="near-h">Voices near you</h3>
      <p class="small muted">
        The five closest reference speakers in pitch and resonance.
      </p>
      <ol>
        {#each near as n (n.index)}
          {@const i = n.index}
          <li>
            <ClipButton
              clip={reference.clip?.[i] ?? ''}
              what="{reference.f0[i].toFixed(0)} Hz, scale {reference.scale[i].toFixed(2)}"
            />
            <span>
              {reference.f0[i].toFixed(0)} Hz, scale
              {reference.scale[i].toFixed(2)}
              <span class="muted small">
                {describeVoice(i)}
              </span>
            </span>
          </li>
        {/each}
      </ol>
    </section>
  {/if}
</div>

<style>
  .map {
    display: grid;
    gap: var(--space-3);
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-5);
    list-style: none;
    margin: 0;
    padding: 0;
    color: var(--text);
  }
  .legend li {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .plotwrap {
    position: relative;
    max-width: 40rem;
  }
  svg[role="application"] {
    width: 100%;
    height: auto;
    display: block;
    touch-action: manipulation;
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-md);
  }
  .grid {
    stroke: var(--border-soft);
    stroke-width: 1;
    opacity: 0.6;
  }
  .tick,
  .axis {
    fill: var(--text-muted);
    font-size: 12px;
  }
  .axis {
    font-size: 13px;
  }
  .you {
    fill: var(--text);
    stroke: var(--surface);
    stroke-width: 2;
  }
  .ci {
    stroke: var(--text);
    stroke-width: 2;
    stroke-linecap: round;
  }
  .halo {
    fill: none;
    stroke: var(--text);
    stroke-width: 2;
  }
  .tip {
    position: absolute;
    transform: translate(var(--tx), var(--ty));
    display: grid;
    gap: 2px;
    max-width: 16rem;
    padding: var(--space-2) var(--space-3);
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    font-size: var(--text-sm);
  }
  .near h3 {
    margin: 0;
  }
  .near ol {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-2);
  }
  .near li {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--space-3);
  }
  .tip span {
    color: var(--text-muted);
  }
  .data {
    border-collapse: collapse;
    font-size: var(--text-sm);
  }
  .data th,
  .data td {
    padding: var(--space-2) var(--space-3);
    border-bottom: 1px solid var(--border-soft);
    text-align: left;
  }
</style>
