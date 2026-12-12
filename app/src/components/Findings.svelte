<script lang="ts">
  import type { Flag } from '../lib/quality';
  let { flags }: { flags: Flag[] } = $props();
  const problems = $derived(flags.filter((f) => f.level === 'problem'));
  const notes = $derived(flags.filter((f) => f.level === 'note'));
</script>

{#if problems.length === 0}
  <p class="notice info" role="status">
    No problems found in this recording by the checks that ran.
  </p>
{:else}
  <ul class="flags" data-testid="problems">
    {#each problems as f (f.id)}
      <li class="notice">
        <strong><span aria-hidden="true">⚠ </span>{f.title}</strong>
        <p><b>What to do:</b> {f.fix}</p>
        <p class="small"><b>What it does to the numbers:</b> {f.effect}</p>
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
<p class="small muted">
  The limits behind these checks are provisional (set by hand, not yet derived
  from how much each problem shifts the measurements), so read them as advice,
  not as a verdict.
</p>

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
