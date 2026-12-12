<script lang="ts">
  import { player } from '../lib/player.svelte';

  // `clip` is the clip name from the reference table; `what` names the voice for screen readers.
  let { clip, what }: { clip: string; what: string } = $props();
  const on = $derived(player.active(clip));
  const failed = $derived(player.current === clip && player.state === 'error');
</script>

<button
  type="button"
  class="btn clip"
  aria-pressed={on}
  data-state={player.current === clip ? player.state : 'idle'}
  aria-label="{on ? 'Stop' : 'Play'} voice: {what}"
  onclick={() => player.toggle(clip)}
>
  <span aria-hidden="true">{on ? '■' : '▶'}</span>
  {on ? 'Stop' : 'Play'}
</button>
{#if failed}
  <span class="small warn" role="alert">Clip unavailable.</span>
{/if}

<style>
  .clip {
    min-height: var(--touch);
    padding: 0 var(--space-3);
    font-size: var(--text-sm);
  }
  .warn {
    color: var(--warn);
  }
</style>
