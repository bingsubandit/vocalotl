<script lang="ts">
  import { Tooltip } from 'bits-ui';
  import type { Snippet } from 'svelte';
  // Hover/focus help for sighted pointer users only; anything essential is also in the page text.
  let { text, children }: { text: string; children: Snippet } = $props();
</script>

<Tooltip.Provider delayDuration={400} skipDelayDuration={100}>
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
  /* Tooltip: inverted surface, radius 4, elevation 2; fades in (150 ms), out (100 ms). */
  :global(.tip) {
    z-index: var(--z-tooltip);
    max-width: 18rem;
    padding: var(--sp-1) var(--sp-2);
    border-radius: var(--r-xs);
    background: var(--text);
    color: var(--surface);
    font-size: var(--fs-xs);
    font-weight: var(--fw-medium);
    box-shadow: var(--elev-2);
    animation: tip-in var(--dur-fast) var(--ease-standard);
  }
  :global(.tip[data-state="closed"]) {
    animation: tip-out var(--dur-instant) var(--ease-exit) forwards;
  }
  @keyframes tip-in {
    from {
      opacity: 0;
    }
  }
  @keyframes tip-out {
    to {
      opacity: 0;
    }
  }
</style>
