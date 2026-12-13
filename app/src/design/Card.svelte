<script lang="ts">
  // Card: surface, radius 16, elevation 1. With `href` the whole card is one link and lifts on hover.
  import type { Snippet } from 'svelte';
  let {
    href,
    children,
    ...rest
  }: { href?: string; children: Snippet; [k: string]: unknown } = $props();
</script>

{#if href}
  <a class="card pressable link" {href} {...rest}>{@render children()}</a>
{:else}
  <div class="card" {...rest}>{@render children()}</div>
{/if}

<style>
  .link {
    display: block;
    color: inherit;
    text-decoration: none;
    font-weight: inherit;
  }
</style>
