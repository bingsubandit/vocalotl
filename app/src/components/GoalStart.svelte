<script lang="ts">
  // Step 1 of setting a goal: choose a starting point, named by what changes. No gender is asked.
  // Mockup: docs/design/mockups/goal-start.html (owner-approved 2026-12-18, trimmed to the fewer-words rule).
  import { onMount, tick } from 'svelte';
  import Compass from '@lucide/svelte/icons/compass';
  import GoalShell from './GoalShell.svelte';
  import Button from '../design/Button.svelte';
  import { newGoal, startAndLatest, startOf, STARTS, type StartId } from '../lib/goal';
  import { goalDraft, goalState, setGoal } from '../lib/goalStore.svelte';
  import { listSessions, type Session } from '../lib/storage';
  import './goals.css';

  let sel = $state<StartId>(goalState.goal?.start ?? 'mix');
  let sessions = $state<Session[]>([]);
  onMount(() => {
    void listSessions().then(
      (l) => (sessions = l),
      () => {},
    );
  });
  function leave() {
    location.hash = goalState.goal ? '#/goal/edit' : '#/';
  }
  function next() {
    const { base } = startAndLatest(goalState.goal, sessions);
    const g = newGoal(sel, startOf(base));
    if (sel === 'explore') {
      // nothing to set: Explore has no parts
      setGoal({ ...g, favs: goalState.goal?.favs ?? [] });
      location.hash = '#/';
      return;
    }
    goalDraft.goal = { ...g, favs: goalDraft.goal?.favs ?? goalState.goal?.favs ?? [] };
    goalDraft.isNew = true;
    location.hash = '#/goal/edit?new=1';
  }
  function keynav(e: KeyboardEvent) {
    const i = STARTS.findIndex((s) => s.id === sel);
    const d = e.key === 'ArrowDown' || e.key === 'ArrowRight' ? 1 : e.key === 'ArrowUp' || e.key === 'ArrowLeft' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const host = e.currentTarget as HTMLElement;
    sel = STARTS[(i + d + STARTS.length) % STARTS.length].id;
    // focus follows the selection once the DOM has updated
    void tick().then(() => host.querySelector<HTMLElement>('[aria-checked="true"]')?.focus());
  }
</script>

<GoalShell steps={['Starting point', 'Details']} current={0} onclose={leave}>
  {#snippet children()}
    <div class="col">
      <h1 id="gs-h" data-testid="goal-start">What do you want to work on?</h1>
      <p class="muted lead">Goals are about sound, not identity.</p>
    </div>
    <!-- svelte-ignore a11y_interactive_supports_focus -->
    <div class="g-starts" role="radiogroup" aria-labelledby="gs-h" onkeydown={keynav}>
      {#each STARTS as s (s.id)}
        <button
          type="button"
          class="g-start"
          role="radio"
          aria-checked={s.id === sel}
          tabindex={s.id === sel ? 0 : -1}
          data-testid="start-{s.id}"
          onclick={() => (sel = s.id)}
        >
          <span class="gl" aria-hidden="true">
            {#if s.id === 'explore'}
              <Compass size={28} />
            {:else}
              <svg width="48" height="48" viewBox="0 0 48 48">
                <path d="M8 40H42M8 40V6" stroke="currentColor" stroke-opacity=".45" stroke-width="1.5" fill="none" />
                {#if s.id === 'higher'}
                  <path d="M17 31L33 15" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" />
                  <path d="M25 15H33V23" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
                {:else if s.id === 'lower'}
                  <path d="M33 15L17 31" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" />
                  <path d="M17 23V31H25" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
                {:else if s.id === 'mix'}
                  <rect x="19" y="8" width="8" height="30" rx="2" fill="currentColor" fill-opacity=".28" />
                  <rect x="11" y="17" width="30" height="8" rx="2" fill="currentColor" fill-opacity=".28" />
                  <rect x="19" y="17" width="8" height="8" rx="1.5" fill="currentColor" />
                {:else}
                  <rect x="15" y="12" width="20" height="18" rx="3" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 3" />
                {/if}
              </svg>
            {/if}
          </span>
          <span style="flex:1;min-width:0">
            <b>{s.name}</b>
            <span class="d">{s.line}</span>
            {#if s.hint}<span class="hint">{s.hint}</span>{/if}
          </span>
          <span class="rd" aria-hidden="true"></span>
        </button>
      {/each}
    </div>
  {/snippet}
  {#snippet dock()}
    <Button variant="primary" size="lg" onclick={next} data-testid="goal-continue" data-autofocus
      >{sel === 'explore' ? 'Done' : 'Continue'}</Button
    >
  {/snippet}
</GoalShell>
