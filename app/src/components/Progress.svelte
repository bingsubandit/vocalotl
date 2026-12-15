<script lang="ts">
  import { listSessions, type Session } from '../lib/storage';
  import { sessionsRev, bumpSessions } from '../lib/sessionsStore.svelte';
  import {
    baselineF0,
    F0_FLAG_ST,
    inRange,
    loadTargets,
    methodBreaks,
    saveTargets,
    series,
    summaryCards,
    timeDomain,
    type RangeId,
    type Targets,
  } from '../lib/progress';
  import { groupSpread } from '../lib/bands';
  import type { Reference } from '../lib/reference';
  import { signed } from '../lib/sessionview';
  import IconBadge from '../design/IconBadge.svelte';
  import Segmented from '../design/Segmented.svelte';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
  import Button from '../design/Button.svelte';
  import MicIcon from '@lucide/svelte/icons/mic';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Waves from '@lucide/svelte/icons/waves';
  import Calendar from '@lucide/svelte/icons/calendar';
  import MoveUpRight from '@lucide/svelte/icons/move-up-right';
  import MoveDownRight from '@lucide/svelte/icons/move-down-right';
  import Equal from '@lucide/svelte/icons/equal';
  import History from './History.svelte';
  import Sparkline from './Sparkline.svelte';
  import TimeChart from './TimeChart.svelte';
  import CalendarStrip from './CalendarStrip.svelte';
  import TargetEditor from './TargetEditor.svelte';
  import RecomputeNotice from './RecomputeNotice.svelte';

  const NO_POINTS: never[] = [];
  const RANGES = [
    { id: '1m', label: '1M' },
    { id: '3m', label: '3M' },
    { id: 'all', label: 'All' },
  ];
  let {
    onopen,
    reference = null,
  }: {
    onopen: (s: Session) => void;
    /** The reference voices, for the typical female and male range at the right of each chart. */
    reference?: Reference | null;
  } = $props();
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
  let range = $state<RangeId>('3m');
  let selected = $state<string | null>(null);
  let origin = $state<'pitch' | 'scale' | null>(null);

  const oldest = $derived(sessions ? [...sessions].reverse() : []);
  const ready = $derived(oldest.length >= 2);
  const visible = $derived(new Set(inRange(oldest, range).map((s) => s.id)));
  const pitch = $derived(
    series(oldest, 'pitch').filter((p) => visible.has(p.id)),
  );
  const reson = $derived(
    series(oldest, 'scale').filter((p) => visible.has(p.id)),
  );
  const domain = $derived(
    timeDomain(
      reson.length
        ? reson.map((p) => p.t)
        : [Date.now() - 30 * 864e5, Date.now()],
    ),
  );
  const baseF0 = $derived(baselineF0(oldest));
  const baseScale = $derived(oldest[0]?.result.cues.scale ?? null);
  const breaks = $derived(methodBreaks(reson));
  const cards = $derived(summaryCards(oldest));
  const flagged = $derived(reson.filter((p) => p.flag).length);
  const FLAG_NOTE = `Your pitch was more than ${F0_FLAG_ST} semitones higher than at the start. Resonance may read slightly high.`;
  const hasTarget = $derived(!!targets.pitch || !!targets.scale);
  const byId = $derived(new Map(oldest.map((s) => [s.id, s])));

  const thisYear = new Date().getFullYear();
  const dayStr = (t: number, year = false) => {
    const d = new Date(t);
    return d.toLocaleDateString(undefined, {
      weekday: year ? undefined : 'short',
      day: 'numeric',
      month: 'short',
      ...(year || d.getFullYear() !== thisYear ? { year: 'numeric' } : {}),
    });
  };
  const since = $derived(
    oldest.length
      ? new Date(oldest[0].createdAt).toLocaleDateString(undefined, {
          day: 'numeric',
          month: 'short',
          ...(new Date(oldest[0].createdAt).getFullYear() !== thisYear
            ? { year: 'numeric' }
            : {}),
        })
      : '',
  );
  const range2 = (lo: number, hi: number, d: number) =>
    `${lo.toFixed(d)}–${hi.toFixed(d)}`;
  function tipOf(id: string) {
    const s = byId.get(id);
    if (!s) return null;
    const c = s.result.cues;
    const items: { label: string; value: string; range: string }[] = [];
    if (Number.isFinite(c.f0MedianHz))
      items.push({
        label: 'Pitch',
        value: `${c.f0MedianHz.toFixed(0)} Hz`,
        range: c.f0MedianCi ? range2(c.f0MedianCi[0], c.f0MedianCi[1], 0) : '',
      });
    items.push({
      label: 'Resonance',
      value: c.scale.toFixed(2),
      range: range2(c.scaleCi[0], c.scaleCi[1], 2),
    });
    return {
      when: `${dayStr(Date.parse(s.createdAt))} · ${s.source === 'file' ? 'from a file' : 'microphone'}`,
      items,
    };
  }
  const openId = (id: string) => {
    const s = byId.get(id);
    if (s) onopen(s);
  };
  const openTime = (t: number) => {
    const s = oldest.find((x) => Date.parse(x.createdAt) === t);
    if (s) onopen(s);
  };
</script>

{#if sessions !== null}
  <div class="pagehead">
    <h1>Progress</h1>
    {#if sessions.length}
      <span class="sub"
        >{sessions.length}
        {sessions.length === 1 ? 'session' : 'sessions'} since {since}</span
      >
    {/if}
    <span class="spacer"></span>
    {#if ready}
      <Segmented label="Time range" bind:value={range} options={RANGES} />
      <TargetEditor {targets} onsave={setTargets} />
    {/if}
  </div>
  <RecomputeNotice {sessions} ondone={refresh} />
  {#if ready && cards}
    <div class="trends" data-testid="trend">
      <div class="card tcard" data-testid="trend-pitch">
        <span class="ic flat">
          {#if cards.pitch.missing || Math.round(cards.pitch.diff) === 0}
            <Equal size={20} aria-hidden="true" />
          {:else if cards.pitch.diff > 0}
            <MoveUpRight size={20} aria-hidden="true" />
          {:else}
            <MoveDownRight size={20} aria-hidden="true" />
          {/if}
        </span>
        <div>
          {#if cards.pitch.missing}
            <b>Pitch: not compared</b>
            <div class="sm muted">
              Pitch could not be measured in the first or the latest session.
            </div>
          {:else}
            <b
              >{
                Math.round(cards.pitch.diff) === 0
                  ? 'Pitch: about the same as when you started'
                  : `Pitch: ${signed(cards.pitch.diff)} Hz since you started`
              }</b
            >
            <div class="sm muted">
              {cards.pitch.from.toFixed(0)} → {cards.pitch.to.toFixed(0)} Hz ({
              signed(cards.pitch.st, 1)} semitones)<span class="hide-sm"
                >. This is only the difference. There is no check yet for
                whether it is a real change</span
              >.
            </div>
          {/if}
        </div>
      </div>
      <div class="card tcard" data-testid="trend-scale">
        <span
          class="ic"
          class:up={cards.scale.dir !== 'none'}
          class:flat={cards.scale.dir === 'none'}
        >
          {#if cards.scale.dir === 'up'}
            <MoveUpRight size={20} aria-hidden="true" />
          {:else if cards.scale.dir === 'down'}
            <MoveDownRight size={20} aria-hidden="true" />
          {:else}
            <Equal size={20} aria-hidden="true" />
          {/if}
        </span>
        <div>
          {#if cards.scale.methodDiffers}
            <b>Resonance: not compared</b>
            <div class="sm muted">
              {cards.scale.from.toFixed(2)} → {cards.scale.to.toFixed(2)
              }<span class="hide-sm"
                >. The first and latest sessions were measured with different
                versions of the app, so they cannot be compared</span
              >.
            </div>
          {:else if cards.scale.dir === 'none'}
            <b>Resonance: no clear change yet</b>
            <div class="sm muted">
              {cards.scale.from.toFixed(2)} → {cards.scale.to.toFixed(2)
              }<span class="hide-sm"
                >. The change may be measurement error. Keep recording to find
                out</span
              >.
            </div>
          {:else}
            <b
              >Resonance: clear change, {cards.scale.pct.toFixed(0)}%
              {cards.scale.dir === 'up' ? 'higher' : 'lower'}</b
            >
            <div class="sm muted">
              {cards.scale.from.toFixed(2)} → {cards.scale.to.toFixed(2)
              }<span class="hide-sm"
                >. The change is larger than the usual measurement error</span
              >.
            </div>
          {/if}
        </div>
      </div>
    </div>
    <div class="charts" data-testid="charts">
      <TimeChart
        kind="pitch"
        title="Pitch"
        icon={AudioLines}
        sub="Hz, median per session"
        unit="Hz"
        digits={0}
        pts={pitch}
        {domain}
        baseline={baseF0}
        target={targets.pitch}
        {breaks}
        female={groupSpread(reference, 'F', 'f0')}
        male={groupSpread(reference, 'M', 'f0')}
        {tipOf}
        onopen={openId}
        bind:selected
        bind:origin
      />
      <TimeChart
        kind="scale"
        title="Resonance"
        icon={Waves}
        sub="scale"
        unit=""
        digits={2}
        pts={reson}
        {domain}
        baseline={baseScale}
        target={targets.scale}
        {breaks}
        female={groupSpread(reference, 'F', 'scale')}
        male={groupSpread(reference, 'M', 'scale')}
        flagNote={FLAG_NOTE}
        {tipOf}
        onopen={openId}
        bind:selected
        bind:origin
      />
    </div>
    <div class="legend" data-testid="legend">
      <span
        ><svg width="18" height="14" aria-hidden="true">
          <rect
            x="5"
            y="0"
            width="8"
            height="14"
            rx="4"
            fill="var(--accent-data)"
            fill-opacity=".28"
          />
          <circle cx="9" cy="7" r="4" fill="var(--accent-data)" /></svg
        >Session, 95% range</span
      >
      <span
        ><svg width="22" height="6" aria-hidden="true">
          <line
            x1="0"
            x2="22"
            y1="3"
            y2="3"
            stroke="var(--text-muted)"
            stroke-dasharray="6 4"
          /></svg
        >Start</span
      >
      {#if hasTarget}
        <span
          ><svg width="18" height="12" aria-hidden="true">
            <rect
              width="18"
              height="12"
              rx="2"
              fill="var(--accent-soft)"
              stroke="var(--accent-data)"
              stroke-dasharray="2 2"
            /></svg
          >Target</span
        >
      {/if}
      {#if flagged}
        <span data-testid="flag-note"
          ><svg width="14" height="14" aria-hidden="true">
            <circle
              cx="7"
              cy="7"
              r="5"
              fill="none"
              stroke="var(--accent-data)"
              stroke-width="2"
            /></svg
          >Your pitch was more than {F0_FLAG_ST} semitones higher than at the
          start. Resonance may read slightly high.</span
        >
      {/if}
      {#if reference}
        <span
          ><span class="mk f"></span><span class="mk m"></span>&nbsp;Typical
          female / male range</span
        >
      {/if}
    </div>
  {:else if sessions.length === 1}
    <section class="card empty" data-testid="one-session">
      <IconBadge icon={ChartSpline} name="chart-spline" size={80} />
      <div class="ghostchart" aria-hidden="true">
        <Sparkline points={NO_POINTS} label="" />
      </div>
      <p class="lead">Make a new recording on another day to see a trend</p>
      <p class="muted">
        You have one session so far. Charts appear after your second session.
      </p>
      <Button
        variant="secondary"
        icon={MicIcon}
        href="#/"
        data-testid="one-record"
        >New recording</Button
      >
    </section>
  {:else}
    <section class="card empty" data-testid="no-sessions">
      <IconBadge icon={ChartSpline} name="chart-spline" size={88} />
      <div class="ghostchart" aria-hidden="true">
        <Sparkline points={NO_POINTS} label="" />
      </div>
      <p class="lead">No sessions yet.</p>
      <p class="muted">
        Record on two different days to see a trend. Your sessions will be
        listed here.
      </p>
      <Button
        variant="secondary"
        icon={MicIcon}
        href="#/"
        data-testid="empty-record"
        >New recording</Button
      >
    </section>
  {/if}
  {#if sessions.length}
    <div class="lower">
      <section class="card" aria-labelledby="cal-h">
        <div class="card-head">
          <span class="ico"><Calendar size={18} aria-hidden="true" /></span>
          <h2 id="cal-h">Recording dates</h2>
        </div>
        <CalendarStrip
          times={sessions.map((s) => Date.parse(s.createdAt))}
          open={openTime}
        />
      </section>
      <History {sessions} onchange={refresh} {selected} />
    </div>
  {/if}
{/if}

<style>
  .pagehead {
    display: flex;
    align-items: flex-end;
    gap: var(--sp-4);
    flex-wrap: wrap;
  }
  .pagehead h1 {
    display: block;
    margin: 0;
    font-size: var(--fs-2xl);
  }
  .sub {
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
  .spacer {
    flex: 1;
  }
  .pagehead:has(:global(.seg)) {
    align-items: center;
  }
  .trends {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-4);
  }
  .tcard {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
  }
  .tcard .ic {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border-radius: var(--r-md);
    flex: none;
  }
  .ic.up {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .ic.flat {
    background: var(--surface-2);
    color: var(--text-muted);
  }
  .sm {
    font-size: var(--fs-sm);
  }
  .charts {
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .legend {
    display: flex;
    gap: var(--sp-4);
    flex-wrap: wrap;
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .legend span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .mk {
    display: inline-block;
    flex: none;
  }
  .mk.f {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--female);
  }
  .mk.m {
    width: 0;
    height: 0;
    border-left: 6px solid transparent;
    border-right: 6px solid transparent;
    border-bottom: 10px solid var(--male);
  }
  .lower {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: var(--sp-5);
    align-items: start;
  }
  .lower > :global(*) {
    min-width: 0;
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-3);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .card-head .ico {
    display: grid;
    color: var(--text-muted);
  }
  .card:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--sp-2);
    padding: var(--sp-8) var(--sp-5);
  }
  .empty p {
    margin: 0;
  }
  .lead {
    font-family: var(--font-display);
    font-size: var(--fs-lg);
    font-weight: var(--fw-semibold);
  }
  .ghostchart {
    width: 100%;
    max-width: 18rem;
  }
  @media (max-width: 899px) {
    .trends,
    .lower {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  @media (max-width: 639px) {
    .pagehead {
      gap: var(--sp-3);
    }
    .pagehead > .spacer {
      display: none;
    }
    .hide-sm {
      display: none;
    }
    .tcard {
      padding: var(--sp-3);
    }
    .tcard .ic {
      width: 36px;
      height: 36px;
    }
    .trends {
      gap: var(--sp-2);
    }
  }
</style>
