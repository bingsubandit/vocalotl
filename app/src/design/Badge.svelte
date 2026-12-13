<script lang="ts">
  // Status badge: colour plus icon plus word, never colour alone (design system principle 4).
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import CircleAlert from '@lucide/svelte/icons/circle-alert';
  import type { Component, Snippet } from 'svelte';
  let {
    kind = 'neutral',
    icon,
    children,
  }: {
    kind?: 'ok' | 'warn' | 'danger' | 'accent' | 'neutral';
    /** Overrides the default status icon (ok, warn and danger have one; accent and neutral have none). */
    icon?: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    children: Snippet;
  } = $props();
  const DEFAULT = { ok: CircleCheck, warn: TriangleAlert, danger: CircleAlert };
  const Icon = $derived(
    icon ?? (kind in DEFAULT ? DEFAULT[kind as keyof typeof DEFAULT] : null),
  );
</script>

<span class="badge {kind}">
  {#if Icon}
    <Icon size={12} aria-hidden="true" />
  {/if}
  {@render children()}
</span>

<style>
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 24px;
    padding: 0 var(--sp-2);
    border-radius: var(--r-full);
    background: var(--surface-2);
    color: var(--text-muted);
    font-size: var(--fs-xs);
    font-weight: var(--fw-semibold);
    white-space: nowrap;
  }
  .ok {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .warn {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .danger {
    background: var(--danger-soft);
    color: var(--danger);
  }
  .accent {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
</style>
