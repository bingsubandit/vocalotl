<script lang="ts">
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import type { Flag } from '../lib/quality';
  import Findings from './Findings.svelte';

  // The recording-checks status: one chip (icon and text, never colour alone) that expands to the findings.
  let { flags }: { flags: Flag[] } = $props();
  const problems = $derived(flags.filter((f) => f.level === 'problem').length);
  let open = $state(false);
</script>

<div class="checks">
  <button
    type="button"
    class="chip"
    class:bad={problems > 0}
    aria-expanded={open}
    aria-controls="checks-panel"
    data-testid="checks-chip"
    onclick={() => (open = !open)}
  >
    {#if problems}
      <TriangleAlert size={18} aria-hidden="true" />
      Recording checks: {problems} {problems === 1 ? 'problem' : 'problems'}
    {:else}
      <CircleCheck size={18} aria-hidden="true" />
      Recording checks: all good
    {/if}
    <span class="chev" class:open
      ><ChevronDown size={16} aria-hidden="true"
    /></span>
  </button>
  {#if open}
    <div id="checks-panel" class="panel">
      <Findings {flags} />
    </div>
  {/if}
</div>

<style>
  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--touch);
    padding: 0 var(--space-3);
    border: 0;
    border-radius: 999px;
    background: var(--accent-soft);
    color: var(--text);
    font: inherit;
    font-size: var(--text-sm);
    font-weight: 600;
    cursor: pointer;
    transition: background-color var(--dur-1) var(--ease);
  }
  .chip:hover {
    background: color-mix(in srgb, var(--accent) 22%, var(--surface));
  }
  .chip.bad {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .chev {
    display: inline-flex;
    transition: transform var(--dur-2) var(--ease);
  }
  .chev.open {
    transform: rotate(180deg);
  }
  .panel {
    margin-top: var(--space-3);
  }
</style>
