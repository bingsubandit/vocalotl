<script lang="ts">
  import { onDestroy } from 'svelte';
  import ClipButton from './ClipButton.svelte';
  import { localPlayer, type LocalPlayer } from '../lib/localplayer.svelte';
  import { isRemoteAudio, loadAudio } from '../lib/storage';
  import { peaks } from '../lib/pcm';

  // Your own recording as a waveform: precomputed peaks (scaled to the loudest part), a playhead that follows the
  // audio, and a slider you can drag, tap or step with the arrow keys; the shared play ring starts and stops it.
  let {
    id,
    source = localPlayer,
    bins = 120,
    where,
  }: {
    id: string;
    source?: LocalPlayer;
    bins?: number;
    /** Where the copy being played lives, shown after the time ("temporary copy", "from this browser"). */
    where?: string;
  } = $props();

  let pk = $state<number[] | null>(null);
  let dur = $state(0);
  let missing = $state(false);
  // The recording lives in the cloud: "Loading from Google Drive" while it is fetched, a sign-in hint if it cannot be.
  let remote = $state(false);
  let signInNeeded = $state(false);
  let pos = $state(0);
  let raf = 0;
  let dragging = false;
  let box: HTMLDivElement | undefined = $state();

  $effect(() => {
    const want = id;
    pk = null;
    missing = false;
    remote = false;
    signInNeeded = false;
    void isRemoteAudio(want).then((v) => {
      if (want === id) remote = v;
    });
    void loadAudio(want).then(
      (r) => {
        if (want !== id) return;
        remote = false;
        if (!r) missing = true;
        else {
          pk = peaks(r.pcm, bins);
          dur = r.pcm.length / r.rate;
        }
      },
      (e: unknown) => {
        if (want !== id) return;
        remote = false;
        if ((e as { kind?: string })?.kind === 'auth') signInNeeded = true;
        else missing = true;
      },
    );
  });
  const on = $derived(source.active(id));
  function frame() {
    if (source.active(id)) {
      pos = source.progress();
      raf = requestAnimationFrame(frame);
    } else {
      pos = 0;
      raf = 0;
    }
  }
  $effect(() => {
    if (on && !raf) raf = requestAnimationFrame(frame);
  });
  onDestroy(() => {
    cancelAnimationFrame(raf);
    if (source.current === id) source.stop();
  });

  const fmt = (s: number) =>
    `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  function seekTo(clientX: number) {
    if (!box) return;
    const r = box.getBoundingClientRect();
    const f = Math.min(1, Math.max(0, (clientX - r.left) / r.width));
    pos = f;
    source.seek(id, f);
  }
  function down(e: PointerEvent) {
    dragging = true;
    box?.setPointerCapture?.(e.pointerId);
    seekTo(e.clientX);
  }
  function move(e: PointerEvent) {
    if (dragging) seekTo(e.clientX);
  }
  function up() {
    dragging = false;
  }
  function key(e: KeyboardEvent) {
    const step = dur > 0 ? 2 / dur : 0.05;
    let f: number | null = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowUp') f = pos + step;
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') f = pos - step;
    else if (e.key === 'Home') f = 0;
    else if (e.key === 'End') f = 0.999;
    if (f === null) return;
    e.preventDefault();
    pos = Math.min(1, Math.max(0, f));
    source.seek(id, pos);
  }
  const W = 480;
  const H = 56;
  const bw = $derived(W / bins);
</script>

{#if pk}
  <div class="wave card" data-testid="waveform">
    <ClipButton clip={id} what="your recording" {source} />
    <div class="track">
      <div
        class="scrub"
        bind:this={box}
        role="slider"
        tabindex="0"
        aria-label="Position in your recording"
        aria-valuemin="0"
        aria-valuemax={Math.round(dur)}
        aria-valuenow={Math.round(pos * dur)}
        aria-valuetext="{fmt(pos * dur)} of {fmt(dur)}"
        data-pos={pos.toFixed(3)}
        onpointerdown={down}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={up}
        onkeydown={key}
      >
        <svg
          viewBox="0 0 {W} {H}"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {#each pk as p, i (i)}
            <rect
              class:played={(i + 0.5) / bins <= pos}
              x={i * bw + bw * 0.18}
              width={bw * 0.64}
              y={H / 2 - Math.max(2, p * (H / 2 - 2))}
              height={Math.max(4, p * (H - 4))}
              rx={bw * 0.3}
            />
          {/each}
        </svg>
        <span class="head" style:left="{pos * 100}%" aria-hidden="true"></span>
      </div>
    </div>
    <span class="num small muted times" data-testid="wave-time"
      >{fmt(pos * dur)} / {fmt(dur)}
      {#if where}
        <span class="where"> · {where}</span>
      {/if}
    </span>
  </div>
{:else if remote}
  <p class="small muted" role="status" data-testid="audio-loading">
    Loading from Google Drive…
  </p>
{:else if signInNeeded}
  <p class="small muted" data-testid="audio-signin">
    Sign in with Google in <a href="#/settings">Settings</a> to play this recording.
  </p>
{:else if missing}
  <p class="small muted" data-testid="no-recording">
    There is no saved recording for this session.
  </p>
{/if}

<style>
  .wave {
    display: flex;
    align-items: center;
    gap: var(--space-3);
  }
  .track {
    flex: 1;
    min-width: 0;
  }
  .scrub {
    position: relative;
    height: 56px;
    border-radius: var(--radius-md);
    cursor: pointer;
    touch-action: none;
  }
  .scrub:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
  svg {
    display: block;
    width: 100%;
    height: 100%;
  }
  rect {
    fill: var(--border-strong);
    transition: fill var(--dur-1) var(--ease);
  }
  .scrub:hover rect:not(.played) {
    fill: var(--text-muted);
  }
  rect.played {
    fill: var(--accent);
  }
  .head {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 2px;
    margin-left: -1px;
    background: var(--text);
    border-radius: 1px;
    pointer-events: none;
  }
  .wave :global(.ring) {
    width: 56px;
    height: 56px;
  }
  .times {
    flex: none;
    white-space: nowrap;
  }
  .wave {
    padding: var(--sp-4) var(--sp-5);
    gap: var(--sp-4);
  }
  @media (max-width: 639px) {
    .wave {
      padding: var(--sp-3);
      gap: var(--sp-3);
    }
  }
</style>
