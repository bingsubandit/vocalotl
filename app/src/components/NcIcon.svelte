<script lang="ts">
  // The icon of "Not compared": a dashed microphone for another microphone or setup, the two marks with ≠ between them for
  // another text (docs/design/mockups/passage-result.html).
  import EqualNot from '@lucide/svelte/icons/equal-not';
  import ClaimMark from './ClaimMark.svelte';
  import PassageMark from './PassageMark.svelte';
  import type { NotComparable } from '../lib/change';
  import type { PassageId } from '../lib/passages';

  let {
    why,
    from,
    to,
    size = 40,
  }: {
    why: NotComparable | null;
    from?: PassageId;
    to?: PassageId;
    size?: number;
  } = $props();
  const mark = $derived(Math.max(20, Math.round(size * 0.56)));
</script>

{#if why === 'text'}
  <span class="nc" data-testid="nc-text">
    <PassageMark id={from} size={mark} />
    <EqualNot size={16} aria-hidden="true" />
    <PassageMark id={to} size={mark} />
  </span>
{:else}
  <ClaimMark verdict="nocomp" {size} />
{/if}

<style>
  .nc {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex: none;
    color: var(--text-muted);
  }
</style>
