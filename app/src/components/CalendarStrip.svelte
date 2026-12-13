<script lang="ts">
  import { calendar } from '../lib/progress';

  // The last 12 weeks, one column per week (Monday on top), a filled dot for each day with a session and an empty
  // ring for the others (shape, not only colour); the caption says the same in words.
  let {
    times,
    now = new Date(),
    nWeeks = 12,
    compact = false,
  }: {
    times: number[];
    now?: Date;
    nWeeks?: number;
    /** Home: caption above as "N sessions in M weeks", month names only at a month start, a ring on the latest day. */
    compact?: boolean;
  } = $props();
  const weeks = $derived(calendar(times, now, nWeeks));
  const latest = $derived(times.length ? new Date(Math.max(...times)) : null);
  const sameDay = (a: Date, b: Date | null) =>
    !!b && a.toDateString() === b.toDateString();
  const days = $derived(weeks.flat().filter((c) => c.n > 0).length);
  const count = $derived(weeks.flat().reduce((a, c) => a + c.n, 0));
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
  style:--weeks={nWeeks}
  data-testid="calendar"
>
  <div
    class="grid"
    role="img"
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
        >{d % 2 === 0 ? 'MTWTFSS'[d] : ''}</span
      >
      {#each weeks as wk, i (i)}
        {@const c = wk[d]}
        <span
          class="day"
          class:on={c.n > 0}
          class:future={c.future}
          class:latest={compact && sameDay(c.date, latest)}
          data-n={c.n}
          title="{full(c.date)}{c.n ? `: ${c.n} ${c.n === 1 ? 'session' : 'sessions'}` : ''}"
        ></span>
      {/each}
    {/each}
  </div>
  <figcaption class="small muted">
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
    margin: 0;
    display: grid;
    gap: var(--space-2);
  }
  .first figcaption {
    order: -1;
  }
  .grid {
    display: grid;
    grid-template-columns: 1rem repeat(var(--weeks, 12), 16px);
    grid-auto-rows: 16px;
    gap: 4px;
    align-items: center;
    width: max-content;
    max-width: 100%;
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
    width: 16px;
    height: 16px;
    border-radius: 4px;
    background: var(--surface-2);
    transition:
      background-color var(--dur-2) var(--ease),
      transform var(--dur-2) var(--ease);
  }
  .day.on {
    background: var(--accent);
  }
  .day:hover {
    transform: scale(1.2);
  }
  .day.latest {
    outline: 2px solid var(--text);
    outline-offset: -1px;
  }
  .day.future {
    visibility: hidden;
  }
</style>
