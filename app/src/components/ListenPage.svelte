<script lang="ts">
  // Blinded listening audit (`#/listen`, internal research tool, not in the navigation; data/validation/listening/README.md).
  // One voice at a time, seven answers from masculine to feminine plus two special ones. No label, speaker or corpus is known to the page.
  // Progress is kept in IndexedDB, so a sitting can stop and resume; Export writes the ratings as JSON.
  import { onDestroy, onMount } from 'svelte';
  import Play from '@lucide/svelte/icons/play';
  import Pause from '@lucide/svelte/icons/pause';
  import Download from '@lucide/svelte/icons/download';
  import Undo2 from '@lucide/svelte/icons/undo-2';
  import Button from '../design/Button.svelte';
  import Card from '../design/Card.svelte';
  import Switch from '../design/Switch.svelte';
  import { chooseFormat } from '../lib/player.svelte';
  import {
    exportJson,
    loadStored,
    newSeed,
    nextIndex,
    order,
    saveStored,
    SCALE,
    type Item,
    type Rating,
    type Stored,
  } from '../lib/listen';

  const BASE = import.meta.env.BASE_URL;
  const SECONDS_PER_ITEM = 13; // a 10 s clip, the rating and the pause between

  let items = $state<Item[]>([]);
  let loaded = $state(false);
  let error = $state('');
  let stored = $state<Stored | null>(null);
  let mode = $state<'start' | 'rating' | 'done'>('start');
  let ord = $state<Item[]>([]);
  let idx = $state(0);
  let autoReplay = $state(true);
  let playing = $state(false);
  let audio: HTMLAudioElement | null = null;
  let format: 'webm' | 'm4a' = 'webm';
  let retried = false;

  const done = $derived(stored ? Object.keys(stored.ratings).length : 0);
  const current = $derived(mode === 'rating' ? ord[idx] : undefined);
  const minutesLeft = $derived(
    Math.max(1, Math.round(((items.length - done) * SECONDS_PER_ITEM) / 60)),
  );

  onMount(async () => {
    try {
      const r = await fetch(`${BASE}listening/listening.json`);
      if (!r.ok) throw new Error('missing');
      items = ((await r.json()) as { items: Item[] }).items;
      stored = await loadStored();
      if (stored && !items.some((i) => i.id in stored!.ratings)) stored = null;
    } catch {
      error = 'The voice clips are not available on this site yet.';
    }
    loaded = true;
  });
  onDestroy(() => stop());

  function element() {
    if (audio) return audio;
    const a = new Audio();
    a.preload = 'auto';
    format = chooseFormat(a).dir;
    a.addEventListener('playing', () => (playing = true));
    a.addEventListener('pause', () => (playing = false));
    a.addEventListener('ended', () => {
      playing = false;
      if (autoReplay && current) void play();
    });
    a.addEventListener('error', () => {
      if (!current) return;
      if (!retried && format === 'webm') {
        retried = true;
        format = 'm4a';
        load();
        void play();
      } else error = 'This clip could not be played.';
    });
    audio = a;
    return a;
  }
  function load() {
    if (!current) return;
    element().src = `${BASE}listening/${format}/${current.audio}.${format}`;
  }
  function stop() {
    audio?.pause();
  }
  async function play() {
    try {
      const a = element();
      a.currentTime = 0;
      await a.play();
    } catch {
      /* the browser blocked autoplay: the Play button starts it */
    }
  }

  async function begin() {
    if (!stored)
      stored = {
        seed: newSeed(),
        startedAt: new Date().toISOString(),
        ratings: {},
      };
    await saveStored(stored);
    ord = order(items, stored.seed);
    idx = nextIndex(ord, stored);
    show();
  }
  function show() {
    if (idx >= ord.length) {
      mode = 'done';
      stop();
      return;
    }
    mode = 'rating';
    load();
    void play();
  }
  async function rate(r: Rating) {
    if (!current || !stored || mode !== 'rating') return;
    stored.ratings[current.id] = { rating: r, at: new Date().toISOString() };
    await saveStored(stored);
    idx += 1;
    show();
  }
  async function undo() {
    if (!stored || idx === 0) return;
    const prev = ord[idx - 1];
    delete stored.ratings[prev.id];
    await saveStored(stored);
    idx -= 1;
    mode = 'rating';
    show();
  }
  function pause() {
    stop();
    mode = 'start';
  }
  function exportRatings() {
    if (!stored) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(
      new Blob([exportJson(stored, items.length)], {
        type: 'application/json',
      }),
    );
    a.download = `vocalotl-listening-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  function onkey(e: KeyboardEvent) {
    if (mode !== 'rating' || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key >= '1' && e.key <= '7') void rate(SCALE[Number(e.key) - 1].value);
    else if (e.key === '8') void rate('unsure');
    else if (e.key === '9') void rate('multi');
    else if (e.key === 'r' || e.key === 'R') void play();
    else return;
    e.preventDefault();
  }
</script>

<svelte:window onkeydown={onkey} />

<section class="listen" aria-labelledby="lt">
  <h1 id="lt">Listening audit</h1>

  {#if !loaded}
    <p role="status">Loading</p>
  {:else if error && mode !== 'rating'}
    <p class="notice" role="alert">{error}</p>
  {:else if mode === 'start'}
    <Card>
      <div class="body">
        <p>
          You will hear {items.length} short voices, one at a time. For each
          one, rate how masculine or feminine it sounds to you. Use headphones
          in a quiet room. It takes about {minutesLeft} minutes
          {done ? 'more' : 'in all'}. You can pause at any time. Your answers
          are saved only in this browser.
        </p>
        <p class="num" data-testid="progress-text">
          {done} of {items.length} rated
        </p>
        <div class="row">
          <Button variant="primary" icon={Play} onclick={begin}
            >{done ? 'Continue' : 'Start'}</Button
          >
          {#if done}
            <Button variant="secondary" icon={Download} onclick={exportRatings}
              >Export ratings</Button
            >
          {/if}
        </div>
      </div>
    </Card>
  {:else if mode === 'rating' && current}
    <Card>
      <div class="body">
        <div class="head">
          <span class="num" data-testid="progress-text"
            >{idx + 1} of {items.length}</span
          >
          <div
            class="bar"
            role="progressbar"
            aria-label="Progress"
            aria-valuemin={0}
            aria-valuemax={items.length}
            aria-valuenow={done}
          >
            <span style:width="{(100 * done) / items.length}%"></span>
          </div>
        </div>
        <div class="row">
          <Button
            variant="secondary"
            icon={playing ? Pause : Play}
            onclick={() => (playing ? stop() : void play())}
            data-testid="play"
            >{playing ? 'Pause clip' : 'Play'}</Button
          >
          <Switch bind:checked={autoReplay} label="Replay automatically" />
        </div>
        {#if error}
          <p class="notice" role="alert">{error}</p>
        {/if}
        <div
          class="scale"
          role="group"
          aria-label="How masculine or feminine does this voice sound?"
        >
          {#each SCALE as s, i (s.value)}
            <Button
              variant="secondary"
              onclick={() => void rate(s.value)}
              data-testid="rate-{s.value}"
              aria-keyshortcuts={String(i + 1)}
            >
              <span class="key num">{i + 1}</span>{s.label}
            </Button>
          {/each}
        </div>
        <div class="row">
          <Button
            variant="ghost"
            onclick={() => void rate('unsure')}
            data-testid="rate-unsure"
            aria-keyshortcuts="8"
            ><span class="key num">8</span>Can't tell (too noisy)</Button
          >
          <Button
            variant="ghost"
            onclick={() => void rate('multi')}
            data-testid="rate-multi"
            aria-keyshortcuts="9"
            ><span class="key num">9</span>More than one voice</Button
          >
        </div>
        <div class="row">
          <Button
            variant="ghost"
            icon={Undo2}
            onclick={undo}
            disabled={idx === 0}
            >Undo last rating</Button
          >
          <Button
            variant="ghost"
            icon={Pause}
            onclick={pause}
            data-testid="pause"
            >Pause</Button
          >
        </div>
        <p class="hint">
          Keyboard: 1 to 7 to rate, 8 for can't tell, 9 for more than one voice,
          R to play again.
        </p>
      </div>
    </Card>
  {:else if mode === 'done'}
    <Card>
      <div class="body">
        <p data-testid="progress-text">
          All {items.length} voices are rated. Thank you.
        </p>
        <div class="row">
          <Button variant="primary" icon={Download} onclick={exportRatings}
            >Export ratings</Button
          >
          <Button variant="ghost" icon={Undo2} onclick={undo}
            >Undo last rating</Button
          >
        </div>
      </div>
    </Card>
  {/if}
</section>

<style>
  .listen {
    max-width: 46rem;
    width: 100%;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  h1 {
    margin: 0;
    font-size: var(--fs-2xl);
  }
  .body {
    padding: var(--sp-5);
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  .body p {
    margin: 0;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--sp-3);
  }
  .head {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
  }
  .bar {
    flex: 1;
    height: 8px;
    border-radius: 4px;
    background: var(--surface-2);
    overflow: hidden;
  }
  .bar span {
    display: block;
    height: 100%;
    background: var(--accent);
  }
  .scale {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
    gap: var(--sp-2);
  }
  .key {
    color: var(--text-muted);
    margin-right: var(--sp-2);
  }
  .hint {
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
</style>
