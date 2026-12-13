<script lang="ts">
  // Collapsible section: native details/summary, chevron turns 180 degrees, height eases (220 ms in, 180 ms out).
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import type { Component, Snippet } from 'svelte';
  let {
    title,
    icon: Icon,
    open = $bindable(false),
    children,
  }: {
    title: string;
    icon?: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    open?: boolean;
    children: Snippet;
  } = $props();
</script>

<details class="disc" bind:open>
  <summary>
    {#if Icon}
      <span class="lead"><Icon size={20} aria-hidden="true" /></span>
    {/if}
    {title}
    <span class="chev"><ChevronDown size={20} aria-hidden="true" /></span>
  </summary>
  <div class="body">{@render children()}</div>
</details>

<style>
  .disc {
    border: 1px solid var(--border);
    border-radius: var(--r-lg);
    background: var(--surface);
  }
  summary {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    min-height: 52px;
    padding: 0 var(--sp-4);
    border-radius: var(--r-lg);
    cursor: pointer;
    font-weight: var(--fw-semibold);
    list-style: none;
  }
  summary::-webkit-details-marker {
    display: none;
  }
  summary:hover {
    background: var(--surface-2);
  }
  .lead {
    display: inline-flex;
    color: var(--text-muted);
  }
  .chev {
    display: inline-flex;
    margin-left: auto;
    color: var(--text-muted);
    transition: transform var(--dur-base) var(--ease-standard);
  }
  .disc[open] .chev {
    transform: rotate(180deg);
  }
  .body {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
    padding: 0 var(--sp-4) var(--sp-4);
  }
</style>
