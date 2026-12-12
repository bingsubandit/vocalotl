<script lang="ts">
  import { Button } from 'bits-ui';
  import type { Component, Snippet } from 'svelte';
  let {
    variant = 'secondary',
    icon: Icon,
    children,
    ...rest
  }: {
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'tonal';
    /** A Lucide icon component, shown before the label. */
    icon?: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    children: Snippet;
    [k: string]: unknown;
  } = $props();
</script>

<Button.Root class="btn {variant}" {...rest}>
  {#if Icon}
    <Icon size={18} aria-hidden="true" />
  {/if}
  {@render children()}
</Button.Root>

<style>
  :global(.btn) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--space-2);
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
    text-decoration: none;
    box-shadow: var(--elev-1);
    transition:
      background-color var(--dur-1) var(--ease),
      border-color var(--dur-1) var(--ease),
      color var(--dur-1) var(--ease),
      box-shadow var(--dur-2) var(--ease),
      transform var(--dur-1) var(--ease);
  }
  :global(.btn:hover:not([disabled])) {
    border-color: var(--accent);
    box-shadow: var(--elev-2);
    transform: translateY(-1px);
  }
  :global(.btn:active:not([disabled])) {
    transform: translateY(1px) scale(0.98);
    box-shadow: none;
  }
  :global(.btn.primary) {
    background: var(--accent);
    color: var(--accent-text);
    border-color: var(--accent);
  }
  :global(.btn.primary:hover:not([disabled])) {
    background: color-mix(in srgb, var(--accent) 85%, var(--text));
    border-color: color-mix(in srgb, var(--accent) 85%, var(--text));
  }
  /* Secondary is tonal (a soft accent fill, no outline, no shadow) so it weighs less than content; ghost is text only. */
  :global(.btn.secondary),
  :global(.btn.tonal),
  :global(.btn.ghost) {
    border-color: transparent;
    box-shadow: none;
    background: var(--accent-soft);
  }
  :global(.btn.ghost) {
    background: transparent;
    color: var(--accent);
  }
  :global(.btn.secondary:hover:not([disabled])),
  :global(.btn.tonal:hover:not([disabled])),
  :global(.btn.ghost:hover:not([disabled])) {
    border-color: transparent;
    box-shadow: none;
    transform: none;
    background: color-mix(in srgb, var(--accent) 20%, var(--surface));
  }
  :global(.btn[aria-pressed="true"]:not(.primary)) {
    box-shadow: inset 0 0 0 2px var(--accent);
  }
  :global(.btn.danger) {
    color: var(--warn);
    border-color: var(--warn);
  }
  :global(.btn.danger:hover:not([disabled])) {
    background: var(--warn-soft);
    border-color: var(--warn);
  }
  :global(.btn[disabled]) {
    opacity: 0.55;
    cursor: not-allowed;
    box-shadow: none;
  }
</style>
