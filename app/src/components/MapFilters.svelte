<script lang="ts">
  // Filter chips of the map: group, dataset and "has clip", with live counts. Each chip is a toggle (aria-pressed): pressed
  // means the voices are shown. The group chips double as the legend (marker shape, colour and name).
  import { markerPath } from '../lib/mapgeom';
  import type { Counts, Filters } from '../lib/mapfilter';
  import Check from '@lucide/svelte/icons/check';

  let { filters = $bindable(), counts }: { filters: Filters; counts: Counts } =
    $props();
  const CHIPS = [
    {
      key: 'female',
      name: 'Female',
      n: 'female',
      shape: 'circle',
      color: 'var(--female)',
    },
    {
      key: 'male',
      name: 'Male',
      n: 'male',
      shape: 'triangle',
      color: 'var(--male)',
    },
    { key: 'librispeech', name: 'LibriSpeech', n: 'librispeech' },
    { key: 'vctk', name: 'VCTK', n: 'vctk' },
    { key: 'clipOnly', name: 'Has clip', n: 'clip' },
  ] as const;
</script>

<div class="chips" role="group" aria-label="Filter voices">
  {#each CHIPS as c (c.key)}
    <button
      type="button"
      class="chip"
      aria-pressed={filters[c.key]}
      data-chip={c.key}
      onclick={() => (filters[c.key] = !filters[c.key])}
    >
      {#if 'shape' in c}
        <svg width="14" height="14" viewBox="-8 -8 16 16" aria-hidden="true">
          <path
            d={markerPath([[0, 0]], c.shape, 5)}
            fill={c.color}
            fill-opacity="0.8"
            stroke={c.color}
          />
        </svg>
      {:else}
        <Check size={14} aria-hidden="true" class="tick" />
      {/if}
      {c.name} ({counts[c.n]})
    </button>
  {/each}
</div>

<style>
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--touch);
    padding: 0 var(--space-3);
    font: inherit;
    font-size: var(--text-sm);
    font-weight: 600;
    color: var(--text-muted);
    background: transparent;
    border: 1.5px solid var(--border-strong);
    border-radius: 999px;
    cursor: pointer;
    transition:
      background-color var(--dur-1) var(--ease),
      border-color var(--dur-1) var(--ease),
      color var(--dur-1) var(--ease);
  }
  .chip:hover {
    border-color: var(--accent);
    color: var(--text);
  }
  .chip[aria-pressed="true"] {
    background: var(--accent-soft);
    border-color: var(--accent);
    color: var(--text);
  }
  .chip :global(.tick) {
    visibility: hidden;
  }
  .chip[aria-pressed="true"] :global(.tick) {
    visibility: visible;
  }
  .chip[aria-pressed="false"] svg {
    opacity: 0.45;
  }
</style>
