<script lang="ts">
  import { Tween } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';
  import type { Component } from 'svelte';
  import type { Bands } from '../lib/bands';
  import { tweenMs } from '../lib/motion';
  import RangeStrip from './RangeStrip.svelte';

  // A measure with its value (the number counts up into place), its 95% range, one line of meaning and the range
  // strip. `missing` replaces the number with a plain sentence (pitch with too little steady voice).
  let {
    testid,
    title,
    icon: Icon,
    value,
    ci,
    unit = '',
    digits = 0,
    log = false,
    line,
    missing,
    level = 3,
    female,
    male,
  }: {
    testid: string;
    title: string;
    icon: Component<{ size?: number; 'aria-hidden'?: 'true' }>;
    value: number;
    ci: [number, number] | null;
    unit?: string;
    digits?: number;
    log?: boolean;
    line: string;
    missing?: string;
    /** Heading level: 2 under a page title, 3 under a section heading. */
    level?: 2 | 3;
    female: Bands | null;
    male: Bands | null;
  } = $props();
  const show = new Tween(NaN, { easing: cubicOut });
  // Drop in from a little below, once, then follow changes.
  $effect(() => {
    const v = value;
    if (!Number.isFinite(v)) return;
    if (!Number.isFinite(show.current))
      void show
        .set(v * 0.92, { duration: 0 })
        .then(() => show.set(v, { duration: tweenMs(520) }));
    else void show.set(v, { duration: tweenMs(320) });
  });
  const f = (v: number) => v.toFixed(digits);
  const shown = $derived(Number.isFinite(show.current) ? show.current : value);
</script>

<div class="card metric" data-testid={testid}>
  <svelte:element this={`h${level}`}
    ><Icon size={20} aria-hidden="true" />{title}</svelte:element
  >
  {#if missing}
    <p class="miss">{missing}</p>
    <p class="muted">{line}</p>
  {:else}
    <p class="num big" data-value={f(value)}>
      <span aria-hidden="true">{f(shown)}</span
      ><span class="sr-only">{f(value)}</span>
      {#if unit}
        &nbsp;{unit}
      {/if}
    </p>
    {#if ci}
      <p class="range small muted">
        95% range {f(ci[0])} to {f(ci[1])}{unit ? ` ${unit}` : ''}
      </p>
    {/if}
    <p class="muted line">{line}</p>
    <RangeStrip
      name={title}
      unit={unit ? ` ${unit}` : ''}
      {value}
      {ci}
      {female}
      {male}
      {log}
      {digits}
    />
  {/if}
</div>

<style>
  .metric :global(h2),
  .metric :global(h3) {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin: 0 0 var(--space-2);
    color: var(--text-muted);
    font-size: var(--text-md);
    font-weight: 600;
    font-family: var(--font-sans);
  }
  .big {
    font-size: var(--text-3xl);
    font-family: var(--font-display);
    line-height: 1.1;
    margin: 0;
  }
  .miss {
    font-size: var(--text-lg);
    font-weight: 600;
    margin: 0 0 var(--space-2);
  }
  .range {
    margin: var(--space-1) 0 var(--space-2);
  }
  .line {
    margin-bottom: var(--space-3);
  }
</style>
