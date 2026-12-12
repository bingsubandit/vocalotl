<script lang="ts">
  // The selection panel: a side panel on desktop, an in-page card on a phone and a bottom sheet in full-screen Explore.
  import {
    compareRatio,
    markerPath,
    type Hit,
    type MapUser,
  } from '../lib/mapgeom';
  import type { Reference } from '../lib/reference';
  import ClipButton from './ClipButton.svelte';
  import Button from '../design/Button.svelte';
  import X from '@lucide/svelte/icons/x';
  import Scale from '@lucide/svelte/icons/arrow-left-right';

  let {
    reference,
    user,
    selected,
    mode,
    onclose,
    describe,
    height = $bindable(0),
  }: {
    reference: Reference;
    user?: MapUser;
    selected: Hit | null;
    mode: 'side' | 'inline' | 'sheet';
    onclose: () => void;
    describe: (i: number) => string;
    height?: number;
  } = $props();

  let compare = $state(false);
  const i = $derived(selected?.kind === 'ref' ? selected.index : -1);
  const female = $derived(i >= 0 && reference.label[i] === 'F');
  const sentence = (what: string, r: number) => {
    const c = compareRatio(r);
    const st = Math.abs(c.semitones);
    const dir =
      Math.abs(c.percent) < 0.5
        ? 'the same as yours'
        : c.semitones > 0
          ? 'higher than yours'
          : 'lower than yours';
    return `${what}: ${st.toFixed(1)} semitones (${c.percent > 0 ? '+' : c.percent < 0 ? '-' : ''}${Math.abs(c.percent).toFixed(0)}%) ${dir}`;
  };
</script>

<aside
  class="panel {mode}"
  aria-label="Selected voice"
  bind:clientHeight={height}
  hidden={!selected && mode !== 'side'}
>
  {#if selected?.kind === 'you' && user}
    <header>
      <h3>You</h3>
      <Button variant="ghost" aria-label="Clear selection" onclick={onclose}>
        <X size={18} aria-hidden="true" />
      </Button>
    </header>
    <dl>
      <div>
        <dt>Pitch</dt>
        <dd class="num">
          {user.f0.toFixed(0)} Hz
          {#if user.f0Ci}
            <span class="muted small"
              >(95% range {user.f0Ci[0].toFixed(0)} to
              {user.f0Ci[1].toFixed(0)})</span
            >
          {/if}
        </dd>
      </div>
      <div>
        <dt>Scale</dt>
        <dd class="num">
          {user.scale.toFixed(2)}
          <span class="muted small"
            >(95% range {user.ci[0].toFixed(2)} to
            {user.ci[1].toFixed(2)})</span
          >
        </dd>
      </div>
    </dl>
  {:else if i >= 0}
    <header>
      <h3>Voice</h3>
      <Button variant="ghost" aria-label="Clear selection" onclick={onclose}>
        <X size={18} aria-hidden="true" />
      </Button>
    </header>
    <dl>
      <div>
        <dt>Pitch</dt>
        <dd class="num">{reference.f0[i].toFixed(0)} Hz</dd>
      </div>
      <div>
        <dt>Scale</dt>
        <dd class="num">{reference.scale[i].toFixed(2)}</dd>
      </div>
      <div>
        <dt>Group</dt>
        <dd>
          <svg width="14" height="14" viewBox="-8 -8 16 16" aria-hidden="true">
            <path
              d={markerPath([[0, 0]], female ? 'circle' : 'triangle', 5)}
              fill={female ? 'var(--female)' : 'var(--male)'}
            />
          </svg>
          {female ? 'Female' : 'Male'}
        </dd>
      </div>
      <div>
        <dt>Dataset</dt>
        <dd>{reference.corpus?.[i] || 'Unknown'}</dd>
      </div>
    </dl>
    <div class="actions">
      {#if reference.clip?.[i]}
        <ClipButton
          clip={reference.clip[i]}
          what="{reference.f0[i].toFixed(0)} Hz, scale {reference.scale[i].toFixed(2)}"
        />
      {:else}
        <p class="muted small">No clip for this voice.</p>
      {/if}
      {#if user}
        <Button
          variant="tonal"
          icon={Scale}
          aria-pressed={compare}
          onclick={() => (compare = !compare)}
        >
          Compare with me
        </Button>
      {/if}
    </div>
    {#if user && compare}
      <ul class="cmp" aria-label="Compared with you">
        <li>{sentence('Pitch', reference.f0[i] / user.f0)}</li>
        <li>{sentence('Resonance', reference.scale[i] / user.scale)}</li>
      </ul>
    {:else if !user}
      <p class="muted small">
        Record a session to compare this voice with yours.
      </p>
    {/if}
  {:else}
    <p class="muted">
      Select a voice to see its pitch and scale, play it and compare it with
      you.
    </p>
  {/if}
</aside>

<style>
  .panel {
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-md);
    padding: var(--space-3) var(--space-4);
    display: grid;
    gap: var(--space-2);
    align-content: start;
    font-size: var(--text-sm);
  }
  .panel[hidden] {
    display: none;
  }
  .sheet {
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
    border-width: 1px 0 0;
    box-shadow: var(--elev-2);
    padding-bottom: calc(var(--space-3) + env(safe-area-inset-bottom));
    animation: up var(--dur-3) var(--ease);
  }
  @keyframes up {
    from {
      transform: translateY(24px);
      opacity: 0;
    }
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  h3 {
    margin: 0;
    font-size: var(--text-lg);
  }
  dl {
    margin: 0;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--space-2) var(--space-4);
  }
  .side dl {
    grid-template-columns: 1fr;
  }
  dt {
    color: var(--text-muted);
    font-size: var(--text-sm);
  }
  dd {
    margin: 0;
    font-weight: 600;
    font-size: var(--text-md);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
  }
  .cmp {
    margin: 0;
    padding-left: var(--space-4);
  }
  p {
    margin: 0;
  }
  .muted {
    color: var(--text-muted);
  }
</style>
