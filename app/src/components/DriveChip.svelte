<script lang="ts">
  // "Tap to sync": shown only when Drive is linked and this page holds no token (after a reload, or when it lapsed). The tap is
  // the click Google's pop-up needs; it signs in and syncs. Nothing opens without it.
  import CloudUpload from '@lucide/svelte/icons/cloud-upload';
  import LoaderCircle from '@lucide/svelte/icons/loader-circle';
  import { driveUi, needsTap } from '../lib/drive/store.svelte';
  import { tapSync } from '../lib/drive/destination';
  let busy = $state(false);
  async function tap() {
    busy = true;
    try {
      await tapSync();
    } finally {
      busy = false;
    }
  }
</script>

{#if needsTap() || busy}
  <div class="row">
    <button
      type="button"
      class="chip"
      onclick={tap}
      disabled={busy || driveUi.busy}
      data-testid="tap-sync"
    >
      {#if busy}
        <LoaderCircle size={16} aria-hidden="true" />Syncing
      {:else}
        <CloudUpload size={16} aria-hidden="true" />Tap to sync
      {/if}
    </button>
  </div>
{/if}

<style>
  .row {
    display: flex;
    justify-content: flex-end;
  }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    min-height: var(--touch);
    padding: 0 var(--sp-4);
    border-radius: var(--r-full);
    border: 1px solid var(--border-strong);
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
    font: inherit;
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    cursor: pointer;
  }
  .chip:disabled {
    opacity: 0.7;
    cursor: default;
  }
</style>
