<script lang="ts">
  // The icon of one claim (docs/design/mockups progress.html?v=): an arrow for a clear change, "=" for no clear change,
  // a dashed microphone for "not compared". The meaning is in the shape, never in the colour alone.
  import MoveUpRight from '@lucide/svelte/icons/move-up-right';
  import MoveDownRight from '@lucide/svelte/icons/move-down-right';
  import Equal from '@lucide/svelte/icons/equal';
  import Mic from '@lucide/svelte/icons/mic';
  import type { Verdict } from '../lib/claims';

  let {
    verdict,
    size = 40,
  }: { verdict: Verdict | 'nocomp'; size?: number } = $props();
</script>

<span
  class="mark"
  class:clear={verdict === 'up' || verdict === 'down'}
  class:nc={verdict === 'nocomp'}
  style:--sz="{size}px"
>
  {#if verdict === 'up'}
    <MoveUpRight size={20} aria-hidden="true" />
  {:else if verdict === 'down'}
    <MoveDownRight size={20} aria-hidden="true" />
  {:else if verdict === 'nocomp'}
    <Mic size={20} aria-hidden="true" />
  {:else}
    <Equal size={20} aria-hidden="true" />
  {/if}
</span>

<style>
  .mark {
    display: grid;
    place-items: center;
    width: var(--sz);
    height: var(--sz);
    border-radius: var(--r-md);
    flex: none;
    background: var(--surface-2);
    color: var(--text-muted);
  }
  .clear {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .nc {
    border: 1.5px dashed var(--border-strong);
  }
</style>
