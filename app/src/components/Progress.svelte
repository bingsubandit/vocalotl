<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  import { listSessions, type Session } from '../lib/storage';
  import { sessionsRev, bumpSessions } from '../lib/sessionsStore.svelte';
  import {
    baselineF0,
    inRange,
    series,
    timeDomain,
    type RangeId,
  } from '../lib/progress';
  import { groupSpread } from '../lib/bands';
  import {
    DEFAULT_PASSAGE,
    PASSAGES,
    passageCounts,
    passageInfo,
    passageOf,
    type PassageId,
  } from '../lib/passages';
  import PassageMark from './PassageMark.svelte';
  import NcIcon from './NcIcon.svelte';
  import { reasonText } from '../lib/notcompared';
  import { goalState } from '../lib/goalStore.svelte';
  import { startAndLatest, targetBand } from '../lib/goal';
  import Target from '@lucide/svelte/icons/target';
  import type { Reference } from '../lib/reference';
  import { claimsFor, comparableDay, otherSetupIds } from '../lib/claims';
  import ClaimMark from './ClaimMark.svelte';
  import ClaimsHow from './ClaimsHow.svelte';
  import IconBadge from '../design/IconBadge.svelte';
  import Segmented from '../design/Segmented.svelte';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
  import Button from '../design/Button.svelte';
  import MicIcon from '@lucide/svelte/icons/mic';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Waves from '@lucide/svelte/icons/waves';
  import Calendar from '@lucide/svelte/icons/calendar';
  import History from './History.svelte';
  import Sparkline from './Sparkline.svelte';
  import TimeChart from './TimeChart.svelte';
  import CalendarStrip from './CalendarStrip.svelte';
  import VoiceQualityProgress from './VoiceQualityProgress.svelte';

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
  // loads on mount and again whenever something changes the store (import, delete)
  $effect(() => {
    void sessionsRev.n;
    void listSessions().then(
      (l) => (sessions = l),
      () => (sessions = []),
    );
  });
  const refresh = bumpSessions;

  const goal = $derived(goalState.goal);
  const targets = $derived({
    pitch: targetBand(goal, 'f0'),
    scale: targetBand(goal, 'sc'),
  });
  let range = $state<RangeId>('3m');
  let selected = $state<string | null>(null);
  let origin = $state<'pitch' | 'scale' | null>(null);

  // One text at a time (docs/design/passages-review-1.md): the charts, trends and goal use the sessions of the chosen text;
  // the sessions of the others stay on the charts as faint squares, never joined. Starts on the text of your latest session.
  const allOldest = $derived(sessions ? [...sessions].reverse() : []);
  const counts = $derived(passageCounts(allOldest));
  const present = $derived(PASSAGES.filter((p) => counts[p.id] > 0));
  let picked = $state<PassageId | null>(null);
  const chosen = $derived<PassageId>(
    picked && counts[picked] > 0
      ? picked
      : sessions?.length
        ? passageOf(sessions[0])
        : DEFAULT_PASSAGE,
  );
  const oldest = $derived(allOldest.filter((s) => passageOf(s) === chosen));
  const elsewhere = $derived(allOldest.filter((s) => passageOf(s) !== chosen));
  const ready = $derived(oldest.length >= 2);
  const visible = $derived(new Set(inRange(allOldest, range).map((s) => s.id)));
  const pitch = $derived(
    series(oldest, 'pitch').filter((p) => visible.has(p.id)),
  );
  const reson = $derived(
    series(oldest, 'scale').filter((p) => visible.has(p.id)),
  );
  const faintPitch = $derived(
    series(elsewhere, 'pitch').filter((p) => visible.has(p.id)),
  );
  const faintReson = $derived(
    series(elsewhere, 'scale').filter((p) => visible.has(p.id)),
  );
  const domain = $derived(
    timeDomain(
      reson.length
        ? [...reson, ...faintReson].map((p) => p.t)
        : [Date.now() - 30 * 864e5, Date.now()],
    ),
  );
  // Start: the goal's start session when it is a session of this text, else the first session of this text.
  const startSession = $derived(
    goal?.baseId ? startAndLatest(goal, [...oldest].reverse()).base : null,
  );
  const baseF0 = $derived(
    startSession && Number.isFinite(startSession.result.cues.f0MedianHz)
      ? startSession.result.cues.f0MedianHz
      : baselineF0(oldest),
  );
  const baseScale = $derived(
    (startSession ?? oldest[0])?.result.cues.scale ?? null,
  );
  const claims = $derived(
    ready ? claimsFor(startSession ?? oldest[0], oldest[oldest.length - 1]) : null,
  );
  const sameSince = $derived(comparableDay(oldest));
  const other = $derived(otherSetupIds(oldest));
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
    allOldest.length
      ? new Date(allOldest[0].createdAt).toLocaleDateString(undefined, {
          day: 'numeric',
          month: 'short',
          ...(new Date(allOldest[0].createdAt).getFullYear() !== thisYear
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
      value: fmtRes(c.scale),
      range: range2(resPct(c.scaleCi[0]), resPct(c.scaleCi[1]), 0),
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
    {#if present.length > 1}
      <div class="pfilter" role="group" aria-label="Text" data-testid="passage-filter">
        {#each present as p (p.id)}
          <button
            type="button"
            aria-pressed={p.id === chosen}
            onclick={() => (picked = p.id)}
            data-testid="filter-{p.id}"
          >
            <PassageMark id={p.id} size={22} />{p.name}<span class="c">{counts[p.id]}</span>
          </button>
        {/each}
      </div>
    {/if}
    {#if ready}
      <Segmented label="Time range" bind:value={range} options={RANGES} />
      <Button
        variant="secondary"
        icon={Target}
        href={goal ? '#/goal/edit' : '#/goal'}
        data-testid="set-target">Goal</Button
      >
    {/if}
  </div>
  {#if ready && claims}
    <div class="trends" class:one={!claims?.comparable} data-testid="trend">
      {#if claims && !claims.comparable}
        <div class="card tcard" data-testid="trend-nocomp">
          <NcIcon why={claims.why} from={chosen} to={chosen} size={44} />
          <div>
            <b>Not compared</b>
            <div class="sm muted">
              {reasonText(claims.why)}{#if sameSince}&nbsp;· same mic since {sameSince}{/if}
            </div>
          </div>
        </div>
      {:else if claims}
        {#each [claims.pitch, claims.scale] as c (c.kind)}
          <div class="card tcard" data-testid="trend-{c.kind === 'pitch' ? 'pitch' : 'scale'}">
            <ClaimMark verdict={c.verdict} size={44} />
            <div>
              <b>{c.name}: {c.words}</b>
              {#if c.verdict !== 'missing'}
                <div class="sm muted">{c.nums}</div>
              {/if}
            </div>
          </div>
        {/each}
      {/if}
    </div>
    <ClaimsHow />
    <div class="charts" data-testid="charts">
      <TimeChart
        kind="pitch"
        title="Pitch"
        icon={AudioLines}
        sub="Hz, median per session"
        unit="Hz"
        digits={0}
        pts={pitch}
        faint={faintPitch}
        {domain}
        baseline={baseF0}
        target={targets.pitch}
        female={groupSpread(reference, 'F', 'f0')}
        male={groupSpread(reference, 'M', 'f0')}
        {tipOf}
        {other}
        onopen={openId}
        bind:selected
        bind:origin
      />
      <TimeChart
        kind="scale"
        title="Resonance"
        icon={Waves}
        sub="% of the reference"
        unit="%"
        digits={2}
        pts={reson}
        faint={faintReson}
        {domain}
        baseline={baseScale}
        target={targets.scale}
        female={groupSpread(reference, 'F', 'scale')}
        male={groupSpread(reference, 'M', 'scale')}
        {tipOf}
        {other}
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
      {#if other.size}
        <span
          ><svg width="16" height="16" aria-hidden="true">
            <circle
              cx="8"
              cy="8"
              r="5"
              fill="var(--surface)"
              stroke="var(--text-muted)"
              stroke-width="2"
              stroke-dasharray="3 2"
            /></svg
          >Other mic</span
        >
      {/if}
      {#if faintReson.length || faintPitch.length}
        <span data-testid="legend-faint"
          ><svg width="14" height="14" aria-hidden="true">
            <rect
              x="2"
              y="2"
              width="10"
              height="10"
              rx="2"
              fill="none"
              stroke="var(--warn)"
              stroke-width="1.5"
              stroke-dasharray="2 2"
            /></svg
          >{[...new Set(elsewhere.map((s) => passageInfo(s.passage).name))].join(', ')} · not compared</span
        >
      {/if}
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
      {#if reference}
        <span
          ><span class="mk f"></span><span class="mk m"></span>&nbsp;Typical
          female / male range</span
        >
      {/if}
    </div>
    <VoiceQualityProgress {oldest} />
  {:else if oldest.length === 1 && sessions.length > 0}
    <section class="card empty" data-testid="one-session">
      <IconBadge icon={ChartSpline} name="chart-spline" size={80} />
      <div class="ghostchart" aria-hidden="true">
        <Sparkline points={NO_POINTS} label="" />
      </div>
      <p class="lead">Make a new recording on another day to see a trend</p>
      <p class="muted">
        {#if sessions.length === 1}
          You have one session so far. Charts appear after your second session.
        {:else}
          One session of this text so far. Charts appear after the second.
        {/if}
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
  /* The text control: a segmented control of the texts you have sessions with (mark, name, count). */
  .pfilter {
    display: inline-flex;
    gap: 2px;
    padding: 3px;
    border-radius: var(--r-full);
    background: var(--surface-2);
    max-width: 100%;
  }
  .pfilter button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 34px;
    padding: 0 var(--sp-3) 0 6px;
    border: 0;
    border-radius: var(--r-full);
    background: transparent;
    color: var(--text-muted);
    font: inherit;
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
    cursor: pointer;
  }
  .pfilter button:hover {
    color: var(--text);
  }
  .pfilter button[aria-pressed='true'] {
    background: var(--surface);
    color: var(--text);
    box-shadow: var(--elev-1);
  }
  .pfilter .c {
    font-variant-numeric: tabular-nums;
    font-weight: var(--fw-regular);
  }
  @media (pointer: coarse) {
    .pfilter {
      padding: 0;
    }
    .pfilter button {
      min-height: var(--touch);
    }
  }
  @media (max-width: 639px) {
    .pfilter button {
      padding: 0 var(--sp-2) 0 4px;
    }
  }
  .trends {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-4);
  }
  .trends.one {
    grid-template-columns: minmax(0, 1fr);
  }
  .tcard {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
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
    .tcard {
      padding: var(--sp-3);
    }
    .trends {
      gap: var(--sp-2);
    }
  }
</style>
