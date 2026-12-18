<script lang="ts">
  // What to aim for with pitch, for this practice only (design: docs/design/mockups/practice-live.html, "Your range for this
  // practice"): Raise, Lower, Keep or Explore, and the numbers each needs. Nothing here is stored.
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Waves from '@lucide/svelte/icons/waves';
  import ArrowUp from '@lucide/svelte/icons/arrow-up';
  import ArrowDown from '@lucide/svelte/icons/arrow-down';
  import Equal from '@lucide/svelte/icons/equal';
  import Compass from '@lucide/svelte/icons/compass';
  import { AIM_LABEL, noteOf, PITCH_MAX, PITCH_MIN, type Aim, type Range } from '../lib/practice';
  let {
    range = $bindable(),
    seed = null,
    aims = ['raise', 'lower', 'keep', 'explore'],
    id = 'aim',
    disabled = false,
    kind = 'pitch',
  }: {
    /** pitch: with numbers. resonance: the choice only (resonance is not measured in a drill; the choice picks what to listen for). */
    kind?: 'pitch' | 'resonance';
    range: Range;
    /** A pitch to start a new line from (your last check-in), or null. */
    seed?: number | null;
    aims?: Aim[];
    id?: string;
    disabled?: boolean;
  } = $props();
  const ICON = { raise: ArrowUp, lower: ArrowDown, keep: Equal, explore: Compass } as const;
  const HELP: Record<Aim, string> = {
    raise: 'Stay above a line.',
    lower: 'Stay below a line.',
    keep: 'Stay in a range.',
    explore: 'No range.',
  };

  const RES_HELP: Record<Aim, string> = {
    raise: 'Brighter, by ear.',
    lower: 'Darker, by ear.',
    keep: 'As now, by ear.',
    explore: 'Listen for what changes.',
  };
  function pick(a: Aim) {
    if (a === range.aim) return;
    const s = seed ?? range.lo ?? range.hi;
    if (a === 'raise') range = { aim: a, lo: range.lo ?? s, hi: null };
    else if (a === 'lower') range = { aim: a, lo: null, hi: range.hi ?? s };
    else if (a === 'keep') {
      const lo = range.lo ?? (s ? Math.round(s * 0.97) : null);
      const hi = range.hi ?? (s ? Math.round(s * 1.03) : null);
      range = { aim: a, lo, hi };
    } else range = { aim: a, lo: null, hi: null };
  }
  function key(e: KeyboardEvent) {
    const i = aims.indexOf(range.aim);
    const step = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = aims[(i + step + aims.length) % aims.length];
    pick(next);
    document.getElementById(`${id}-${next}`)?.focus();
  }
  const num = (e: Event) => {
    const v = (e.currentTarget as HTMLInputElement).value.trim();
    const n = Number(v.replace(',', '.'));
    return v && Number.isFinite(n) && n > 0 ? n : null;
  };
  const clamp = (n: number) => Math.min(PITCH_MAX, Math.max(PITCH_MIN, n));
  const pct = (v: number) => ((clamp(v) - PITCH_MIN) / (PITCH_MAX - PITCH_MIN)) * 100;
  const lo = $derived(range.lo ?? seed ?? 180);
  const hi = $derived(range.hi ?? (seed ? Math.round(seed * 1.06) : 200));
</script>

<div class="aimrow">
  <div class="nm"><span class="ic">{#if kind === 'pitch'}<AudioLines size={18} aria-hidden="true" />{:else}<Waves size={18} aria-hidden="true" />{/if}</span>{kind === 'pitch' ? 'Pitch' : 'Resonance'}</div>
  <div class="ctl">
    {#if aims.length > 1}
      <div class="obj" role="radiogroup" aria-label="{kind === 'pitch' ? 'Pitch' : 'Resonance'}: what to aim for" tabindex="-1" onkeydown={key}>
        {#each aims as a (a)}
          {@const Ic = ICON[a]}
          <button
            type="button"
            role="radio"
            id="{id}-{a}"
            aria-checked={range.aim === a}
            tabindex={range.aim === a ? 0 : -1}
            {disabled}
            onclick={() => pick(a)}
            data-testid="{id}-{a}"><Ic size={14} aria-hidden="true" />{AIM_LABEL[a]}</button
          >
        {/each}
      </div>
    {/if}
    {#if kind === 'resonance'}
      <div class="small muted">{RES_HELP[range.aim]}</div>
    {:else if range.aim === 'keep'}
      <div class="slider2" role="group" aria-label="Pitch range">
        <div class="t"></div>
        <div class="f" style="left:{pct(Math.min(lo, hi))}%;width:{Math.max(0, pct(Math.max(lo, hi)) - pct(Math.min(lo, hi)))}%"></div>
        <input
          type="range"
          min={PITCH_MIN}
          max={PITCH_MAX}
          step="1"
          value={lo}
          aria-label="Lower end of the range"
          aria-valuetext="{lo} Hz"
          {disabled}
          oninput={(e) => (range = { ...range, lo: Math.min(Number(e.currentTarget.value), (range.hi ?? hi) - 1) })}
        />
        <input
          type="range"
          min={PITCH_MIN}
          max={PITCH_MAX}
          step="1"
          value={hi}
          aria-label="Upper end of the range"
          aria-valuetext="{hi} Hz"
          {disabled}
          oninput={(e) => (range = { ...range, hi: Math.max(Number(e.currentTarget.value), (range.lo ?? lo) + 1) })}
        />
      </div>
      <div class="rangeline">
        <label class="muted" for="{id}-lo">From</label>
        <span class="numin"><input id="{id}-lo" type="number" inputmode="decimal" min={PITCH_MIN} max={PITCH_MAX} value={range.lo ?? ''} {disabled} oninput={(e) => (range = { ...range, lo: num(e) })} /><span class="u">Hz</span></span>
        <label class="muted" for="{id}-hi">to</label>
        <span class="numin"><input id="{id}-hi" type="number" inputmode="decimal" min={PITCH_MIN} max={PITCH_MAX} value={range.hi ?? ''} {disabled} oninput={(e) => (range = { ...range, hi: num(e) })} /><span class="u">Hz</span></span>
        {#if range.lo && range.hi && range.hi > range.lo}
          <span class="muted">{noteOf(range.lo)}–{noteOf(range.hi)}</span>
        {:else}
          <span class="muted" role="status">Upper must be higher.</span>
        {/if}
      </div>
    {:else if range.aim === 'raise' || range.aim === 'lower'}
      {@const isRaise = range.aim === 'raise'}
      <div class="rangeline">
        <label class="muted" for="{id}-one">{isRaise ? 'Aim above' : 'Aim below'}</label>
        <span class="numin"><input id="{id}-one" type="number" inputmode="decimal" min={PITCH_MIN} max={PITCH_MAX} value={(isRaise ? range.lo : range.hi) ?? ''} {disabled} oninput={(e) => (range = isRaise ? { aim: 'raise', lo: num(e), hi: null } : { aim: 'lower', lo: null, hi: num(e) })} /><span class="u">Hz</span></span>
        <span class="muted">
          {#if (isRaise ? range.lo : range.hi) === null}Type a pitch.{:else if seed}Last check-in: {Math.round(seed)} Hz{/if}
        </span>
      </div>
    {:else}
      <div class="small muted">{HELP.explore}</div>
    {/if}
  </div>
</div>

<style>
  .aimrow {
    display: grid;
    grid-template-columns: 140px minmax(0, 1fr);
    gap: var(--sp-3) var(--sp-5);
    align-items: center;
    padding: var(--sp-3) 0;
  }
  .nm {
    display: flex;
    gap: var(--sp-3);
    align-items: center;
    font-weight: var(--fw-semibold);
  }
  .ic {
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    border-radius: var(--r-sm);
    background: var(--surface-2);
    color: var(--text-muted);
  }
  .ctl {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    min-width: 0;
  }
  @media (max-width: 639px) {
    .aimrow {
      grid-template-columns: 1fr;
    }
  }
  .obj {
    display: inline-flex;
    align-self: flex-start;
    flex-wrap: wrap;
    gap: 2px;
    padding: 3px;
    border-radius: var(--r-full);
    background: var(--surface-2);
  }
  .obj button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 40px;
    padding: 0 var(--sp-3);
    border: 0;
    border-radius: var(--r-full);
    background: transparent;
    color: var(--text-muted);
    font: inherit;
    font-weight: var(--fw-semibold);
    cursor: pointer;
  }
  .obj button[aria-checked='true'] {
    background: var(--surface);
    color: var(--text);
    box-shadow: var(--elev-1);
  }
  .obj button:disabled {
    cursor: default;
    opacity: 0.6;
  }
  .rangeline {
    display: flex;
    gap: var(--sp-2);
    align-items: center;
    flex-wrap: wrap;
    font-size: var(--fs-sm);
  }
  .numin {
    display: inline-flex;
    align-items: baseline;
    gap: 4px;
    min-height: 44px;
    padding: 0 var(--sp-3);
    border: 1px solid var(--border-strong);
    border-radius: var(--r-sm);
    background: var(--surface);
  }
  .numin:focus-within {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .numin input {
    width: 4.5ch;
    border: 0;
    background: transparent;
    font: inherit;
    font-size: var(--fs-md);
    font-variant-numeric: tabular-nums;
    color: var(--text);
    text-align: right;
    padding: 0;
    outline: none;
    -moz-appearance: textfield;
    appearance: textfield;
  }
  .u {
    color: var(--text-muted);
  }
  .slider2 {
    position: relative;
    height: 36px;
    margin: var(--sp-1) 10px;
  }
  .slider2 .t {
    position: absolute;
    left: 0;
    right: 0;
    top: 16px;
    height: 4px;
    border-radius: 2px;
    background: var(--surface-3);
  }
  .slider2 .f {
    position: absolute;
    top: 16px;
    height: 4px;
    border-radius: 2px;
    background: var(--accent);
  }
  .slider2 input[type='range'] {
    position: absolute;
    left: -10px;
    width: calc(100% + 20px);
    top: 0;
    height: 36px;
    margin: 0;
    background: none;
    pointer-events: none;
    -webkit-appearance: none;
    appearance: none;
  }
  .slider2 input[type='range']::-webkit-slider-runnable-track {
    background: transparent;
  }
  .slider2 input[type='range']::-moz-range-track {
    background: transparent;
  }
  .slider2 input[type='range']::-webkit-slider-thumb {
    -webkit-appearance: none;
    pointer-events: auto;
    width: 24px;
    height: 24px;
    margin-top: 6px;
    border-radius: 50%;
    background: var(--surface);
    border: 2px solid var(--accent);
    box-shadow: var(--elev-1);
    cursor: grab;
  }
  .slider2 input[type='range']::-moz-range-thumb {
    pointer-events: auto;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: var(--surface);
    border: 2px solid var(--accent);
    cursor: grab;
  }
  .slider2 input[type='range']:focus-visible::-webkit-slider-thumb {
    outline: 3px solid var(--accent-soft);
    box-shadow: 0 0 0 2px var(--accent);
  }
</style>
