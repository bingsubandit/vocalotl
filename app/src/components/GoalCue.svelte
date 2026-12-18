<script lang="ts">
  // One part of the goal in the editor: its name, what to do with it (Ignore, Keep, Raise, Lower, Target) and the part on
  // its own axis. Mockup: docs/design/mockups/goal-edit.html.
  import { tick } from 'svelte';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import TrendingUp from '@lucide/svelte/icons/trending-up';
  import Activity from '@lucide/svelte/icons/activity';
  import Waves from '@lucide/svelte/icons/waves';
  import Star from '@lucide/svelte/icons/star';
  import GoalStrip from './GoalStrip.svelte';
  import { AIMS, PARTS, fmtPart, fromShown, unitOf, type AimId, type Objective, type PartId } from '../lib/goal';
  import './goals.css';

  let {
    part,
    obj,
    base,
    now,
    ci = null,
    baseCi = null,
    hasFavs = false,
    onaim,
    onband,
    onfavs,
  }: {
    part: PartId;
    obj: Objective;
    base: number | null;
    now: number | null;
    ci?: [number, number] | null;
    baseCi?: [number, number] | null;
    /** Favourite voices exist for this part: "Use my favourite voices" is offered. */
    hasFavs?: boolean;
    onaim: (a: AimId) => void;
    onband: (lo: number, hi: number) => void;
    onfavs: () => void;
  } = $props();

  const meta = $derived(PARTS[part]);
  const ICONS = { 'audio-lines': AudioLines, 'trending-up': TrendingUp, activity: Activity, waves: Waves };
  const Icon = $derived(ICONS[meta.icon]);
  const u = $derived(unitOf(meta));
  const f = (v: number) => `${fmtPart(meta, v)}${u ? ' ' + u : ''}`;

  function key(e: KeyboardEvent) {
    const i = AIMS.findIndex((a) => a.id === obj.o);
    const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const host = e.currentTarget as HTMLElement;
    onaim(AIMS[(i + d + AIMS.length) % AIMS.length].id);
    void tick().then(() => host.querySelector<HTMLElement>('[aria-checked="true"]')?.focus());
  }
  // the number boxes: typed text is applied when it is a number inside the order lo < hi
  let loTxt = $state('');
  let hiTxt = $state('');
  $effect(() => {
    if (obj.o === 'target') {
      loTxt = fmtPart(meta, obj.lo);
      hiTxt = fmtPart(meta, obj.hi);
    }
  });
  function commit() {
    if (obj.o !== 'target') return;
    const lo = Number(loTxt.replace(',', '.'));
    const hi = Number(hiTxt.replace(',', '.'));
    if (Number.isFinite(lo) && Number.isFinite(hi) && lo > 0 && hi > lo) onband(fromShown(meta, lo), fromShown(meta, hi));
    else {
      loTxt = fmtPart(meta, obj.lo);
      hiTxt = fmtPart(meta, obj.hi);
    }
  }
</script>

<div class="g-cue" class:off={obj.o === 'ignore'} data-testid="cue-{part}">
  <div class="nm">
    <span class="ic"><Icon size={18} aria-hidden="true" /></span>
    <div><b>{meta.name}</b><span class="xs muted">{meta.help}</span></div>
  </div>
  <div class="ctl">
    <!-- svelte-ignore a11y_interactive_supports_focus -->
    <div class="g-obj" role="radiogroup" aria-label="{meta.name}: what to aim for" onkeydown={key}>
      {#each AIMS as a (a.id)}
        <button
          type="button"
          role="radio"
          aria-checked={a.id === obj.o}
          tabindex={a.id === obj.o ? 0 : -1}
          data-testid="aim-{part}-{a.id}"
          onclick={() => onaim(a.id)}>{a.label}</button
        >
      {/each}
    </div>
    {#if obj.o === 'ignore'}
      <div class="xs muted">Still measured.</div>
    {:else}
      {#if obj.o === 'raise' || obj.o === 'lower' || obj.o === 'keep'}
        {#if base !== null}
          <div class="what sm muted">
            {obj.o === 'keep' ? 'Stay near' : obj.o === 'raise' ? 'Higher than' : 'Lower than'}
            <b class="num">{f(base)}</b>
          </div>
        {/if}
      {/if}
      <GoalStrip
        {part}
        {obj}
        {base}
        {now}
        {ci}
        {baseCi}
        labels={obj.o === 'target'}
        editable={obj.o === 'target'}
        {onband}
      />
      {#if obj.o === 'target'}
        <div class="g-vals">
          <span class="muted">From</span>
          <label class="g-num"
            ><input
              inputmode="decimal"
              aria-label="{meta.name} target, from"
              data-testid="num-{part}-lo"
              bind:value={loTxt}
              onchange={commit}
              onkeydown={(e) => e.key === 'Enter' && commit()}
            />{#if u}<span class="u">{u}</span>{/if}</label
          >
          <span class="muted">to</span>
          <label class="g-num"
            ><input
              inputmode="decimal"
              aria-label="{meta.name} target, to"
              data-testid="num-{part}-hi"
              bind:value={hiTxt}
              onchange={commit}
              onkeydown={(e) => e.key === 'Enter' && commit()}
            />{#if u}<span class="u">{u}</span>{/if}</label
          >
          {#if hasFavs}
            <button type="button" class="btn ghost" style="min-height:36px" onclick={onfavs} data-testid="use-favs-{part}"
              ><Star size={16} aria-hidden="true" />Use my favourite voices</button
            >
          {/if}
        </div>
      {/if}
    {/if}
  </div>
</div>

<style>
  .what b {
    color: var(--text);
  }
</style>
