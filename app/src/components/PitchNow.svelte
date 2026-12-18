<script lang="ts">
  // "Pitch now": the smoothed counted pitch, the nearest note, whether a voice is heard and where the pitch is against the
  // range. An unsure newest reading shows a dash and a plain explanation; silence shows its note after 3 seconds.
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import Info from '@lucide/svelte/icons/info';
  import ArrowUp from '@lucide/svelte/icons/arrow-up';
  import ArrowDown from '@lucide/svelte/icons/arrow-down';
  import { noteOf, where, type Range } from '../lib/practice';
  import type { Reading } from '../lib/livepitch';
  let {
    r,
    range,
    listening,
    silentAfterS = 3,
    heardS = 0,
    notes = true,
  }: {
    r: Reading;
    range: Range;
    listening: boolean;
    silentAfterS?: number;
    /** Seconds listened so far (for "no voice yet"). */
    heardS?: number;
    notes?: boolean;
  } = $props();
  const w = $derived(where(range, r.hz));
  const silent = $derived(listening && !r.voiced && (r.quietS >= silentAfterS || (r.quietS === Infinity && heardS >= silentAfterS)));
  // The words a screen reader gets, only when they change.
  const say = $derived(
    !listening ? '' : r.unsure ? 'Unsure reading, not counted' : silent ? 'No voice heard' : r.voiced ? (w === 'in' ? 'Voice heard, in your range' : w === 'above' ? 'Voice heard, above your range' : w === 'below' ? 'Voice heard, below your range' : 'Voice heard') : '',
  );
</script>

<section class="card" aria-label="Current reading" data-testid="pitch-now">
  <div class="reading">
    <div>
      <div class="xs cap">Pitch now</div>
      <div class="big" class:dim={r.hz === null} data-testid="pitch-hz">{r.hz === null ? '—' : Math.round(r.hz)}<small>Hz</small></div>
    </div>
    {#if r.hz !== null}<span class="pillval" title="Nearest note">{noteOf(r.hz)}</span>{/if}
    <div class="pills">
      {#if listening}
        {#if r.voiced}
          <span class="voiced" data-testid="voiced-on"><span class="dotm"></span>Voice heard</span>
        {:else}
          <span class="voiced off" data-testid="voiced-off"><span class="dotm"></span>No voice heard</span>
        {/if}
      {/if}
      {#if r.unsure}
        <span class="pos unsure" data-testid="unsure-pill"><CircleHelp size={16} aria-hidden="true" />Unsure reading, not counted</span>
      {:else if w === 'in'}
        <span class="pos ok" data-testid="in-range"><CircleCheck size={16} aria-hidden="true" />In your range</span>
      {:else if w === 'above'}
        <span class="pos" data-testid="above-range"><ArrowDown size={16} aria-hidden="true" />Above your range</span>
      {:else if w === 'below'}
        <span class="pos" data-testid="below-range"><ArrowUp size={16} aria-hidden="true" />Below your range</span>
      {/if}
    </div>
  </div>
  <p class="sr-only" role="status">{say}</p>
  {#if notes && silent}
    <div class="note" role="note" data-testid="silent-note">
      <Info size={18} aria-hidden="true" />
      <div><b>No voice for {silentAfterS} s.</b> <span class="muted">Say “aaah”.</span></div>
    </div>
  {:else if notes && r.unsure}
    <div class="note" role="note" data-testid="unsure-note">
      <CircleHelp size={18} aria-hidden="true" />
      <details>
        <summary>Why unsure?</summary>
        <p class="muted">Open dot, not counted: creaky voice, a sudden jump or noise.</p>
      </details>
    </div>
  {/if}
</section>

<style>
  .reading {
    display: flex;
    align-items: center;
    gap: var(--sp-5);
    flex-wrap: wrap;
  }
  .cap {
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: var(--sp-2);
    color: var(--text-muted);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .big {
    font-family: var(--font-display);
    font-size: var(--fs-4xl);
    font-weight: var(--fw-semibold);
    line-height: 1;
    letter-spacing: -0.03em;
    font-variant-numeric: tabular-nums;
    min-width: 2.4ch;
  }
  .big small {
    font-size: var(--fs-lg);
    font-weight: var(--fw-medium);
    color: var(--text-muted);
    margin-left: var(--sp-2);
    letter-spacing: 0;
  }
  .big.dim {
    color: var(--text-muted);
  }
  .pillval {
    padding: 2px var(--sp-3);
    border-radius: var(--r-sm);
    background: var(--surface-2);
    font-weight: var(--fw-semibold);
  }
  .pills {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
    align-items: center;
    margin-left: auto;
  }
  .voiced,
  .pos {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    height: 32px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .voiced {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .dotm {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--ok);
  }
  .voiced.off {
    background: var(--surface-2);
    color: var(--text-muted);
  }
  .voiced.off .dotm {
    background: transparent;
    border: 2px solid var(--text-muted);
  }
  .pos {
    background: var(--surface-2);
    color: var(--text);
  }
  .pos.ok {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .pos.unsure {
    border: 1px dashed var(--border-strong);
  }
  .note {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
    margin-top: var(--sp-4);
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-md);
    background: var(--surface-2);
    font-size: var(--fs-sm);
  }
  .note :global(svg) {
    flex: none;
    margin-top: 2px;
  }
  @media (max-width: 639px) {
    .pills {
      margin-left: 0;
    }
    .big {
      font-size: var(--fs-3xl);
    }
  }
</style>
