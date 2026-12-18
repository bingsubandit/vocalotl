<script lang="ts">
  // The goal on Home: one line per part, from your start session to the latest. Mockup: docs/design/mockups/home-goal.html
  // (owner-approved 2026-12-18, fewer words). Verdicts come from `goalRows` (change.ts); Explore shows numbers only.
  import Target from '@lucide/svelte/icons/target';
  import Compass from '@lucide/svelte/icons/compass';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import TrendingUp from '@lucide/svelte/icons/trending-up';
  import Activity from '@lucide/svelte/icons/activity';
  import Waves from '@lucide/svelte/icons/waves';
  import ArrowUp from '@lucide/svelte/icons/arrow-up';
  import ArrowDown from '@lucide/svelte/icons/arrow-down';
  import Equal from '@lucide/svelte/icons/equal';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import EqualNot from '@lucide/svelte/icons/equal-not';
  import MoveUpRight from '@lucide/svelte/icons/move-up-right';
  import Mic from '@lucide/svelte/icons/mic';
  import { goalRows, PARTS, fmtPart, unitOf, type Goal } from '../lib/goal';
  import type { Session } from '../lib/storage';
  import './goals.css';

  let { goal, base, now }: { goal: Goal; base: Session | null; now: Session | null } = $props();
  const rows = $derived(goalRows(goal, base, now));
  const explore = $derived(!goal.obj);
  const ICON = { 'audio-lines': AudioLines, 'trending-up': TrendingUp, activity: Activity, waves: Waves };
  const STATE = { 'circle-check': CircleCheck, 'arrow-up': ArrowUp, 'arrow-down': ArrowDown, equal: Equal, 'move-up-right': MoveUpRight, mic: Mic, 'equal-not': EqualNot };
  const date = $derived(
    base ? new Date(base.createdAt).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' }) : '',
  );
  const first = $derived(!!base && !!now && base.id === now.id);
  const objText = (o: (typeof rows)[number]['obj']) => {
    if (o === 'explore') return '';
    if (o.o === 'target') return '';
    return o.o === 'raise' ? 'Raise' : o.o === 'lower' ? 'Lower' : o.o === 'keep' ? 'Keep' : '';
  };
</script>

<section class="card goalcard" aria-labelledby="gh" data-testid="goal-card">
  <div class="card-head">
    <span class="ico">{#if explore}<Compass size={18} aria-hidden="true" />{:else}<Target size={18} aria-hidden="true" />{/if}</span>
    <h2 id="gh">{explore ? 'Exploring · no target' : `Your goal · ${goal.name}`}</h2>
    <span class="spacer"></span>
    <a href={explore ? '#/goal' : '#/goal/edit'} class="edit sm" data-testid="goal-edit-link">{explore ? 'Set a goal' : 'Edit'}<ChevronRight size={16} aria-hidden="true" /></a>
  </div>
  <div class="xs muted">{first ? 'Your start' : 'Since your start'} · {date}</div>
  <div class="g-sum" role="list">
    {#each rows as r (r.part)}
      {@const m = PARTS[r.part]}
      {@const Ico = ICON[m.icon]}
      {@const u = unitOf(m)}
      <div class="g-row" role="listitem" data-testid="goal-row-{r.part}">
        <span class="ic"><Ico size={20} aria-hidden="true" /></span>
        <div>
          <div class="n">{m.name}</div>
          {#if r.obj !== 'explore'}
            {#if r.obj.o === 'target'}
              <div style="margin-top:4px"><span class="g-tag t"><Target size={12} aria-hidden="true" />{fmtPart(m, r.obj.lo)}–{fmtPart(m, r.obj.hi)}</span></div>
            {:else if objText(r.obj)}
              <div style="margin-top:4px">
                <span class="g-tag">
                  {#if r.obj.o === 'raise'}<ArrowUp size={12} aria-hidden="true" />{:else if r.obj.o === 'lower'}<ArrowDown size={12} aria-hidden="true" />{:else}<Equal size={12} aria-hidden="true" />{/if}{objText(r.obj)}
                </span>
              </div>
            {/if}
          {/if}
        </div>
        <div class="v">
          {#if r.now !== null}
            <b>{#if r.base !== null && !first}{fmtPart(m, r.base)} → {/if}{fmtPart(m, r.now)}{u ? ' ' + u : ''}</b>
            {#if r.ci}<span class="sm muted">95% range {fmtPart(m, r.ci[0])}–{fmtPart(m, r.ci[1])}</span>{/if}
          {:else}
            <span class="sm muted">Not measured</span>
          {/if}
        </div>
        <div class="stc">
          {#if r.label}
            <span class="g-state {r.tone}">
              {#if r.icon !== 'none'}{@const S = STATE[r.icon]}<S size={16} aria-hidden="true" />{/if}{r.label}
            </span>
            {#if r.detail}<div class="xs muted">{r.detail}</div>{/if}
          {/if}
        </div>
      </div>
    {/each}
  </div>
</section>

<style>
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-1);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
  }
  .ico {
    color: var(--text-muted);
    display: grid;
  }
  .edit {
    display: inline-flex;
    align-items: center;
    min-height: 44px;
  }
  .stc {
    text-align: right;
  }
  @media (max-width: 639px) {
    .stc {
      text-align: left;
    }
  }
</style>
