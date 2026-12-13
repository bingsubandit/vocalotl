<script lang="ts">
  // The map page body: filter chips, the zoomable plot, the selection panel (side panel, in-page card or bottom sheet in
  // full-screen Explore), the table view and "Voices near you". `variant="preview"` is the static embed (click opens #/map).
  import { onMount } from 'svelte';
  import {
    summarize,
    type Hit,
    type MapPast,
    type MapUser,
  } from '../lib/mapgeom';
  import {
    ALL_ON,
    chipCounts,
    visibleMask,
    type Filters,
  } from '../lib/mapfilter';
  import { nearestVoices, type Reference } from '../lib/reference';
  import Dialog from '../design/Dialog.svelte';
  import Button from '../design/Button.svelte';
  import ClipButton from './ClipButton.svelte';
  import MapPlot from './MapPlot.svelte';
  import MapFilters from './MapFilters.svelte';
  import MapPanel from './MapPanel.svelte';
  import Table2 from '@lucide/svelte/icons/table-2';
  import ChartScatter from '@lucide/svelte/icons/chart-scatter';
  import X from '@lucide/svelte/icons/x';

  let {
    reference: given_ref,
    user: given,
    past = [],
    variant = 'full',
    href = '#/map',
    youLabel,
  }: {
    reference: Reference;
    user?: MapUser;
    /** Earlier sessions, oldest first, drawn as a faded trail to you. */
    past?: MapPast[];
    /** `preview`: static, no zoom or controls, a click opens the Map page. */
    variant?: 'full' | 'preview';
    /** Where a click on the preview goes (the Map focused on a session: `#/map?session=<id>`). */
    href?: string;
    /** A short label drawn next to your point in the preview (the session's date). */
    youLabel?: string;
  } = $props();
  // The table arrives as deep reactive state from the app; the map reads it thousands of times per frame, so it works on a
  // plain copy.
  const reference = $derived($state.snapshot(given_ref) as Reference);
  // No pitch (too little steady voice) or no scale: you are absent from the map, with a note.
  const user = $derived(
    given && Number.isFinite(given.f0) && Number.isFinite(given.scale)
      ? given
      : undefined,
  );
  const trail = $derived(
    user
      ? past.filter((p) => Number.isFinite(p.f0) && Number.isFinite(p.scale))
      : [],
  );
  const GROUPS = [
    { label: 'F', name: 'Female' },
    { label: 'M', name: 'Male' },
  ];

  let filters = $state<Filters>({ ...ALL_ON });
  const mask = $derived(visibleMask(reference, filters));
  const counts = $derived(chipCounts(reference, filters));
  const summaries = $derived(
    GROUPS.map((g) => summarize(reference, g.label, mask)),
  );

  let selected = $state<Hit | null>(null);
  let view = $state<'plot' | 'table'>('plot');
  let mobile = $state(false);
  let exploring = $state(false);
  let sheetH = $state(0);
  let dlg: HTMLDialogElement | undefined = $state();
  onMount(() => {
    const q = window.matchMedia?.('(max-width: 719px)');
    if (!q) return;
    mobile = q.matches;
    const f = () => (mobile = q.matches);
    q.addEventListener('change', f);
    return () => q.removeEventListener('change', f);
  });
  $effect(() => {
    if (!exploring || !dlg || dlg.open) return;
    if (typeof dlg.showModal === 'function') dlg.showModal();
    else dlg.setAttribute('open', '');
  });

  const near = $derived(
    user && variant === 'full'
      ? nearestVoices(reference, user.f0, user.scale, 5)
      : [],
  );
  const GROUP_NAME = (i: number) =>
    GROUPS.find((g) => g.label === reference.label[i])?.name ??
    'Reference speaker';
  // "Female, LibriSpeech": the corpus part is left out (with its comma) when the table has none.
  const describeVoice = (i: number) =>
    [GROUP_NAME(i), reference.corpus?.[i]].filter(Boolean).join(', ');
  const fmtCi = (c: [number, number] | null, d: number) =>
    c ? ` (95% range ${c[0].toFixed(d)} to ${c[1].toFixed(d)})` : '';
  // read out when the selection changes (the visible panel is not a live region)
  const status = $derived.by(() => {
    if (!selected) return '';
    if (selected.kind === 'you' && user)
      return `You: ${user.f0.toFixed(0)} Hz, scale ${user.scale.toFixed(2)}. Pitch${fmtCi(user.f0Ci, 0)}; scale${fmtCi(user.ci, 2)}`;
    const i = selected.index;
    return `${reference.f0[i].toFixed(0)} Hz, scale ${reference.scale[i].toFixed(2)}. ${describeVoice(i)}`;
  });
  const panelMode = $derived(
    exploring ? 'sheet' : mobile ? 'inline' : ('side' as const),
  );
</script>

{#snippet plot(interactive: boolean, fill: boolean)}
  <MapPlot
    {reference}
    {user}
    past={trail}
    {mask}
    {selected}
    onselect={(h) => (selected = h)}
    {interactive}
    {fill}
    inset={exploring && selected ? sheetH : 0}
    onexplore={!interactive && mobile ? () => (exploring = true) : undefined}
    describe={describeVoice}
  />
{/snippet}

{#if variant === 'preview'}
  <div class="preview">
    <MapPlot
      {reference}
      {user}
      past={trail}
      {mask}
      selected={null}
      onselect={() => {}}
      interactive={false}
      preview
      {youLabel}
      describe={describeVoice}
    />
    <!-- an empty link laid over the plot: its name is its label, not the plot's tick numbers -->
    <a class="cover" {href} aria-label="Open the map"></a>
  </div>
{:else}
  <div class="map">
    {#if given && !user}
      <p class="small muted" role="note">
        Your pitch could not be measured, so you are not shown on the map.
      </p>
    {/if}
    {#if !exploring}
      <MapFilters bind:filters {counts} />
    {/if}
    <div class="row small">
      <ul class="legend" aria-label="Legend">
        {#if user}
          <li>
            <svg
              width="16"
              height="16"
              viewBox="-8 -8 16 16"
              aria-hidden="true"
            >
              <path d="M0 -7L7 0L0 7L-7 0Z" class="you" />
            </svg>
            You, with 95% ranges
          </li>
        {/if}
        <li class="muted">
          Shaded areas hold 50% and 90% of each group; zoom in for single voices
        </li>
      </ul>
      <span class="muted" aria-live="polite" data-testid="shown">
        Showing {counts.shown} of {counts.total} voices
      </span>
    </div>
    <div class="row small">
      <Button
        variant="tonal"
        icon={view === 'plot' ? Table2 : ChartScatter}
        aria-pressed={view === 'table'}
        onclick={() => (view = view === 'plot' ? 'table' : 'plot')}
      >
        {view === 'plot' ? 'Show as table' : 'Show as plot'}
      </Button>
      <Dialog
        title="About the Female and Male labels"
        trigger="About the labels"
      >
        <p>
          Female and Male are the labels in the metadata of the reference
          corpora (LibriSpeech and VCTK). They are the datasets' self-reported
          labels, and may not match how each person describes themselves.
        </p>
      </Dialog>
    </div>
    <p class="sr-only" role="status">{status}</p>

    {#if view === 'plot'}
      {#if exploring}
        <p class="muted small">The map is open full screen.</p>
      {:else}
        <div class="layout">
          {@render plot(!mobile, false)}
          <MapPanel
            {reference}
            {user}
            {selected}
            mode={panelMode}
            onclose={() => (selected = null)}
            describe={describeVoice}
          />
        </div>
      {/if}
    {:else}
      <table class="data">
        <caption class="sr-only">
          Reference speakers and you, for the voices the filters show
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
            <tr data-group={g.label}>
              <th scope="row">
                {GROUPS.find((x) => x.label === g.label)?.name}
              </th>
              <td data-testid="n-{g.label}">{g.n}</td>
              {#if g.n}
                <td>
                  {g.f0Median.toFixed(0)} ({g.f0Lo.toFixed(0)} to
                  {g.f0Hi.toFixed(0)})
                </td>
                <td>
                  {g.scaleMedian.toFixed(2)} ({g.scaleLo.toFixed(2)} to
                  {g.scaleHi.toFixed(2)})
                </td>
              {:else}
                <td colspan="2" class="muted">No voices with these filters</td>
              {/if}
            </tr>
          {/each}
          {#if user}
            <tr>
              <th scope="row">You (95% range)</th>
              <td>1</td>
              <td>{user.f0.toFixed(0)}{fmtCi(user.f0Ci, 0)}</td>
              <td>{user.scale.toFixed(2)}{fmtCi(user.ci, 2)}</td>
            </tr>
            {#each trail as p, i (i)}
              <tr class="muted">
                <th scope="row">
                  Earlier session{p.date ? `, ${p.date.slice(0, 10)}` : ''}
                </th>
                <td>1</td>
                <td>{p.f0.toFixed(0)}</td>
                <td>{p.scale.toFixed(2)}</td>
              </tr>
            {/each}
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

  {#if exploring}
    <dialog
      bind:this={dlg}
      class="explore"
      aria-label="Explore the map"
      oncancel={() => (exploring = false)}
      onclose={() => (exploring = false)}
    >
      <div class="exbody">
        <div class="extop">
          <strong>Explore</strong>
          <Button
            variant="tonal"
            icon={X}
            onclick={() => {
              exploring = false;
            }}
            >Close</Button
          >
        </div>
        <div class="exchips"><MapFilters bind:filters {counts} /></div>
        <p class="sr-only" role="status">{status}</p>
        {@render plot(true, true)}
        <MapPanel
          {reference}
          {user}
          {selected}
          mode="sheet"
          onclose={() => (selected = null)}
          describe={describeVoice}
          bind:height={sheetH}
        />
      </div>
    </dialog>
  {/if}
{/if}

<style>
  .map {
    display: grid;
    gap: var(--space-3);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2) var(--space-4);
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-4);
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
  .you {
    fill: var(--text);
    stroke: var(--surface);
    stroke-width: 2;
  }
  .layout {
    display: grid;
    gap: var(--space-3);
    align-items: start;
  }
  @media (min-width: 720px) {
    .layout {
      grid-template-columns: minmax(0, 1fr) 17rem;
    }
  }
  .preview {
    position: relative;
    display: block;
    border-radius: var(--radius-md);
    transition: box-shadow var(--dur-2) var(--ease);
  }
  .cover:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
  .cover {
    position: absolute;
    inset: 0;
    border-radius: var(--radius-md);
  }
  .preview:hover {
    box-shadow: var(--elev-2);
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
  .muted {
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
  .explore {
    position: fixed;
    inset: 0;
    width: 100%;
    max-width: none;
    height: 100dvh;
    max-height: none;
    margin: 0;
    padding: 0;
    border: 0;
    background: var(--bg);
    color: var(--text);
  }
  .exbody {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    height: 100%;
    padding: var(--space-2) var(--space-2) 0;
  }
  .extop {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .exchips {
    overflow-x: auto;
    flex: none;
  }
  .exchips :global(.chips) {
    flex-wrap: nowrap;
    width: max-content;
  }
  .exbody :global(.panel.sheet) {
    flex: none;
    margin: 0 calc(-1 * var(--space-2));
  }
</style>
