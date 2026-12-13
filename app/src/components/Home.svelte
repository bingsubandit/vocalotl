<script lang="ts">
  import { onMount } from 'svelte';
  import type { Reference } from '../lib/reference';
  import { listSessions, type Session } from '../lib/storage';
  import { sessionsRev } from '../lib/sessionsStore.svelte';
  import { groupBands } from '../lib/bands';
  import { direction } from '../lib/change';
  import { describePitch, describeScale } from '../lib/describe';
  import { summarize } from '../lib/summary';
  import IconBadge from '../design/IconBadge.svelte';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Button from '../design/Button.svelte';
  import MetricCard from './MetricCard.svelte';
  import Sparkline from './Sparkline.svelte';
  import MicIcon from '@lucide/svelte/icons/mic';
  import Upload from '@lucide/svelte/icons/upload';
  import AudioWaveform from '@lucide/svelte/icons/audio-waveform';
  import Gauge from '@lucide/svelte/icons/gauge';
  import FolderOpen from '@lucide/svelte/icons/folder-open';
  import TrendingUp from '@lucide/svelte/icons/trending-up';
  import TrendingDown from '@lucide/svelte/icons/trending-down';
  import Minus from '@lucide/svelte/icons/minus';
  import Info from '@lucide/svelte/icons/info';
  import X from '@lucide/svelte/icons/x';

  let {
    reference,
    onrecord,
    onfile,
    onopen,
  }: {
    reference: Reference | null;
    onrecord: () => void;
    onfile: (e: Event) => void;
    onopen: (s: Session) => void;
  } = $props();

  let sessions = $state<Session[] | null>(null);
  $effect(() => {
    void sessionsRev.n;
    void listSessions().then(
      (l) => (sessions = l),
      () => (sessions = []),
    );
  });
  const sum = $derived(sessions ? summarize(sessions) : null);

  // The early-version banner: a small chip, shown here only, dismissed for good.
  const KEY = 'vocalotl-banner-dismissed';
  let banner = $state(false);
  onMount(() => {
    try {
      banner = localStorage.getItem(KEY) !== '1';
    } catch {
      banner = true;
    }
  });
  function dismiss() {
    banner = false;
    try {
      localStorage.setItem(KEY, '1');
    } catch {
      /* private mode: the chip comes back next visit */
    }
  }

  const date = (s: Session) =>
    new Date(s.createdAt).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  const f = (s: Session) => s.result.cues;
  const dir = $derived(sum?.change ? direction(sum.change) : 'none');
  const pct = $derived(
    sum?.change ? Math.abs(sum.change.rel * 100).toFixed(0) : '',
  );
</script>

{#snippet bannerChip()}
  {#if banner}
    <p class="banner small" role="note" data-testid="banner">
      <Info size={16} aria-hidden="true" />
      <span
        >Early version: no prediction yet. Recordings stay in your
        browser.</span
      >
      <button
        type="button"
        class="x"
        aria-label="Dismiss this note"
        onclick={dismiss}
      >
        <X size={16} aria-hidden="true" />
      </button>
    </p>
  {/if}
{/snippet}

{#snippet fileLink()}
  <label class="filelink">
    <Upload size={16} aria-hidden="true" />
    Use a file
    <input
      type="file"
      accept="audio/*"
      class="sr-only"
      onchange={onfile}
      data-testid="file-input"
    />
  </label>
{/snippet}

{#if sessions === null}
  <div class="loading"><IconBadge icon={AudioLines} name="audio-lines" pulse size={96} /></div>
{:else if !sum}
  <section class="hero" aria-labelledby="home-h">
    {@render bannerChip()}
    <IconBadge icon={MicIcon} name="mic" size={120} />
    <h1 id="home-h">Measure your voice</h1>
    <p class="lead">
      Read a short passage aloud, about a minute, to see your pitch and
      resonance.
    </p>
    <Button
      variant="primary"
      icon={MicIcon}
      onclick={onrecord}
      data-testid="start-mic"
      >Record</Button
    >
    {@render fileLink()}
  </section>
{:else}
  <section class="dash" aria-labelledby="home-dash-h">
    <div class="head">
      <h1 id="home-dash-h">Your voice</h1>
      {@render bannerChip()}
    </div>
    <div class="cols">
      <div class="stack latest">
        <p class="small muted when">Latest, {date(sum.latest)}</p>
        <MetricCard
          testid="home-pitch"
          level={2}
          title="Pitch"
          icon={AudioWaveform}
          value={f(sum.latest).f0MedianHz}
          ci={f(sum.latest).f0MedianCi ?? null}
          unit="Hz"
          log
          line={describePitch(f(sum.latest)).line}
          missing={
            Number.isFinite(f(sum.latest).f0MedianHz)
              ? undefined
              : describePitch(f(sum.latest)).headline
          }
          female={groupBands(reference, 'F', 'f0')}
          male={groupBands(reference, 'M', 'f0')}
        />
        <MetricCard
          testid="home-resonance"
          level={2}
          title="Resonance"
          icon={Gauge}
          value={f(sum.latest).scale}
          ci={f(sum.latest).scaleCi}
          digits={2}
          line={describeScale(f(sum.latest), reference).line}
          female={groupBands(reference, 'F', 'scale')}
          male={groupBands(reference, 'M', 'scale')}
        />
        <div class="row">
          <Button
            icon={FolderOpen}
            onclick={() => onopen(sum.latest)}
            data-testid="open-latest"
            >Open the full result</Button
          >
        </div>
      </div>
      <div class="stack side">
        <div class="card" data-testid="change">
          <h2>Since your first session</h2>
          {#if !sum.change}
            <p class="muted">
              Record again on another day to see how your resonance changes.
            </p>
          {:else if dir === 'none'}
            <p class="changeline">
              <Minus size={20} aria-hidden="true" /> No reliable change yet
            </p>
            <p class="small muted">
              Differences this small are within normal day-to-day variation.
            </p>
          {:else}
            <p class="changeline">
              {#if dir === 'up'}
                <TrendingUp size={20} aria-hidden="true" />
              {:else}
                <TrendingDown size={20} aria-hidden="true" />
              {/if}
              Resonance {pct}% {dir === 'up' ? 'higher' : 'lower'}
            </p>
            <p class="small muted">
              Bigger than normal variation between recordings, measured
              {date(sum.first)} to {date(sum.latest)}.
            </p>
          {/if}
          <Sparkline
            points={sum.points}
            label="Resonance over {sum.points.length} {sum.points.length === 1 ? 'session' : 'sessions'}, latest {sum.latest.result.cues.scale.toFixed(2)}"
          />
        </div>
        <div class="row">
          <Button
            variant="primary"
            icon={MicIcon}
            onclick={onrecord}
            data-testid="start-mic"
            >Record again</Button
          >
          {@render fileLink()}
        </div>
      </div>
    </div>
  </section>
{/if}

<style>
  .hero {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--space-3);
    padding: var(--space-5) 0 var(--space-6);
  }
  .hero h1 {
    margin: var(--space-3) 0 0;
    font-size: var(--text-3xl);
  }
  .lead {
    font-size: var(--text-lg);
    color: var(--text-muted);
    margin: 0 0 var(--space-3);
  }
  .loading {
    display: grid;
    place-items: center;
    padding: var(--space-7) 0;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
  }
  .head h1 {
    margin: var(--space-3) 0;
  }
  .cols {
    display: grid;
    gap: var(--space-5);
    align-items: start;
  }
  @media (min-width: 900px) {
    .cols {
      grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
    }
    .side {
      position: sticky;
      top: calc(var(--touch) + var(--space-5));
    }
  }
  .when {
    margin: 0;
  }
  .side h2 {
    margin: 0 0 var(--space-2);
    font-size: var(--text-md);
    color: var(--text-muted);
  }
  .changeline {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin: 0 0 var(--space-1);
    font-family: var(--font-display);
    font-size: var(--text-xl);
    font-weight: 650;
  }
  .banner {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    margin: 0;
    padding: var(--space-1) var(--space-1) var(--space-1) var(--space-3);
    border-radius: 999px;
    background: var(--accent-soft);
    color: var(--text);
    max-width: 100%;
    margin-bottom: var(--space-3);
  }
  .x {
    display: inline-grid;
    place-items: center;
    width: var(--touch);
    height: var(--touch);
    margin: -8px 0;
    border: 0;
    border-radius: 50%;
    background: none;
    color: inherit;
    cursor: pointer;
  }
  .x:hover {
    background: color-mix(in srgb, var(--accent) 20%, transparent);
  }
  .filelink {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--touch);
    padding: 0 var(--space-3);
    border-radius: var(--radius-md);
    color: var(--accent);
    font-weight: 600;
    cursor: pointer;
    transition: background-color var(--dur-1) var(--ease);
  }
  .filelink:hover {
    background: var(--accent-soft);
  }
  .filelink:focus-within {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
</style>
