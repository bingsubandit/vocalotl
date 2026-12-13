<script lang="ts">
  // Bottom sheet below 640 px, side panel (360 px, from the right) above. A labelled dialog landmark; Escape closes.
  import { Dialog } from 'bits-ui';
  import X from '@lucide/svelte/icons/x';
  import type { Snippet } from 'svelte';
  import IconButton from './IconButton.svelte';
  let {
    open = $bindable(false),
    title,
    children,
  }: { open?: boolean; title: string; children: Snippet } = $props();
</script>

<Dialog.Root bind:open>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="sheet-panel">
      <span class="sheet-grab" aria-hidden="true"></span>
      <div class="head">
        <Dialog.Title class="dialog-title">{title}</Dialog.Title>
        <Dialog.Close>
          {#snippet child({ props })}
            <IconButton {...props} icon={X} label="Close" />
          {/snippet}
        </Dialog.Close>
      </div>
      {@render children()}
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--sp-3);
  }
</style>
