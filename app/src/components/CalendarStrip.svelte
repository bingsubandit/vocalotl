<script lang="ts">
  import { calendar } from '../lib/progress';

  // The last 12 weeks, one column per week (Monday on top), a filled dot for each day with a session and an empty
  // ring for the others (shape, not only colour); the caption says the same in words.
  let { times, now = new Date() }: { times: number[]; now?: Date } = $props();
  const weeks = $derived(calendar(times, now, 12));
  const days = $derived(weeks.flat().filter((c) => c.n > 0).length);
  const count = $derived(weeks.flat().reduce((a, c) => a + c.n, 0));
  const fmt = (d: Date) =>
    d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
</script>

<figure class="cal" data-testid="calendar">
  <div
    class="grid"
    role="img"
    aria-label="Calendar of the last 12 weeks: {count} {count === 1
      ? 'session'
      : 'sessions'} on {days} {days === 1 ? 'day' : 'days'}."
  >
    {#each weeks as wk, i (i)}
      <div class="week">
        {#each wk as c (c.date.getTime())}
          <span
            class="day"
            class:on={c.n > 0}
            class:future={c.future}
            data-n={c.n}
            title="{fmt(c.date)}{c.n ? `: ${c.n} ${c.n === 1 ? 'session' : 'sessions'}` : ''}"
          ></span>
        {/each}
      </div>
    {/each}
  </div>
  <figcaption class="small muted">
    Last 12 weeks: {count} {count === 1 ? 'session' : 'sessions'} on {days}
    {days === 1 ? 'day' : 'days'}
  </figcaption>
</figure>

<style>
  .cal {
    margin: 0;
    display: grid;
    gap: var(--space-2);
  }
  .grid {
    display: flex;
    gap: 5px;
  }
  .week {
    display: grid;
    gap: 5px;
  }
  .day {
    width: 14px;
    height: 14px;
    box-sizing: border-box;
    border-radius: 50%;
    border: 2px solid var(--border);
    transition:
      background-color var(--dur-2) var(--ease),
      transform var(--dur-2) var(--ease);
  }
  .day.on {
    background: var(--accent);
    border-color: var(--accent);
  }
  .day.future {
    visibility: hidden;
  }
</style>
