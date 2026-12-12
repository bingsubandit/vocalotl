<script lang="ts">
  import { Dialog } from 'bits-ui';
  import type { Snippet } from 'svelte';
  let {
    title,
    trigger,
    children,
  }: { title: string; trigger: string; children: Snippet } = $props();
</script>

<Dialog.Root>
  <Dialog.Trigger class="btn secondary linklike">{trigger}</Dialog.Trigger>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="dialog">
      <Dialog.Title class="dialog-title">{title}</Dialog.Title>
      <div class="stack">{@render children()}</div>
      <Dialog.Close class="btn primary dialog-close">Close</Dialog.Close>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.linklike) {
    min-height: var(--touch);
    padding: 0 var(--space-3);
  }
  :global(.overlay) {
    position: fixed;
    inset: 0;
    background: rgb(0 0 0 / 0.55);
  }
  :global(.dialog) {
    position: fixed;
    z-index: 10;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(92vw, 36rem);
    max-height: 85dvh;
    overflow: auto;
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: var(--space-5);
  }
  :global(.dialog-title) {
    font-size: var(--text-xl);
    font-weight: 700;
    margin-bottom: var(--space-3);
  }
  :global(.dialog-close) {
    margin-top: var(--space-4);
  }
</style>
