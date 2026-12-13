<script lang="ts">
  // Filter chip (design system): `aria-pressed`; neutral chips show a check when on; `group` chips are tinted with the
  // group colour and carry its glyph (circle = female, triangle = male). `count` is part of the accessible name.
  import Check from '@lucide/svelte/icons/check';
  import type { Component, Snippet } from 'svelte';
  let {
    pressed = $bindable(false),
    group,
    count,
    icon: Icon,
    children,
    ...rest
  }: {
    pressed?: boolean;
    group?: 'female' | 'male';
    count?: number | string;
    /** Shown while the chip is off (a check takes its place when it is on). */
    icon?: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    children: Snippet;
    [k: string]: unknown;
  } = $props();
</script>

<button
  type="button"
  class="chip {group ?? ''}"
  aria-pressed={pressed}
  onclick={() => (pressed = !pressed)}
  {...rest}
>
  {#if group}
    <span class="mk {group}" aria-hidden="true"></span>
  {:else if pressed}
    <Check size={14} aria-hidden="true" />
  {:else if Icon}
    <Icon size={14} aria-hidden="true" />
  {/if}
  {@render children()}
  {#if count !== undefined}
    <span class="count">{count}</span>
  {/if}
</button>

<style>
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 36px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
    cursor: pointer;
    white-space: nowrap;
    transition:
      background-color var(--dur-fast) var(--ease-standard),
      border-color var(--dur-fast) var(--ease-standard);
  }
  .chip:hover {
    background: var(--surface-2);
  }
  .chip[aria-pressed="true"] {
    background: var(--accent-soft);
    border-color: var(--accent);
  }
  .chip[aria-pressed="false"] {
    color: var(--text-muted);
  }
  .chip.female[aria-pressed="true"] {
    background: var(--female-band);
    border-color: var(--female);
  }
  .chip.male[aria-pressed="true"] {
    background: var(--male-band);
    border-color: var(--male);
  }
  .count {
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }
  .mk {
    display: inline-block;
    flex: none;
  }
  .mk.female {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--female);
  }
  .mk.male {
    width: 0;
    height: 0;
    border-left: 6px solid transparent;
    border-right: 6px solid transparent;
    border-bottom: 10px solid var(--male);
  }
  @media (pointer: coarse) {
    .chip {
      min-height: var(--touch);
    }
  }
</style>
