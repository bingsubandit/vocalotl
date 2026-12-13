<script lang="ts">
  import { Dialog } from 'bits-ui';
  import Info from '@lucide/svelte/icons/info';
  import X from '@lucide/svelte/icons/x';
  import type { Snippet } from 'svelte';
  let {
    title,
    trigger,
    children,
  }: { title: string; trigger: string; children: Snippet } = $props();
</script>

<Dialog.Root>
  <Dialog.Trigger class="btn secondary linklike">
    <Info size={18} aria-hidden="true" />
    {trigger}
  </Dialog.Trigger>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="dialog">
      <Dialog.Title class="dialog-title">{title}</Dialog.Title>
      <div class="stack">{@render children()}</div>
      <Dialog.Close class="btn primary dialog-close">
        <X size={18} aria-hidden="true" />
        Close
      </Dialog.Close>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.linklike) {
    min-height: var(--touch);
    padding: 0 var(--sp-3);
  }
</style>
