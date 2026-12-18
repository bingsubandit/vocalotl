<script lang="ts">
  // Focus-mode reading (design: docs/design/mockups/reading.html): the passage on screen and a dock with the
  // record or stop ring (its outline fills as the take runs, against the expected reading time), the timer, the live
  // level and "start again". The passage is not highlighted as it is read: that needs live alignment, which the
  // capture pipeline does not do (the aligner runs on the finished take).
  import Square from '@lucide/svelte/icons/square';
  import Mic from '@lucide/svelte/icons/mic';
  import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
  import Check from '@lucide/svelte/icons/check';
  import EqualNot from '@lucide/svelte/icons/equal-not';
  import Info from '@lucide/svelte/icons/info';
  import Switch from '../design/Switch.svelte';
  import IconButton from '../design/IconButton.svelte';
  import LevelMeter from '../design/LevelMeter.svelte';
  import { clock, ZONE_LABEL, type Zone } from '../lib/level';
  import { PASSAGES, passageCounts, passageInfo, type PassageId } from '../lib/passages';
  import PassageMark from './PassageMark.svelte';

  let {
    text,
    passage = $bindable('rainbow'),
    counts = passageCounts([]),
    sayOnce = false,
    recording,
    elapsed,
    expected,
    pos,
    zone,
    saveSession = $bindable(true),
    locked = false,
    onstart,
    onstop,
    onagain,
  }: {
    text: string;
    /** The text to read (`lib/passages.ts`). Chosen on the tiles above the text while nothing is recording. */
    passage?: PassageId;
    /** Your sessions per text: the dots under each tile. */
    counts?: Record<PassageId, number>;
    /** A text other than your usual one is chosen and you have sessions of another: say once that it is compared only with itself. */
    sayOnce?: boolean;
    recording: boolean;
    elapsed: number;
    expected: number;
    pos: number;
    zone: Zone | null;
    /** This session is stored as the settings say (on), or nothing of it is written (off). */
    saveSession?: boolean;
    /** Both Keep recordings and Keep progress are off: there is nothing to save. */
    locked?: boolean;
    onstart: () => void;
    onstop: () => void;
    onagain: () => void;
  } = $props();

  const R = 39;
  const C = 2 * Math.PI * R;
  const frac = $derived(
    recording ? Math.min(1, elapsed / Math.max(1, expected)) : 0,
  );
  const left = $derived(Math.max(0, expected - elapsed));
  // For screen readers: the time every 15 s, not every tick.
  const spoken = $derived(
    recording
      ? `Recording, ${Math.floor(elapsed / 15) * 15} seconds`
      : 'Ready to record',
  );
</script>

<div class="reading">
  <h1 class="sr-only" tabindex="-1" data-autofocus-reading>
    Read the passage aloud
  </h1>
  <div class="chips">
    {#if recording}
      <span class="badge danger"><span class="dot"></span>Recording</span>
    {:else}
      <span class="badge">Ready</span>
    {/if}
    {#if recording}
      <span class="badge"
        ><PassageMark id={passage} size={20} />{passageInfo(passage).name}</span
      >
    {/if}
    <span class="badge desk"
      ><Info size={12} aria-hidden="true" />Read at your normal speed and
      voice</span
    >
  </div>
  {#if !recording}
    <div class="picker" role="radiogroup" aria-label="Text to read" data-testid="picker">
      {#each PASSAGES as p, i (p.id)}
        {@const on = p.id === passage}
        {@const n = counts[p.id]}
        <button
          type="button"
          class="ptile"
          role="radio"
          aria-checked={on}
          aria-label="{p.name}, {n} of your {n === 1 ? 'session' : 'sessions'}"
          tabindex={on ? 0 : -1}
          data-testid="pick-{p.id}"
          onclick={() => (passage = p.id)}
          onkeydown={(e) => {
            const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
            if (!d) return;
            e.preventDefault();
            const next = PASSAGES[(i + d + PASSAGES.length) % PASSAGES.length];
            passage = next.id;
            (e.currentTarget as HTMLElement).parentElement?.querySelector<HTMLElement>(`[data-testid="pick-${next.id}"]`)?.focus();
          }}
        >
          {#if on}<span class="ck"><Check size={14} aria-hidden="true" /></span>{/if}
          <PassageMark id={p.id} size={36} plain={on} />
          <span class="nm">{p.name}</span>
          <span class="dots" class:none={n === 0} aria-hidden="true">
            {#if n === 0}<i></i>{:else if n <= 5}{#each Array(n) as _, k (k)}<i></i>{/each}{:else}<i></i><i></i><i></i>{n}{/if}
          </span>
        </button>
      {/each}
    </div>
    {#if sayOnce}
      <div class="newnote" data-testid="compared-only">
        <span class="badge warn"
          ><EqualNot size={14} aria-hidden="true" />Compared only with {passageInfo(passage).name}</span
        >
      </div>
    {/if}
  {/if}
  <blockquote class="passage" data-testid="passage">{text}</blockquote>
</div>

<section class="dock" aria-label="Recording controls">
  <p class="sr-only" role="status">{spoken}</p>
  {#if !recording}
    <div class="sessctl">
      <div class="t">
        <b id="sc-save">Save this session</b>
        {#if locked}
          <span id="sc-why">Turn on Keep recordings or Keep progress in Settings.</span>
        {/if}
      </div>
      <Switch
        checked={locked ? false : saveSession}
        onCheckedChange={(v: boolean) => (saveSession = v)}
        labelledby="sc-save"
        disabled={locked}
        aria-describedby={locked ? 'sc-why' : undefined}
        data-testid="save-session"
      />
    </div>
  {/if}
  <div class="in">
    {#if recording}
      <button
        type="button"
        class="ring"
        aria-label="Stop and measure"
        onclick={onstop}
        data-testid="stop-reading"
        data-autofocus
      >
        <svg
          class="prog"
          viewBox="0 0 84 84"
          width="84"
          height="84"
          aria-hidden="true"
        >
          <circle
            cx="42"
            cy="42"
            r={R}
            fill="none"
            stroke="var(--surface-3)"
            stroke-width="4"
          />
          <circle
            class="arc"
            cx="42"
            cy="42"
            r={R}
            fill="none"
            stroke="var(--text)"
            stroke-width="4"
            stroke-linecap="round"
            stroke-dasharray={C}
            stroke-dashoffset={C * (1 - frac)}
          />
        </svg>
        <Square size={26} aria-hidden="true" />
      </button>
    {:else}
      <button
        type="button"
        class="ring"
        aria-label="Start recording"
        onclick={onstart}
        data-testid="start-reading"
        data-autofocus
      >
        <svg
          class="prog"
          viewBox="0 0 84 84"
          width="84"
          height="84"
          aria-hidden="true"
        >
          <circle
            cx="42"
            cy="42"
            r={R}
            fill="none"
            stroke="var(--surface-3)"
            stroke-width="4"
          />
        </svg>
        <Mic size={28} aria-hidden="true" />
      </button>
    {/if}
    <div class="time">
      <span class="timer" aria-hidden="true">{clock(elapsed)}</span>
      <span class="xs" aria-hidden="true">
        {#if !recording}
          Press Start to begin
        {:else if left > 0}
          about {clock(left)} left
        {:else}
          You can take more time
        {/if}
      </span>
    </div>
    <div class="lv">
      <LevelMeter
        level={recording ? pos : 0}
        zone={zone ?? 'good'}
        thin
        label="Input level"
      />
      <div class="scale" aria-hidden="true">
        <span>Level</span>
        {#if recording && zone}
          <span class="zone {zone}">{ZONE_LABEL[zone]}</span>
        {/if}
      </div>
    </div>
    <IconButton
      icon={RotateCcw}
      label="Start again"
      onclick={onagain}
      disabled={!recording}
      data-testid="read-again"
    />
  </div>
</section>

<style>
  .reading {
    display: flex;
    flex-direction: column;
    gap: var(--sp-6);
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: var(--sp-2);
  }
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 32px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    background: var(--surface-2);
    color: var(--text-muted);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .badge.danger {
    background: var(--danger-soft);
    color: var(--danger);
  }
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--record);
  }
  /* The picker: one radio tile per text; dots = your sessions with it (docs/design/mockups/passage-pick.html). */
  .picker {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: var(--sp-2);
    max-width: var(--measure);
    margin: 0 auto var(--sp-4);
    width: 100%;
  }
  .ptile {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    min-height: 44px;
    padding: var(--sp-3) var(--sp-2);
    border: 1px solid var(--border);
    border-radius: var(--r-md);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    cursor: pointer;
  }
  .ptile[aria-checked='true'] {
    border: 2px solid var(--accent);
    padding: calc(var(--sp-3) - 1px) calc(var(--sp-2) - 1px);
    background: var(--accent-soft);
  }
  .ptile .nm {
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    line-height: 1.2;
    text-align: center;
  }
  .ptile .ck {
    position: absolute;
    top: 6px;
    right: 6px;
    display: grid;
    color: var(--accent-link, var(--accent));
  }
  .dots {
    display: flex;
    gap: 3px;
    align-items: center;
    height: 10px;
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .dots i {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--text-muted);
  }
  .dots.none i {
    background: none;
    border: 1px solid var(--border-strong);
  }
  .newnote {
    display: flex;
    justify-content: center;
    margin: 0 auto var(--sp-4);
  }
  .badge.warn {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .passage {
    margin: 0 auto;
    max-width: var(--measure);
    font-size: 1.375rem;
    line-height: 1.7;
    color: var(--text);
  }
  .dock {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: var(--z-nav);
    background: var(--surface);
    border-top: 1px solid var(--border);
    box-shadow: var(--elev-3);
  }
  .sessctl {
    max-width: 760px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-2) var(--sp-6) 0;
  }
  .sessctl .t {
    flex: 1;
    min-width: 0;
  }
  .sessctl .t span {
    display: block;
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .in {
    max-width: 760px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: var(--sp-5);
    padding: var(--sp-4) var(--sp-6);
  }
  .ring {
    position: relative;
    flex: none;
    display: grid;
    place-items: center;
    width: 72px;
    height: 72px;
    margin-left: 6px;
    border: 0;
    border-radius: 50%;
    background: var(--record);
    color: #fff;
    cursor: pointer;
    box-shadow: var(--elev-2);
    transition:
      transform var(--dur-instant) var(--ease-standard),
      box-shadow var(--dur-fast) var(--ease-standard);
  }
  .ring:hover {
    box-shadow: var(--elev-3);
  }
  .ring:active {
    transform: scale(0.98);
  }
  .ring .prog {
    position: absolute;
    inset: -6px;
    transform: rotate(-90deg);
  }
  .arc {
    transition: stroke-dashoffset 250ms var(--ease-linear);
  }
  .time {
    display: flex;
    flex-direction: column;
    min-width: 7.5rem;
  }
  .timer {
    font-family: var(--font-display);
    font-size: var(--fs-xl);
    font-weight: var(--fw-semibold);
    font-variant-numeric: tabular-nums;
  }
  .xs {
    font-size: var(--fs-xs);
    color: var(--text-muted);
    white-space: nowrap;
  }
  .lv {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }
  .scale {
    display: grid;
    grid-template-columns: 52% 1fr;
    column-gap: var(--sp-2);
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .zone.good {
    color: var(--ok);
    font-weight: var(--fw-semibold);
  }
  .zone.loud,
  .zone.bit-loud {
    color: var(--warn);
    font-weight: var(--fw-semibold);
  }
  @media (max-width: 639px) {
    .ptile {
      padding: var(--sp-2) 4px;
    }
    .ptile[aria-checked='true'] {
      padding: calc(var(--sp-2) - 1px) 3px;
    }
    .ptile .nm {
      font-size: var(--fs-xs);
    }
    .passage {
      font-size: 1.2rem;
    }
    .desk {
      display: none;
    }
    .sessctl {
      padding: var(--sp-2) var(--sp-4) 0;
    }
    .in {
      gap: var(--sp-3);
      padding: var(--sp-3) var(--sp-4);
    }
    .time {
      min-width: 0;
    }
  }
</style>
