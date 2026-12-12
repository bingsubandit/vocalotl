<script lang="ts">
  import { Button } from 'bits-ui';
  import type { Snippet } from 'svelte';
  let {
    variant = 'secondary',
    children,
    ...rest
  }: {
    variant?: 'primary' | 'secondary' | 'danger';
    children: Snippet;
    [k: string]: unknown;
  } = $props();
</script>

<Button.Root class="btn {variant}" {...rest}>{@render children()}</Button.Root>

<style>
  :global(.btn) {
    min-height: var(--touch);
    min-width: var(--touch);
    padding: 0 var(--space-4);
    border-radius: var(--radius-md);
    border: 2px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  :global(.btn.primary) {
    background: var(--accent);
    color: var(--accent-text);
    border-color: var(--accent);
  }
  :global(.btn.danger) {
    color: var(--warn);
    border-color: var(--warn);
  }
  :global(.btn[disabled]) {
    opacity: 0.55;
    cursor: not-allowed;
  }
</style>
