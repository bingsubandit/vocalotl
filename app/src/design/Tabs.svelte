<script lang="ts">
  import { Tabs } from 'bits-ui';
  import type { Snippet } from 'svelte';
  let {
    tabs,
    value = $bindable(),
    children,
  }: {
    tabs: { id: string; label: string }[];
    value: string;
    children: Snippet<[string]>;
  } = $props();
</script>

<Tabs.Root bind:value>
  <Tabs.List class="tabs" aria-label="Sections">
    {#each tabs as t (t.id)}
      <Tabs.Trigger value={t.id} class="tab">{t.label}</Tabs.Trigger>
    {/each}
  </Tabs.List>
  {#each tabs as t (t.id)}
    <Tabs.Content value={t.id} class="tab-panel"
      >{@render children(t.id)}</Tabs.Content
    >
  {/each}
</Tabs.Root>

<style>
  :global(.tabs) {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    border-bottom: 2px solid var(--border-soft);
  }
  :global(.tab) {
    min-height: var(--touch);
    padding: 0 var(--space-4);
    background: none;
    color: var(--text);
    border: 0;
    border-bottom: 4px solid transparent;
    font: inherit;
    font-weight: 600;
    cursor: pointer;
    transition:
      color var(--dur-1) var(--ease),
      background-color var(--dur-1) var(--ease),
      border-color var(--dur-2) var(--ease);
  }
  :global(.tab:hover) {
    background: var(--accent-soft);
  }
  :global(.tab:active) {
    background: var(--surface-2);
  }
  :global(.tab[data-state="active"]) {
    border-bottom-color: var(--accent);
    color: var(--accent);
  }
  :global(.tab-panel) {
    padding-top: var(--space-4);
  }
</style>
