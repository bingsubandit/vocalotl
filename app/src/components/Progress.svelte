<script lang="ts">
  import { listSessions, type Session } from '../lib/storage';
  import { sessionsRev, bumpSessions } from '../lib/sessionsStore.svelte';
  import {
    baselineF0,
    F0_FLAG_ST,
    loadTargets,
    methodBreaks,
    saveTargets,
    series,
    timeDomain,
    trends,
    trendSentence,
    type Targets,
  } from '../lib/progress';
  import IconBadge from '../design/IconBadge.svelte';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
  import Button from '../design/Button.svelte';
  import MicIcon from '@lucide/svelte/icons/mic';
  import TrendingUp from '@lucide/svelte/icons/trending-up';
  import TrendingDown from '@lucide/svelte/icons/trending-down';
  import Info from '@lucide/svelte/icons/info';
  import History from './History.svelte';
  import Sparkline from './Sparkline.svelte';
  import TimeChart from './TimeChart.svelte';
  import CalendarStrip from './CalendarStrip.svelte';
  import TargetEditor from './TargetEditor.svelte';
  import RecomputeNotice from './RecomputeNotice.svelte';

  const NO_POINTS: never[] = [];
  let { onopen }: { onopen: (s: Session) => void } = $props();
  let sessions = $state<Session[] | null>(null);
  // loads on mount and again whenever something changes the store (import, delete, recompute)
  $effect(() => {
    void sessionsRev.n;
    void listSessions().then(
      (l) => (sessions = l),
      () => (sessions = []),
    );
  });
  const refresh = bumpSessions;

  let targets = $state<Targets>(loadTargets());
  function setTargets(t: Targets) {
    targets = t;
    saveTargets(t);
  }
  let selected = $state<string | null>(null);
  let origin = $state<'pitch' | 'scale' | null>(null);

  const oldest = $derived(sessions ? [...sessions].reverse() : []);
  const ready = $derived(oldest.length >= 2);
  const pitch = $derived(series(oldest, 'pitch'));
  const reson = $derived(series(oldest, 'scale'));
  const domain = $derived(
    timeDomain(
      oldest.length ? oldest.map((s) => Date.parse(s.createdAt)) : [0, 1],
    ),
  );
  const baseF0 = $derived(baselineF0(oldest));
  const baseScale = $derived(reson[0]?.v ?? null);
  const breaks = $derived(methodBreaks(reson));
  const trend = $derived(trends(oldest));
  const flagged = $derived(reson.filter((p) => p.flag).length);
  const FLAG_NOTE = `Pitch over ${F0_FLAG_ST} semitones above baseline.`;
</script>

<h1>Progress</h1>
{#if sessions !== null}
  <RecomputeNotice {sessions} ondone={refresh} />
  {#if ready}
    <section class="stack" aria-labelledby="chart-h" data-testid="charts">
      {#if trend.length}
        <ul class="trend" data-testid="trend">
          {#each trend as t (t.kind)}
            <li class="notice info">
              {#if t.dir === 'up'}
                <TrendingUp size={18} aria-hidden="true" />
              {:else}
                <TrendingDown size={18} aria-hidden="true" />
              {/if}
              {trendSentence(t)}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="muted" data-testid="no-trend">
          No clear change yet: so far the differences are within the measurement
          noise.
        </p>
      {/if}
      <div class="card charts">
        <div class="head">
          <h2 id="chart-h">Over time</h2>
          <TargetEditor {targets} onsave={setTargets} />
        </div>
        <TimeChart
          kind="pitch"
          title="Pitch"
          unit="Hz"
          digits={0}
          pts={pitch}
          {domain}
          baseline={baseF0}
          target={targets.pitch}
          {breaks}
          axis={false}
          bind:selected
          bind:origin
        />
        <TimeChart
          kind="scale"
          title="Resonance"
          unit=""
          digits={2}
          pts={reson}
          {domain}
          baseline={baseScale}
          target={targets.scale}
          {breaks}
          axis={true}
          bind:selected
          bind:origin
          flagNote={FLAG_NOTE}
        />
        <p class="small muted legend">
          Dot: one session; bar: its 95% range. Dashed line: your first session.
          Shaded band: your target.
        </p>
        {#if flagged}
          <p class="small flagnote" data-testid="flag-note">
            <Info size={16} aria-hidden="true" />
            Hollow ring: your pitch was more than {F0_FLAG_ST} semitones above
            your baseline in {flagged} {flagged === 1 ? 'session' : 'sessions'},
            which can shift the resonance reading slightly.
          </p>
        {/if}
      </div>
    </section>
  {:else if sessions.length === 1}
    <section class="card empty" data-testid="one-session">
      <IconBadge icon={ChartSpline} name="chart-spline" size={80} />
      <div class="ghostchart" aria-hidden="true">
        <Sparkline points={NO_POINTS} label="" />
      </div>
      <p class="lead">Make a new recording on another day to see a trend</p>
      <p class="muted">
        One session is your baseline; the charts start with the second.
      </p>
      <Button
        variant="primary"
        icon={MicIcon}
        href="#/"
        data-testid="one-record"
        >Record</Button
      >
    </section>
  {/if}
  {#if sessions.length}
    <section class="stack" aria-labelledby="cal-h">
      <h2 id="cal-h">When you recorded</h2>
      <CalendarStrip times={sessions.map((s) => Date.parse(s.createdAt))} />
    </section>
  {/if}
  <History {sessions} {onopen} onchange={refresh} {selected} />
{/if}

<style>
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
  }
  .head h2 {
    margin: 0;
  }
  .charts {
    display: grid;
    gap: var(--space-3);
    padding: var(--space-4);
  }
  .charts p {
    margin: 0;
  }
  .charts:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .trend {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-2);
  }
  .trend li {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .flagnote {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
  }
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--space-2);
    padding: var(--space-5);
  }
  .empty p {
    margin: 0;
  }
  .lead {
    font-family: var(--font-display);
    font-size: var(--text-lg);
    font-weight: 650;
  }
  .ghostchart {
    width: 100%;
    max-width: 18rem;
  }
</style>
