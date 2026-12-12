<script lang="ts">
  import type { Flag } from '../lib/quality';
  let { flags }: { flags: Flag[] } = $props();
  const problems = $derived(flags.filter((f) => f.level === 'problem'));
  const notes = $derived(flags.filter((f) => f.level === 'note'));
</script>

{#if problems.length === 0}
  <p class="notice info" role="status">No problems found.</p>
{:else}
  <ul class="flags" data-testid="problems">
    {#each problems as f (f.id)}
      <li class="notice">
        <strong><span aria-hidden="true">⚠ </span>{f.title}</strong>
        <p>{f.fix}</p>
        <details class="small">
          <summary>Effect on the numbers</summary>
          {f.effect}
        </details>
      </li>
    {/each}
  </ul>
{/if}
{#if notes.length}
  <ul class="small muted">
    {#each notes as f (f.id)}
      <li>{f.title}</li>
    {/each}
  </ul>
{/if}
<p class="small muted">Check limits are provisional.</p>

<style>
  .flags {
    list-style: none;
    padding: 0;
    display: grid;
    gap: var(--space-3);
  }
  .flags p {
    margin: var(--space-2) 0 0;
  }
</style>
