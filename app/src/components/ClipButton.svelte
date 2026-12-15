<script lang="ts">
  import { onDestroy } from 'svelte';
  import Play from '@lucide/svelte/icons/play';
  import Pause from '@lucide/svelte/icons/pause';
  import { player as shared, type PlaySource } from '../lib/player.svelte';

  // The one play control of the app. A circular button whose SVG ring fills with the playback position
  // (stroke-dashoffset, updated every animation frame while this clip plays), an icon that turns between play and
  // pause, and the seconds left. `clip` is the clip name from the reference table; `what` names the voice for screen
  // readers. One clip plays at a time (the shared player stops the other).
  let {
    clip,
    what,
    source = shared,
    large = false,
  }: {
    clip: string;
    what: string;
    source?: PlaySource;
    /** 56 px ring with the time left under it (the map inspector). */
    large?: boolean;
  } = $props();
  const R = 19;
  const C = 2 * Math.PI * R;
  const on = $derived(source.active(clip));
  const failed = $derived(source.current === clip && source.state === 'error');
  let p = $state(0);
  let left = $state(NaN);
  let raf = 0;
  function frame() {
    if (source.active(clip)) {
      p = source.progress();
      const { t, d } = source.position();
      left = Number.isFinite(d) ? Math.max(0, d - t) : NaN;
      raf = requestAnimationFrame(frame);
    } else {
      p = 0;
      left = NaN;
      raf = 0;
    }
  }
  $effect(() => {
    if (on && !raf) raf = requestAnimationFrame(frame);
  });
  onDestroy(() => cancelAnimationFrame(raf));
  const label = $derived(
    source.current === clip && source.state === 'loading'
      ? 'Loading'
      : Number.isFinite(left)
        ? `${Math.ceil(left)} s left`
        : on
          ? 'Playing'
          : '',
  );
</script>

<span class="clip" class:large>
  <button
    type="button"
    class="ring"
    class:on
    aria-pressed={on}
    data-state={source.current === clip ? source.state : 'idle'}
    data-progress={p.toFixed(3)}
    aria-label="{on ? 'Stop' : 'Play'} voice: {what}"
    onclick={() => source.toggle(clip)}
  >
    <svg viewBox="0 0 44 44" aria-hidden="true">
      <circle class="track" cx="22" cy="22" r={R} />
      <circle
        class="fill"
        cx="22"
        cy="22"
        r={R}
        stroke-dasharray={C}
        stroke-dashoffset={C * (1 - p)}
        transform="rotate(-90 22 22)"
      />
    </svg>
    <span class="icon i-play"><Play size={18} aria-hidden="true" /></span>
    <span class="icon i-pause"><Pause size={18} aria-hidden="true" /></span>
  </button>
  {#if label}
    <span class="num small muted left" aria-hidden="true">{label}</span>
  {/if}
</span>
{#if failed}
  <span class="small warn" role="alert">This clip is not available.</span>
{/if}

<style>
  .clip {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
  }
  .ring {
    position: relative;
    width: var(--touch);
    height: var(--touch);
    padding: 0;
    border: 0;
    border-radius: 50%;
    background: var(--surface-2);
    color: var(--text);
    cursor: pointer;
    flex: none;
    transition:
      background-color var(--dur-1) var(--ease),
      transform var(--dur-1) var(--ease);
  }
  .large {
    flex-direction: column;
    gap: 4px;
  }
  .large .ring {
    width: 56px;
    height: 56px;
  }
  .large .left {
    font-size: var(--fs-xs);
    min-width: 0;
  }
  .ring:hover {
    background: var(--surface-3);
  }
  .ring.on {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .ring:active {
    transform: scale(0.94);
  }
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .track,
  .fill {
    fill: none;
    stroke-width: 3;
  }
  .track {
    stroke: var(--border);
  }
  .fill {
    stroke: var(--accent);
    stroke-linecap: round;
  }
  .icon {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    transition:
      opacity var(--dur-2) var(--ease),
      transform var(--dur-2) var(--ease);
  }
  .i-pause,
  .on .i-play {
    opacity: 0;
    transform: scale(0.5) rotate(-90deg);
  }
  .on .i-pause {
    opacity: 1;
    transform: none;
  }
  .i-play {
    padding-left: 2px;
  }
  .left {
    min-width: 4.5ch;
  }
  .warn {
    color: var(--warn);
  }
</style>
