<script lang="ts">
  // Segmented control, 2 to 3 options: role=group with aria-pressed buttons; the selected one is a raised surface.
  import type { Component } from 'svelte';
  let {
    options,
    value = $bindable(),
    label,
  }: {
    options: {
      id: string;
      label: string;
      icon?: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    }[];
    value: string;
    label: string;
  } = $props();
</script>

<div class="seg" role="group" aria-label={label}>
  {#each options as o (o.id)}
    <button
      type="button"
      aria-pressed={value === o.id}
      onclick={() => (value = o.id)}
    >
      {#if o.icon}
        <o.icon size={16} aria-hidden="true" />
      {/if}
      {o.label}
    </button>
  {/each}
</div>

<style>
  .seg {
    display: inline-flex;
    gap: 2px;
    padding: 3px;
    border-radius: var(--r-full);
    background: var(--surface-2);
  }
  button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 34px;
    padding: 0 var(--sp-3);
    border: 0;
    border-radius: var(--r-full);
    background: transparent;
    color: var(--text-muted);
    font: inherit;
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
    cursor: pointer;
    transition:
      background-color var(--dur-base) var(--ease-standard),
      color var(--dur-fast) var(--ease-standard);
  }
  button:hover {
    color: var(--text);
  }
  button[aria-pressed="true"] {
    background: var(--surface);
    color: var(--text);
    box-shadow: var(--elev-1);
  }
  @media (pointer: coarse) {
    .seg {
      padding: 0;
    }
    button {
      min-height: var(--touch);
    }
  }
</style>
