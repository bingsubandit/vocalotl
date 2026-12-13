<script lang="ts">
  // Filter chips of the map (design system Chip): group, dataset and "has clip", with live counts. Each chip is a toggle
  // (aria-pressed): pressed means the voices are shown. The group chips double as the legend (marker shape, colour and name).
  import type { Counts, Filters } from '../lib/mapfilter';
  import Chip from '../design/Chip.svelte';
  import Volume2 from '@lucide/svelte/icons/volume-2';

  let { filters = $bindable(), counts }: { filters: Filters; counts: Counts } =
    $props();
</script>

<div class="chips" role="group" aria-label="Filter voices">
  <Chip
    group="female"
    bind:pressed={filters.female}
    count={counts.female.toLocaleString('en')}
    data-chip="female"
    >Female</Chip
  >
  <Chip
    group="male"
    bind:pressed={filters.male}
    count={counts.male.toLocaleString('en')}
    data-chip="male"
    >Male</Chip
  >
  <span class="sep" aria-hidden="true"></span>
  <Chip
    bind:pressed={filters.librispeech}
    count={counts.librispeech.toLocaleString('en')}
    data-chip="librispeech"
    >LibriSpeech</Chip
  >
  <Chip
    bind:pressed={filters.vctk}
    count={counts.vctk.toLocaleString('en')}
    data-chip="vctk"
    >VCTK</Chip
  >
  <span class="sep" aria-hidden="true"></span>
  <Chip
    icon={Volume2}
    bind:pressed={filters.clipOnly}
    count={counts.clip.toLocaleString('en')}
    data-chip="clipOnly"
    >Has clip</Chip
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
