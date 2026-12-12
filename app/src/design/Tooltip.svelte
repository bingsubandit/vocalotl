<script lang="ts">
  import { Tooltip } from 'bits-ui';
  import type { Snippet } from 'svelte';
  // Hover/focus help for sighted pointer users only; anything essential is also in the page text.
  let { text, children }: { text: string; children: Snippet } = $props();
</script>

<Tooltip.Provider>
  <Tooltip.Root>
    <Tooltip.Trigger class="tip-trigger">{@render children()}</Tooltip.Trigger>
    <Tooltip.Portal>
      <Tooltip.Content class="tip" sideOffset={6}>{text}</Tooltip.Content>
    </Tooltip.Portal>
  </Tooltip.Root>
</Tooltip.Provider>

<style>
  :global(.tip-trigger) {
    background: none;
    border: 0;
    padding: 0;
    font: inherit;
    color: inherit;
    text-decoration: underline dotted;
    cursor: help;
  }
  :global(.tip) {
    max-width: 18rem;
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius-md);
    background: var(--text);
    color: var(--bg);
    font-size: var(--text-sm);
  }
</style>
