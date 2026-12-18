<script lang="ts">
  // The effect of one cue in one recording: a bar from the centre, to the right toward feminine, to the left toward masculine.
  // Position and length carry the meaning; the words are in the accessible name.
  import { effectWords } from '../lib/perception';
  let { dir, mag }: { dir: -1 | 0 | 1; mag: 0 | 1 | 2 | 3 } = $props();
  const label = $derived(effectWords({ dir, mag }));
</script>

<span class="div" role="img" aria-label={label} title={label}>
  {#if mag === 0}
    <span class="dot"></span>
  {:else}
    <span class="f" class:r={dir > 0} class:l={dir < 0} style="width:{mag * 15}%"></span>
  {/if}
</span>

<style>
  .div {
    position: relative;
    display: block;
    height: 20px;
    min-width: 72px;
  }
  .div::before {
    content: '';
    position: absolute;
    left: 0;
    right: 0;
    top: 9px;
    height: 2px;
    border-radius: 1px;
    background: var(--grid);
  }
  .div::after {
    content: '';
    position: absolute;
    left: 50%;
    top: 1px;
    bottom: 1px;
    width: 2px;
    margin-left: -1px;
    background: var(--text-muted);
  }
  .f {
    position: absolute;
    top: 4px;
    height: 12px;
    background: var(--accent-data);
  }
  .f.r {
    left: 50%;
    border-radius: 0 var(--r-xs) var(--r-xs) 0;
  }
  .f.l {
    right: 50%;
    border-radius: var(--r-xs) 0 0 var(--r-xs);
  }
  .dot {
    position: absolute;
    top: 5px;
    left: 50%;
    width: 10px;
    height: 10px;
    margin-left: -5px;
    border-radius: 50%;
    background: var(--surface);
    border: 2px solid var(--text-muted);
    z-index: 1;
  }
</style>
