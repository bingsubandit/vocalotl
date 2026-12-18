<script lang="ts">
  // Live pitch (design: docs/design/mockups/practice-live.html). The microphone is read as it comes: nothing is recorded or
  // saved, and the page makes no request. Resonance is not measured live (owner, 2026-12-17).
  import { onDestroy, onMount } from 'svelte';
  import Mic from '@lucide/svelte/icons/mic';
  import Square from '@lucide/svelte/icons/square';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Target from '@lucide/svelte/icons/target';
  import PracticeShell from './PracticeShell.svelte';
  import PitchNow from './PitchNow.svelte';
  import PitchTrace from './PitchTrace.svelte';
  import AimControl from './AimControl.svelte';
  import Button from '../design/Button.svelte';
  import { PracticeMic } from '../lib/practicemic.svelte';
  import { dropWorker, LiveSession, warmUp } from '../lib/liveclient';
  import { HOP_S, reading } from '../lib/livepitch';
  import { complete, type Range } from '../lib/practice';
  import { liveRange, startAndLatest } from '../lib/goal';
  import { goalState } from '../lib/goalStore.svelte';
  import { listSessions } from '../lib/storage';
  import { media } from '../lib/media.svelte';

  const pm = new PracticeMic();
  let session = null as LiveSession | null;
  let listening = $state(false);
  let starting = $state(false);
  let tick = $state(0);
  let t0 = 0;
  let heardS = $state(0);
  let timer: ReturnType<typeof setInterval> | undefined;
  let range = $state<Range>({ aim: 'explore', lo: null, hi: null });
  let seed = $state<number | null>(null);
  let fromTarget = $state(false);

  onMount(() => {
    warmUp();
    // The start of the range: the pitch part of your goal if it has one (a target, or Raise, Lower, Keep from your start session),
    // else Explore. The last check-in only suggests a number.
    const g = goalState.goal;
    const t = liveRange(g, null);
    if (t) {
      range = t;
      fromTarget = true;
    }
    void listSessions().then(
      (all) => {
        const r = liveRange(g, startAndLatest(g, all).base);
        if (r && !fromTarget) {
          range = r;
          fromTarget = true;
        }
        const last = all[0];
        const f = last?.result?.cues.f0MedianHz;
        if (f && Number.isFinite(f)) seed = Math.round(f);
      },
      () => {},
    );
  });
  onDestroy(() => {
    stop();
    dropWorker();
  });

  async function start() {
    if (starting || listening) return;
    starting = true;
    const mic = await pm.open();
    if (!mic) {
      starting = false;
      return;
    }
    session = new LiveSession(mic, () => tick++);
    await session.start();
    t0 = performance.now();
    heardS = 0;
    listening = true;
    starting = false;
    timer = setInterval(() => {
      heardS = (performance.now() - t0) / 1000;
      tick++;
    }, 200);
  }
  function stop() {
    clearInterval(timer);
    session?.stop();
    session = null;
    pm.close();
    listening = false;
    starting = false;
  }
  function leave() {
    stop();
    location.hash = '#/practice';
  }
  async function pick(id: string) {
    pm.id = id;
    if (listening) {
      stop();
      await start();
    }
  }
  const frames = $derived.by(() => {
    void tick;
    return session ? session.frames.slice(-1100) : [];
  });
  const r = $derived(reading(frames));
  const newest = $derived(frames.length ? frames[frames.length - 1].i : 0);
  const from = $derived(Math.max(0, newest - Math.round(10 / HOP_S) + 1));
  const aimText = $derived(
    range.aim === 'explore' ? 'Explore: no range' : range.aim === 'raise' ? 'Aim: Raise' : range.aim === 'lower' ? 'Aim: Lower' : 'Aim: Keep in range',
  );
</script>

<PracticeShell
  title="Live pitch"
  onclose={leave}
  mic={pm.label}
  mics={pm.mics}
  micId={pm.id}
  micLocked={listening}
  onmic={(id) => void pick(id)}
  onmics={() => void pm.refresh()}
>
  {#if pm.error}
    <p class="notice" role="alert" data-testid="error">{pm.error}</p>
  {/if}
  <PitchNow {r} {range} {listening} {heardS} />
  <section class="card" aria-labelledby="tr">
    <div class="card-head">
      <span class="ico"><AudioLines size={18} aria-hidden="true" /></span>
      <h2 id="tr">Last 10 seconds</h2>
      <span class="spacer"></span>
      <span class="xs muted">{aimText}</span>
    </div>
    <PitchTrace {frames} {from} {range} current={listening} narrow={media.compact} label="Pitch over the last 10 seconds" />
  </section>
  <section class="card" aria-labelledby="ra">
    <div class="card-head">
      <span class="ico"><Target size={18} aria-hidden="true" /></span>
      <h2 id="ra">Your range</h2>
    </div>
    <AimControl bind:range {seed} />
    {#if range.aim !== 'explore' && !complete(range)}<p class="small" role="status"><b>Set the numbers.</b></p>{/if}
  </section>
  {#snippet dock()}
    <div class="dockl">
      <span class="muted"><Mic size={22} aria-hidden="true" /></span>
      <div>
        <b data-testid="live-state">{listening ? 'Listening' : starting ? 'Starting' : 'Ready'}</b>
        <div class="xs muted">Not saved</div>
      </div>
    </div>
    {#if listening}
      <button type="button" class="btn secondary lg stop" onclick={stop} data-testid="live-stop"><Square size={18} aria-hidden="true" />Stop</button>
    {:else}
      <Button variant="primary" size="lg" icon={Mic} onclick={() => void start()} disabled={starting} data-testid="live-start">Start listening</Button>
    {/if}
  {/snippet}
</PracticeShell>

<style>
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    margin-bottom: var(--sp-3);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
  }
  .ico {
    display: grid;
    place-items: center;
    color: var(--text-muted);
  }
  .spacer {
    flex: 1;
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .dockl {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
    flex: 1;
    min-width: 0;
  }
  .stop {
    border: 2px solid var(--text);
  }
  .notice {
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-md);
    background: var(--warn-soft);
  }
  p {
    margin: var(--sp-2) 0 0;
  }
</style>
