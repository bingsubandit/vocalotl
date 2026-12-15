<script lang="ts">
  // The quiet status line on the result (design: docs/design/mockups/result-status.html): what was stored of this
  // session and where, with a red Delete while something is stored. Nothing stored: no button.
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import EyeOff from '@lucide/svelte/icons/eye-off';
  import Button from '../design/Button.svelte';
  import type { TakeStatus } from '../lib/sessionsStore.svelte';

  let {
    status,
    place,
    ondelete,
  }: {
    status: TakeStatus;
    /** The destination as written in a sentence ("this browser"). */
    place: string;
    ondelete: () => void;
  } = $props();

  const text = $derived(
    status === 'results'
      ? `Results saved to ${place}.`
      : status === 'both'
        ? `Recording and results saved to ${place}.`
        : status === 'recording'
          ? `Recording saved to ${place}.`
          : 'Nothing from this session is saved.',
  );
</script>

<section
  class="card statusline"
  aria-label="Storage status"
  data-testid="storage-status"
  data-status={status}
>
  <span class="t" role="status">
    {#if status === 'none'}
      <EyeOff size={20} aria-hidden="true" />
    {:else}
      <HardDrive size={20} aria-hidden="true" />
    {/if}
    <span>{text}</span>
  </span>
  {#if status !== 'none'}
    <Button
      variant="danger-outline"
      aria-label="Delete this session"
      onclick={ondelete}
      data-testid="status-delete"
      >Delete</Button
    >
  {/if}
</section>

<style>
  .statusline {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
    padding: var(--sp-3) var(--sp-5);
  }
  .statusline:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .t {
    flex: 1;
    min-width: 200px;
    font-weight: var(--fw-medium);
    display: flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .t :global(svg) {
    color: var(--text-muted);
    flex: none;
  }
</style>
