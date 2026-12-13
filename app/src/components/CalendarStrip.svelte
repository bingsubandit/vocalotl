<script lang="ts">
  import { calendar } from '../lib/progress';

  // The last 12 weeks, one column per week (Monday on top), a filled dot for each day with a session and an empty
  // ring for the others (shape, not only colour); the caption says the same in words.
  let {
    times,
    now = new Date(),
    nWeeks = 12,
    compact = false,
    open,
  }: {
    times: number[];
    now?: Date;
    nWeeks?: number;
    /** Home: caption above as "N sessions in M weeks", month names only at a month start, a ring on the latest day. */
    compact?: boolean;
    /** Progress: a day with a session is a button that opens it (the latest of that day). */
    open?: (time: number) => void;
  } = $props();
  const weeks = $derived(calendar(times, now, nWeeks));
  const latest = $derived(times.length ? new Date(Math.max(...times)) : null);
  const sameDay = (a: Date, b: Date | null) =>
    !!b && a.toDateString() === b.toDateString();
  const days = $derived(weeks.flat().filter((c) => c.n > 0).length);
  const count = $derived(weeks.flat().reduce((a, c) => a + c.n, 0));
  // the latest session of each day, for the day buttons
  const latestOf = $derived.by(() => {
    const m = new Map<string, number>();
    for (const t of times) {
      const k = new Date(t).toDateString();
      m.set(k, Math.max(m.get(k) ?? 0, t));
    }
    return m;
  });
  let hot = $state<{ text: string; x: number; y: number } | null>(null);
  const showTip = (e: Event, text: string) => {
    const el = e.currentTarget as HTMLElement;
    hot = {
      text,
      x: el.offsetLeft + el.offsetWidth / 2,
      y: el.offsetTop,
    };
  };
  const short = (d: Date) =>
    d.toLocaleDateString(undefined, {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
    });
  const full = (d: Date) =>
    d.toLocaleDateString(undefined, {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  // A month name above the first column and above each week that holds the 1st of a month.
  function monthLabel(wk: { date: Date }[], i: number) {
    const first = wk.find((x) => x.date.getDate() === 1);
    // the first column is named only when the next column does not start a month (the names would collide)
    const next = weeks[i + 1]?.some((x) => x.date.getDate() === 1);
    const c = first ?? (!compact && i === 0 && !next ? wk[0] : null);
    return c ? c.date.toLocaleDateString(undefined, { month: 'short' }) : '';
  }
</script>

<figure
  class="cal"
  class:first={compact}
  class:roomy={!compact}
  style:--weeks={nWeeks}
  data-testid="calendar"
>
  <div
    class="grid"
    role={open ? 'group' : 'img'}
    aria-label="Calendar of the last {nWeeks} weeks: {count} {count === 1
      ? 'session'
      : 'sessions'} on {days} {days === 1 ? 'day' : 'days'}."
  >
    <span class="corner"></span>
    {#each weeks as wk, i (i)}
      <span class="month" aria-hidden="true">{monthLabel(wk, i)}</span>
    {/each}
    {#each [0, 1, 2, 3, 4, 5, 6] as d (d)}
      <span class="wd" aria-hidden="true"
        >{d % 2 === 0 && d < 5 ? 'MTWTFSS'[d] : ''}</span
      >
      {#each weeks as wk, i (i)}
        {@const c = wk[d]}
        {#if open && c.n > 0}
          <button
            type="button"
            class="day on go"
            class:latest={sameDay(c.date, latest)}
            data-n={c.n}
            aria-label="Open {c.n > 1 ? 'latest ' : ''}session, {short(c.date)}{c.n > 1 ? ` (${c.n} sessions that day)` : ''}"
            onclick={() => open(latestOf.get(c.date.toDateString()) ?? 0)}
            onmouseenter={(e) => showTip(e, `${short(c.date)} · Open session`)}
            onfocus={(e) => showTip(e, `${short(c.date)} · Open session`)}
            onmouseleave={() => (hot = null)}
            onblur={() => (hot = null)}
          ></button>
        {:else}
          <span
            class="day"
            class:on={c.n > 0}
            class:future={c.future}
            class:latest={sameDay(c.date, latest)}
            data-n={c.n}
            title="{full(c.date)}{c.n ? `: ${c.n} ${c.n === 1 ? 'session' : 'sessions'}` : ''}"
          ></span>
        {/if}
      {/each}
    {/each}
  </div>
  {#if hot}
    <span
      class="caltip"
      role="presentation"
      style:left="{hot.x}px"
      style:top="{hot.y - 8}px"
      >{hot.text}</span
    >
  {/if}
  <figcaption class="small muted" class:sr-only={!compact}>
    {#if compact}
      {count} {count === 1 ? 'session' : 'sessions'} in {nWeeks} weeks
    {:else}
      Last {nWeeks} weeks: {count} {count === 1 ? 'session' : 'sessions'} on
      {days} {days === 1 ? 'day' : 'days'}
    {/if}
  </figcaption>
</figure>

<style>
  .cal {
    position: relative;
    margin: 0;
    display: grid;
    gap: var(--space-2);
    --cell: 16px;
  }
  .cal.roomy {
    --cell: 14px;
  }
  .first figcaption {
    order: -1;
  }
  .grid {
    display: grid;
    grid-template-columns: 1rem repeat(var(--weeks, 12), var(--cell));
    grid-auto-rows: var(--cell);
    gap: 4px;
    align-items: center;
    width: max-content;
    max-width: 100%;
  }
  .roomy .grid {
    grid-template-columns: 22px repeat(var(--weeks, 12), var(--cell));
  }
  .month,
  .wd {
    font-size: var(--text-sm);
    color: var(--text-muted);
    white-space: nowrap;
    overflow: visible;
  }
  .month {
    height: 18px;
    line-height: 18px;
  }
  .wd {
    font-size: 0.75rem;
  }
  .day {
    display: block;
    width: var(--cell);
    height: var(--cell);
    padding: 0;
    border: 0;
    border-radius: 4px;
    background: var(--surface-2);
    transition:
      background-color var(--dur-base) var(--ease),
      transform var(--dur-base) var(--ease);
  }
  .day.on {
    background: var(--accent-data);
  }
  .cal:not(.roomy) .day:hover {
    transform: scale(1.2);
  }
  button.day {
    cursor: pointer;
  }
  button.day:hover,
  button.day:focus-visible {
    outline: 2px solid var(--accent-data);
    outline-offset: 2px;
    border-radius: 4px;
  }
  button.day:focus-visible {
    outline-color: var(--focus-ring);
  }
  .day.latest {
    outline: 2px solid var(--text);
    outline-offset: -1px;
  }
  button.day.latest:hover,
  button.day.latest:focus-visible {
    outline-offset: 2px;
  }
  .day.future {
    visibility: hidden;
  }
  .caltip {
    position: absolute;
    z-index: var(--z-tooltip);
    transform: translate(-50%, -100%);
    padding: var(--sp-1) var(--sp-2);
    border-radius: var(--r-xs);
    background: var(--text);
    color: var(--surface);
    font-size: var(--fs-xs);
    font-weight: var(--fw-medium);
    white-space: nowrap;
    box-shadow: var(--elev-2);
    pointer-events: none;
  }
</style>
