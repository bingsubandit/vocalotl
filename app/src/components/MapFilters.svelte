<script lang="ts">
  // Filter chips of the map (design system Chip). Each is a toggle (aria-pressed): pressed means shown. "Gender labels"
  // switches the corpus's self-reported labels on (default) or off (every voice one grey dot); "Your target" and
  // "Favourites" belong to the goal and appear with one. Mockup: docs/design/mockups/map-free.html.
  import type { Counts, Filters } from '../lib/mapfilter';
  import Chip from '../design/Chip.svelte';
  import Volume2 from '@lucide/svelte/icons/volume-2';
  import Tag from '@lucide/svelte/icons/tag';
  import Star from '@lucide/svelte/icons/star';

  let {
    filters = $bindable(),
    counts,
    labels = $bindable(true),
    showTarget = $bindable(true),
    hasTarget = false,
    favCount = null,
  }: {
    filters: Filters;
    counts: Counts;
    labels: boolean;
    showTarget?: boolean;
    /** The goal has a target area to show. */
    hasTarget?: boolean;
    /** Number of favourite voices; null: there is no goal to hold them. */
    favCount?: number | null;
  } = $props();
</script>

<div class="chips" role="group" aria-label="Show">
  <Chip icon={Tag} bind:pressed={labels} data-chip="labels">Gender labels</Chip>
  <span class="sep" aria-hidden="true"></span>
  {#if hasTarget}
    <Chip bind:pressed={showTarget} data-chip="target">Your target</Chip>
  {/if}
  {#if favCount !== null}
    <Chip
      icon={Star}
      bind:pressed={filters.favOnly}
      count={favCount}
      data-chip="favourites">Favourites</Chip
    >
    <span class="sep" aria-hidden="true"></span>
  {/if}
  <Chip
    bind:pressed={filters.librispeech}
    count={counts.librispeech.toLocaleString('en')}
    data-chip="librispeech">LibriSpeech</Chip
  >
  <Chip
    bind:pressed={filters.vctk}
    count={counts.vctk.toLocaleString('en')}
    data-chip="vctk">VCTK</Chip
  >
  <span class="sep" aria-hidden="true"></span>
  <Chip
    icon={Volume2}
    bind:pressed={filters.clipOnly}
    count={counts.clip.toLocaleString('en')}
    data-chip="clipOnly">Has clip</Chip
  >
</div>

<style>
  .chips {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--sp-2);
  }
  .sep {
    width: 1px;
    height: 24px;
    margin: 0 var(--sp-1);
    background: var(--border);
  }
  /* phone: one row that scrolls sideways, the last chip fading out at the edge */
  @media (max-width: 639px) {
    .chips {
      flex-wrap: nowrap;
      overflow-x: auto;
      margin-right: calc(-1 * var(--sp-4));
      padding-right: var(--sp-4);
      scrollbar-width: none;
      mask-image: linear-gradient(
        to right,
        #000 calc(100% - 40px),
        transparent
      );
    }
  }
</style>
