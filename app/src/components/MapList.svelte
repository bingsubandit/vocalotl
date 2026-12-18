<script lang="ts">
  import { resPct } from '../lib/resonance';
  // The Map's List view: the voices closest to you with the difference on each axis and its 95% range, clip or no clip, the
  // dataset, and the gender label only when labels are on. A table on a wide screen, a list on a phone.
  // Mockup: docs/design/mockups/map-free.html (?v=list).
  import Star from '@lucide/svelte/icons/star';
  import Locate from '@lucide/svelte/icons/locate-fixed';
  import Volume2 from '@lucide/svelte/icons/volume-2';
  import VolumeX from '@lucide/svelte/icons/volume-x';
  import ClipButton from './ClipButton.svelte';
  import IconButton from '../design/IconButton.svelte';
  import { closestList } from '../lib/maplist';
  import type { MapUser } from '../lib/mapgeom';
  import type { Reference } from '../lib/reference';
  import { media } from '../lib/media.svelte';

  let {
    reference,
    mask,
    user,
    favs,
    canFav,
    labels,
    onfav,
    onshow,
  }: {
    reference: Reference;
    mask: boolean[];
    user?: MapUser;
    favs: ReadonlySet<string>;
    /** There is a goal to hold favourites. */
    canFav: boolean;
    labels: boolean;
    onfav: (clip: string) => void;
    onshow: (i: number) => void;
  } = $props();

  const anchor = $derived(
    user ?? {
      id: undefined,
      date: undefined,
      f0: [...reference.f0].sort((a, b) => a - b)[reference.n >> 1] ?? 180,
      scale: [...reference.scale].sort((a, b) => a - b)[reference.n >> 1] ?? 1,
      f0Ci: null,
      ci: null,
    },
  );
  const rows = $derived(
    closestList(reference, mask, anchor as Parameters<typeof closestList>[2], media.compact ? 6 : 10),
  );
  const sg = (v: number, d: number) => {
    const r = Number(v.toFixed(d));
    return r === 0 ? (0).toFixed(d) : `${r < 0 ? '−' : '+'}${Math.abs(r).toFixed(d)}`;
  };
</script>

<section class="card tablecard" aria-labelledby="lt" data-testid="map-list">
  <div class="head">
    <h2 id="lt">{user ? 'Closest to you' : 'Typical voices'}</h2>
    <span class="xs muted">{mask.filter(Boolean).length.toLocaleString('en')} voices</span>
  </div>
  {#if rows.length === 0}
    <p class="sm muted pad">No voices match these filters.</p>
  {:else if !media.compact}
    <table class="vt">
      <caption class="sr-only">Comparison voices{user ? ' closest to you' : ''}, with the difference from you and its 95% range</caption>
      <thead>
        <tr>
          {#if canFav}<th scope="col"><span class="sr-only">Favourite</span></th>{/if}
          <th scope="col">Play</th>
          <th scope="col" class="r">Pitch</th>
          <th scope="col" class="r">Resonance</th>
          {#if user}
            <th scope="col">Pitch vs you</th>
            <th scope="col">Resonance vs you</th>
          {/if}
          <th scope="col">Clip</th>
          {#if labels}<th scope="col">Self-reported</th>{/if}
          <th scope="col">Dataset</th>
          <th scope="col"><span class="sr-only">Show on map</span></th>
        </tr>
      </thead>
      <tbody>
        {#each rows as r (r.i)}
          <tr data-testid="list-row">
            {#if canFav}
              <td>
                <span class="favbtn" class:on={favs.has(r.clip)}>
                  <IconButton icon={Star} size={18} label={favs.has(r.clip) ? 'Remove from favourites' : 'Add to favourites'} aria-pressed={favs.has(r.clip)} disabled={!r.clip} onclick={() => onfav(r.clip)} />
                </span>
              </td>
            {/if}
            <td>{#if r.clip}<ClipButton clip={r.clip} what="{r.f0.toFixed(0)} Hz, resonance {resPct(r.scale)} %" />{:else}<span class="sr-only">No clip</span>{/if}</td>
            <td class="r"><b>{r.f0.toFixed(0)}</b> Hz</td>
            <td class="r"><b>{resPct(r.scale)}</b> %</td>
            {#if user}
              <td><b>{sg(r.st[0], 1)}</b> <span class="muted">{sg(r.st[1], 1)} to {sg(r.st[2], 1)} st</span></td>
              <td><b>{sg(r.sc[0] * 100, 0)}</b> <span class="muted">{sg(r.sc[1] * 100, 0)} to {sg(r.sc[2] * 100, 0)} pts</span></td>
            {/if}
            <td>
              <span class="aud">
                {#if r.clip}<Volume2 size={16} aria-hidden="true" />{r.dur ? `${r.dur.toFixed(1)} s` : 'Clip'}{:else}<VolumeX size={16} aria-hidden="true" />No clip{/if}
              </span>
            </td>
            {#if labels}<td>{r.label}</td>{/if}
            <td class="muted">{r.corpus}</td>
            <td><IconButton icon={Locate} size={18} label="Show {r.f0.toFixed(0)} Hz, resonance {resPct(r.scale)} % on the map" onclick={() => onshow(r.i)} /></td>
          </tr>
        {/each}
      </tbody>
    </table>
  {:else}
    <div class="vrows">
      {#each rows as r (r.i)}
        <div class="li" data-testid="list-row">
          {#if r.clip}
            <ClipButton clip={r.clip} what="{r.f0.toFixed(0)} Hz, resonance {resPct(r.scale)} %" />
          {:else}
            <span class="noclip" aria-hidden="true"><VolumeX size={18} /></span>
          {/if}
          <div class="body">
            <div class="main-t num">{r.f0.toFixed(0)} Hz · {resPct(r.scale)} %{#if labels} <span class="xs muted">{r.label}</span>{/if}</div>
            {#if user}
              <div class="xs num">Pitch <b>{sg(r.st[0], 1)}</b> <span class="muted">{sg(r.st[1], 1)} to {sg(r.st[2], 1)} st</span></div>
              <div class="xs num">Resonance <b>{sg(r.sc[0] * 100, 0)}</b> <span class="muted">{sg(r.sc[1] * 100, 0)} to {sg(r.sc[2] * 100, 0)} pts</span></div>
            {/if}
            <div class="xs muted">{r.clip ? (r.dur ? `${r.dur.toFixed(1)} s clip` : 'Clip') : 'No clip'} · {r.corpus}</div>
          </div>
          {#if canFav}
            <span class="favbtn" class:on={favs.has(r.clip)}>
              <IconButton icon={Star} size={18} label={favs.has(r.clip) ? 'Remove from favourites' : 'Add to favourites'} aria-pressed={favs.has(r.clip)} disabled={!r.clip} onclick={() => onfav(r.clip)} />
            </span>
          {/if}
          <IconButton icon={Locate} size={18} label="Show {r.f0.toFixed(0)} Hz, resonance {resPct(r.scale)} % on the map" onclick={() => onshow(r.i)} />
        </div>
      {/each}
    </div>
  {/if}
</section>

<style>
  .tablecard {
    padding: 0;
    overflow: hidden;
  }
  .head {
    display: flex;
    align-items: baseline;
    gap: var(--sp-3);
    padding: var(--sp-4) var(--sp-5) var(--sp-2);
  }
  .head h2 {
    margin: 0;
    font-size: var(--fs-md);
  }
  .pad {
    padding: 0 var(--sp-5) var(--sp-4);
  }
  .vt {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--fs-sm);
  }
  .vt th {
    text-align: left;
    font-weight: var(--fw-semibold);
    color: var(--text-muted);
    font-size: var(--fs-xs);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: var(--sp-2) var(--sp-3);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }
  .vt td {
    padding: var(--sp-2) var(--sp-3);
    border-bottom: 1px solid var(--border);
    font-variant-numeric: tabular-nums;
    vertical-align: middle;
    white-space: nowrap;
  }
  .vt th.r,
  .vt td.r {
    text-align: right;
  }
  .aud {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--text-muted);
  }
  .vrows {
    display: flex;
    flex-direction: column;
    padding: 0 var(--sp-2) var(--sp-2);
  }
  .li {
    display: flex;
    align-items: flex-start;
    gap: var(--sp-3);
    padding: var(--sp-3) var(--sp-2);
  }
  .li + .li {
    border-top: 1px solid var(--border);
  }
  .li .body {
    flex: 1;
    min-width: 0;
  }
  .main-t {
    font-weight: var(--fw-semibold);
  }
  .noclip {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    color: var(--text-muted);
    opacity: 0.6;
  }
  .favbtn :global(.iconbtn) {
    color: var(--text-muted);
  }
  .favbtn.on :global(.iconbtn) {
    color: var(--accent-link, var(--accent));
  }
  .favbtn.on :global(svg) {
    fill: currentColor;
  }
</style>
