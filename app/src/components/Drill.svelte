<script lang="ts">
  // A guided drill (design: docs/design/mockups/drill.html): Listen, Try, Replay, then a next step. An attempt is never saved:
  // its audio stays in memory until the drill is left and is released then. Resonance is not measured in a drill: the
  // pitch rule (1 semitone) is measured, the sound is compared by ear with examples (owner, 2026-12-17).
  import { onDestroy, onMount, untrack } from 'svelte';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Waves from '@lucide/svelte/icons/waves';
  import MessageCircleQuestionMark from '@lucide/svelte/icons/message-circle-question-mark';
  import Headphones from '@lucide/svelte/icons/headphones';
  import Lightbulb from '@lucide/svelte/icons/lightbulb';
  import Timer from '@lucide/svelte/icons/timer';
  import Mic from '@lucide/svelte/icons/mic';
  import Square from '@lucide/svelte/icons/square';
  import History from '@lucide/svelte/icons/history';
  import Gauge from '@lucide/svelte/icons/gauge';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import Repeat from '@lucide/svelte/icons/repeat';
  import SkipForward from '@lucide/svelte/icons/skip-forward';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import ListChecks from '@lucide/svelte/icons/list-checks';
  import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal';
  import PracticeShell from './PracticeShell.svelte';
  import PitchNow from './PitchNow.svelte';
  import PitchTrace from './PitchTrace.svelte';
  import AimControl from './AimControl.svelte';
  import ClipButton from './ClipButton.svelte';
  import Button from '../design/Button.svelte';
  import { PracticeMic } from '../lib/practicemic.svelte';
  import { dropWorker, LiveSession, warmUp } from '../lib/liveclient';
  import { HOP_S, reading, type Frame } from '../lib/livepitch';
  import { LocalPlayer } from '../lib/localplayer.svelte';
  import { peaks, toInt16 } from '../lib/pcm';
  import type { AudioRecord } from '../lib/storage';
  import {
    around,
    complete,
    judgeWord,
    mid,
    noteOf,
    pickVoice,
    SENTENCE,
    summarize,
    tokens,
    tone,
    WAYS,
    WORDS,
    type Aim,
    type Range,
    type Voice,
  } from '../lib/practice';
  import { liveRange, startAndLatest } from '../lib/goal';
  import { goalState } from '../lib/goalStore.svelte';
  import { listSessions } from '../lib/storage';
  import type { Reference } from '../lib/reference';
  import type { DrillId } from '../lib/router.svelte';
  import { media } from '../lib/media.svelte';

  let { id, reference }: { id: DrillId; reference: Reference | null } = $props();

  const TITLE: Record<DrillId, string> = {
    pitch: 'Pitch',
    resonance: 'Resonance, pitch held steady',
    both: 'Both, in speech',
  };
  const LINE: Record<DrillId, string> = {
    pitch: 'Hold your pitch in range.',
    resonance: 'Change the sound, keep the pitch.',
    both: 'Read it in your range.',
  };
  /** An attempt stops by itself after this many seconds. */
  const MAX_S = 25;

  type Step = 'listen' | 'try' | 'replay';
  let step = $state<Step>('listen');
  const pm = new PracticeMic();
  let live = null as LiveSession | null;
  let trying = $state(false);
  let starting = $state(false);
  let tick = $state(0);
  let elapsed = $state(0);
  let t0 = 0;
  let timer: ReturnType<typeof setInterval> | undefined;

  // the drill is re-created for each id (`{#key}` in App)
  const id0 = untrack(() => id);
  let range = $state<Range>({ aim: id0 === 'resonance' ? 'keep' : 'explore', lo: null, hi: null });
  let resAim = $state<Range>({ aim: id0 === 'both' ? 'raise' : 'explore', lo: null, hi: null });
  let seed = $state<number | null>(null);
  /** Resonance of your last check-in: "a typical voice" is the one nearest to it. */
  let seedScale = $state<number | null>(null);
  /** Resonance drill: the middle pitch the words are held to (empty: the first word sets it). */
  let middle = $state<number | null>(null);
  let wordIdx = $state(0);

  // The attempt: frames and audio, in memory only.
  let frames = $state<Frame[]>([]);
  const mem = new Map<string, AudioRecord>();
  const local = new LocalPlayer(async (k) => mem.get(k) ?? null);
  let attemptPeaks = $state<number[]>([]);
  let attemptS = $state(0);

  onMount(() => {
    warmUp();
    // the pitch part of your goal: a target, or Raise, Lower, Keep from your start session
    const g = goalState.goal;
    const apply = (t: ReturnType<typeof liveRange>) => {
      if (!t) return;
      if (id !== 'resonance') range = t;
      else if (t.aim === 'keep' && t.lo && t.hi) middle = mid(t.lo, t.hi);
    };
    apply(liveRange(g, null));
    void listSessions().then(
      (all) => {
        if (range.aim === 'explore' && middle === null) apply(liveRange(g, startAndLatest(g, all).base));
        const sc = all[0]?.result?.cues.scale;
        if (sc && Number.isFinite(sc)) seedScale = sc;
        const f = all[0]?.result?.cues.f0MedianHz;
        if (f && Number.isFinite(f)) {
          seed = Math.round(f);
          if (id === 'resonance' && middle === null) middle = seed;
        }
      },
      () => {},
    );
  });
  // Leaving the drill releases everything: the microphone, the worker, the attempt's samples and its playback copies.
  onDestroy(() => {
    clearInterval(timer);
    live?.stop();
    live = null;
    pm.close();
    dropWorker();
    release();
  });
  function release() {
    local.stop();
    for (const k of [...mem.keys()]) local.forget(k);
    mem.clear();
    frames = [];
    attemptPeaks = [];
  }

  // ---- The pitch the examples and the rule use
  const target = $derived.by((): number | null => {
    if (id === 'resonance') return middle;
    if (range.aim === 'keep' && range.lo && range.hi && range.hi > range.lo) return mid(range.lo, range.hi);
    if (range.aim === 'raise' && range.lo) return Math.round(range.lo * 1.03);
    if (range.aim === 'lower' && range.hi) return Math.round(range.hi / 1.03);
    return seed;
  });
  const refMedian = $derived.by(() => {
    if (!reference?.n) return 190;
    const s = [...reference.f0].sort((a, b) => a - b);
    return Math.round(s[s.length >> 1]);
  });
  const examples = $derived.by((): { key: string; title: string; text: string; clip: string; tone?: number; voice?: Voice }[] => {
    const hz = target ?? refMedian;
    const out: { key: string; title: string; text: string; clip: string; tone?: number; voice?: Voice }[] = [];
    const v = (how: 'nearest' | 'brighter' | 'darker' | 'typical', a?: number) => (reference ? pickVoice(reference, hz, how, a) : null);
    const vtxt = (x: Voice) => `Voice, ${Math.round(x.f0)} Hz, resonance ${x.scale.toFixed(2)}`;
    if (id === 'pitch') {
      if (target) out.push({ key: 'tone', title: 'Target', text: `${target} Hz tone`, clip: 'tone', tone: target });
      const x = v('nearest');
      if (x) out.push({ key: x.clip, title: 'Voice', text: `Voice, ${Math.round(x.f0)} Hz`, clip: x.clip, voice: x });
    } else if (id === 'resonance') {
      const a = v('brighter');
      const b = v('darker');
      if (a) out.push({ key: a.clip, title: 'Voice A: brighter', text: vtxt(a), clip: a.clip, voice: a });
      if (b) out.push({ key: b.clip, title: 'Voice B: darker', text: vtxt(b), clip: b.clip, voice: b });
    } else {
      const first = resAim.aim === 'lower' ? v('darker') : resAim.aim === 'keep' ? v('typical', seedScale ?? undefined) : resAim.aim === 'raise' ? v('brighter') : v('brighter');
      const second = resAim.aim === 'lower' || resAim.aim === 'explore' ? v('brighter') : v('darker');
      if (first) out.push({ key: first.clip, title: resAim.aim === 'lower' ? 'Hear a darker voice' : resAim.aim === 'keep' ? 'Hear a typical voice' : 'Hear a brighter voice', text: vtxt(first), clip: first.clip, voice: first });
      if (second && second.clip !== first?.clip)
        out.push({ key: second.clip, title: resAim.aim === 'lower' || resAim.aim === 'explore' ? 'Hear a brighter voice' : 'Hear a darker voice', text: vtxt(second), clip: second.clip, voice: second });
    }
    return out;
  });
  // The generated tone is played from memory like your attempt; it is made when the drill opens a tone example.
  $effect(() => {
    const e = examples.find((x) => x.tone);
    if (e?.tone) {
      untrack(() => local.forget('tone')); // a changed target is a new tone, not the one cached for the old target
      mem.set('tone', { id: 'tone', rate: 16000, pcm: tone(e.tone) });
    }
  });

  // ---- An attempt
  async function startAttempt() {
    if (starting || trying) return;
    starting = true;
    local.stop();
    step = 'try';
    frames = [];
    const mic = await pm.open();
    if (!mic) {
      starting = false;
      step = 'listen';
      return;
    }
    lastRate = mic.rate;
    live = new LiveSession(mic, () => tick++, 60, true);
    await live.start();
    t0 = performance.now();
    elapsed = 0;
    trying = true;
    starting = false;
    timer = setInterval(() => {
      elapsed = (performance.now() - t0) / 1000;
      tick++;
      if (elapsed >= MAX_S || autoDone()) void finish();
    }, 100);
  }
  // The resonance drill ends by itself a second after the third way is done.
  function autoDone(): boolean {
    if (id !== 'resonance' || !live) return false;
    const t = tokens(live.frames);
    const last = t[t.length - 1];
    if (t.length < 3 || last.open) return false;
    const newest = live.frames[live.frames.length - 1]?.i ?? 0;
    return (newest - last.to) * HOP_S >= 1.2;
  }
  async function finish() {
    if (!live) return;
    clearInterval(timer);
    const audio = live.stop();
    frames = live.frames.slice();
    live = null;
    trying = false;
    pm.close();
    const rate = lastRate;
    mem.set('attempt', { id: 'attempt', rate, pcm: toInt16(audio) });
    attemptPeaks = peaks(toInt16(audio), 110);
    attemptS = audio.length / rate;
    step = 'replay';
  }
  let lastRate = 48000;
  function again() {
    release();
    void startAttempt();
  }
  function nextWord() {
    wordIdx += 1;
    release();
    step = 'listen';
  }
  function leave() {
    location.hash = '#/practice';
  }

  // ---- What the screen shows
  const liveFrames = $derived.by(() => {
    void tick;
    return live ? live.frames.slice(-1100) : frames;
  });
  const r = $derived(reading(liveFrames));
  const newest = $derived(liveFrames.length ? liveFrames[liveFrames.length - 1].i : 0);
  const from = $derived(Math.max(0, newest - Math.round(10 / HOP_S) + 1));
  const effRange = $derived<Range>(id === 'resonance' && middle ? { aim: 'keep', lo: around(middle)[0], hi: around(middle)[1] } : range);
  const words = $derived(tokens(liveFrames));
  const curWay = $derived(Math.min(2, words.filter((w) => !w.open).length));
  const sum = $derived(summarize(frames, effRange));
  const judged = $derived.by(() => {
    const all = tokens(frames).slice(0, 3);
    const m = middle ?? (all[0] ? Math.round(all[0].hz) : null);
    return { m, list: m ? all.map((t) => judgeWord(t, m)) : [] };
  });
  const usable = $derived(judged.list.filter((x) => x.usable).length);
  const aside = $derived(judged.list.length - usable);
  const word = $derived(WORDS[Math.min(wordIdx, WORDS.length - 1)]);
  const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

  interface Fact {
    big: string;
    text: string;
  }
  const facts = $derived.by((): Fact[] => {
    if (id === 'resonance')
      return [
        { big: `${usable} of ${judged.list.length}`, text: 'usable' },
        { big: `${aside}`, text: 'set aside' },
        { big: judged.m ? `${judged.m} Hz` : '—', text: 'middle pitch' },
      ];
    const hasRange = effRange.aim !== 'explore' && complete(effRange);
    const f: Fact[] = [
      hasRange
        ? { big: `${sum.inRangeS.toFixed(1)} s`, text: `in range, of ${sum.voicedS.toFixed(1)} s` }
        : { big: `${sum.voicedS.toFixed(1)} s`, text: 'counted voice' },
      { big: `${sum.unsureRuns}`, text: 'unsure, left out' },
    ];
    f.push({ big: sum.medianHz ? `${sum.medianHz} Hz` : '—', text: 'median' });
    return f;
  });
  const next = $derived.by((): { title: string; text: string; label: string; icon: typeof SkipForward; go: () => void } => {
    const toDrill = (d: DrillId) => () => (location.hash = `#/practice/drill/${d}`);
    if (id === 'pitch') {
      const hasRange = effRange.aim !== 'explore' && complete(effRange);
      if (hasRange && sum.inRangeS < 5)
        return { title: 'Hold it longer', text: 'Aim for 5 seconds in range.', label: 'Both, in speech', icon: SkipForward, go: toDrill('both') };
      if (hasRange) return { title: 'Try a sentence', text: 'Held 5 seconds or more.', label: 'Both, in speech', icon: SkipForward, go: toDrill('both') };
      return { title: 'Choose a range', text: 'Raise, Lower or Keep.', label: 'Both, in speech', icon: SkipForward, go: toDrill('both') };
    }
    if (id === 'resonance') {
      const need = judged.list.length < 3 ? 'Not all three heard.' : '';
      if (aside > 0 || judged.list.length < 3) {
        const bad = judged.list.map((x, i) => (x.usable ? '' : WAYS[i].toLowerCase())).filter(Boolean);
        return {
          title: bad.length ? `Redo ${bad[0]} “${word}”` : `Say “${word}” three times`,
          text: `${need} Keep the first pitch.`.trim(),
          label: wordIdx < WORDS.length - 1 ? `Next word: “${WORDS[wordIdx + 1]}”` : 'Pitch drill',
          icon: SkipForward,
          go: wordIdx < WORDS.length - 1 ? nextWord : toDrill('pitch'),
        };
      }
      return wordIdx < WORDS.length - 1
        ? { title: `Next word: “${WORDS[wordIdx + 1]}”`, text: 'Same pitch, all three.', label: `Next word: “${WORDS[wordIdx + 1]}”`, icon: SkipForward, go: nextWord }
        : { title: 'Try a sentence', text: 'Both words held pitch.', label: 'Both, in speech', icon: SkipForward, go: toDrill('both') };
    }
    return { title: 'Make a check-in', text: 'Drills are not saved.', label: 'New recording', icon: Mic, go: () => (location.hash = '#/') };
  });

  // Playback of the attempt: the playhead follows the audio.
  let pos = $state(0);
  let raf = 0;
  function loop() {
    pos = local.active('attempt') ? local.position().t : 0;
    raf = requestAnimationFrame(loop);
  }
  $effect(() => {
    if (step === 'replay') raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  });
  const stepIdx = $derived(step === 'listen' ? 0 : step === 'try' ? 1 : 2);
  const Icon = $derived(id === 'pitch' ? AudioLines : id === 'resonance' ? Waves : MessageCircleQuestionMark);
  const replayFrom = $derived(frames[0]?.i ?? 0);
  const replaySpan = $derived(Math.max(3, (frames.length || 1) * HOP_S));
</script>

<PracticeShell
  steps={['Listen', 'Try', 'Replay']}
  current={stepIdx}
  onclose={leave}
  mic={pm.label}
  mics={pm.mics}
  micId={pm.id}
  micLocked={trying}
  onmic={(m) => (pm.id = m)}
  onmics={() => void pm.refresh()}
>
  {#if pm.error}
    <p class="notice" role="alert" data-testid="error">{pm.error}</p>
  {/if}
  <div class="head">
        <h1 class="title" data-testid="drill-title"><Icon size={22} aria-hidden="true" /> {TITLE[id]}</h1>
    <p class="muted">{LINE[id]}</p>
  </div>

  {#if step === 'listen'}
    <section class="card" aria-labelledby="am">
      <div class="card-head"><span class="ico"><SlidersHorizontal size={18} aria-hidden="true" /></span><h2 id="am">Aim</h2></div>
      {#if id === 'resonance'}
        <div class="aimrow">
          <div class="nm"><span class="ic"><AudioLines size={18} aria-hidden="true" /></span>Pitch</div>
          <div class="ctl">
            <div class="chip">Keep</div>
            <div class="rangeline">
              <label class="muted" for="mid">Middle pitch</label>
              <span class="numin"><input id="mid" type="number" inputmode="decimal" min="80" max="400" value={middle ?? ''} oninput={(e) => { const n = Number(e.currentTarget.value.replace(',', '.')); middle = n > 0 ? n : null; }} data-testid="middle" /><span class="u">Hz</span></span>
              {#if middle}<span class="muted" data-testid="mid-range">±1 semitone: {around(middle)[0]}–{around(middle)[1]} Hz</span>{:else}<span class="muted">Empty: first word sets it</span>{/if}
            </div>
          </div>
        </div>
        <AimControl kind="resonance" bind:range={resAim} aims={['explore']} id="res" />
      {:else}
        <AimControl bind:range {seed} />
        {#if id === 'both'}<AimControl kind="resonance" bind:range={resAim} id="res" />{/if}
      {/if}
    </section>
    <section class="card" aria-labelledby="ls">
      <div class="card-head"><span class="ico"><Headphones size={18} aria-hidden="true" /></span><h2 id="ls">Listen</h2></div>
      {#if examples.length}
        <div class="exs">
          {#each examples as e (e.key)}
            <div class="ex" data-testid="example">
              {#if e.tone}<ClipButton clip="tone" what={e.title} source={local} />{:else}<ClipButton clip={e.clip} what={e.title} />{/if}
              <div class="t"><b>{e.title}</b><span class="small muted">{e.text}</span></div>
            </div>
          {/each}
        </div>
      {:else}
        <p class="muted" data-testid="no-examples">{reference ? 'No example yet.' : 'Loading voices.'}</p>
      {/if}
    </section>
    <section class="card" aria-labelledby="cu">
      <div class="card-head"><span class="ico"><Lightbulb size={18} aria-hidden="true" /></span><h2 id="cu">How</h2></div>
      <ol class="cues">
        {#if id === 'pitch'}
          <li><span class="n">1</span><span>Say “mmm”.</span></li>
          <li><span class="n">2</span><span>Slide into the range.</span></li>
          <li><span class="n">3</span><span>Hold 3 seconds.</span></li>
        {:else if id === 'resonance'}
          <li><span class="n">1</span><span>Say it three ways: neutral, small, large.</span></li>
          <li><span class="n">2</span><span>Keep the pitch.</span></li>
          <li><span class="n">3</span><span>Over 1 semitone off: set aside.</span></li>
        {:else}
          <li><span class="n">1</span><span>Read at your normal pace.</span></li>
          <li><span class="n">2</span><span>Stay in your range.</span></li>
          <li><span class="n">3</span><span>Match the example, by ear.</span></li>
        {/if}
      </ol>
      {#if id === 'resonance'}
        <div class="words" role="list" aria-label="Words, one at a time">
          {#each WORDS as w, i (w)}<span class="word" class:cur={i === wordIdx} role="listitem" aria-current={i === wordIdx ? 'true' : undefined}>{w}</span>{/each}
        </div>
        <div class="xs muted">{WORDS.length} words, one per attempt</div>
        <details class="gloss">
          <summary>Small and large?</summary>
          <p class="small muted">Small: a smaller, lighter-sounding voice. Large: a bigger, darker one.</p>
        </details>
      {/if}
      {#if id === 'both'}<p class="sentence" data-testid="sentence">{SENTENCE}</p>{/if}
    </section>
  {/if}

  {#if step === 'try'}
    <PitchNow {r} range={effRange} listening={trying} heardS={elapsed} />
    {#if id === 'resonance'}
      <section class="card" aria-label="Word">
        <div class="row"><span class="word cur">{word}</span><span class="muted">Neutral, small, large</span></div>
        <div class="tokens">
          {#each WAYS as w, i (w)}
            <div class="tok" class:cur={i === curWay} class:done={i < words.filter((x) => !x.open).length} aria-current={i === curWay ? 'step' : undefined}>
              <b>{w}</b>
              {#if i < words.filter((x) => !x.open).length}<span class="s ok"><CircleCheck size={16} aria-hidden="true" />Done, {Math.round(words[i].hz)} Hz</span>{:else if i === curWay}<span class="s"><AudioLines size={16} aria-hidden="true" />Now</span>{:else}<span class="muted">Next</span>{/if}
            </div>
          {/each}
        </div>
      </section>
    {/if}
    {#if id === 'both'}
      <section class="card" aria-label="Sentence"><p class="sentence">{SENTENCE}</p></section>
    {/if}
    <section class="card" aria-labelledby="tr">
      <div class="card-head"><span class="ico"><AudioLines size={18} aria-hidden="true" /></span><h2 id="tr">Your pitch</h2></div>
      <PitchTrace frames={liveFrames} {from} range={effRange} current={trying} narrow={media.compact} label="Your pitch" />
    </section>
  {/if}

  {#if step === 'replay'}
    <section class="card" aria-labelledby="rp">
      <div class="card-head"><span class="ico"><History size={18} aria-hidden="true" /></span><h2 id="rp">Your attempt</h2></div>
      <div class="row">
        <ClipButton clip="attempt" what="your attempt" source={local} />
        <svg class="wave" viewBox="0 0 {attemptPeaks.length * 6} 48" preserveAspectRatio="none" role="img" aria-label="Waveform of your attempt">
          {#each attemptPeaks as p, i (i)}<rect x={i * 6} y={24 - Math.max(1, p * 22)} width="4" height={Math.max(2, p * 44)} rx="2" fill="var(--accent-data)" opacity={attemptS && pos / attemptS > i / attemptPeaks.length ? 1 : 0.45} />{/each}
        </svg>
        <span class="xs muted timer">{clock(pos)} / {clock(attemptS)}</span>
      </div>
      <PitchTrace frames={frames} from={replayFrom} spanS={replaySpan} range={effRange} playhead={local.active('attempt') ? pos : null} leftLabel="0:00" rightLabel={clock(replaySpan)} narrow={media.compact} label="Your pitch in this attempt" />
    </section>
    {#if id === 'resonance'}
      <section class="card" aria-labelledby="tk">
        <div class="card-head"><span class="ico"><ListChecks size={18} aria-hidden="true" /></span><h2 id="tk">The three “{word}”s</h2></div>
        <div class="tokens">
          {#each WAYS as w, i (w)}
            {@const j = judged.list[i]}
            <div class="tok" class:bad={j && !j.usable} data-testid="word-result">
              <b>{w}</b>
              {#if !j}<span class="s bad"><TriangleAlert size={16} aria-hidden="true" />Not heard</span>
              {:else if j.usable}<span class="s ok"><CircleCheck size={16} aria-hidden="true" />{Math.round(j.hz)} Hz, usable</span>
              {:else}<span class="s bad"><TriangleAlert size={16} aria-hidden="true" />{Math.round(j.hz)} Hz, set aside</span><span class="xs muted">{Math.abs(j.off).toFixed(1)} st {j.off > 0 ? 'above' : 'below'}</span>{/if}
            </div>
          {/each}
        </div>
      </section>
    {/if}
    <section class="card" aria-labelledby="fa">
      <div class="card-head"><span class="ico"><Gauge size={18} aria-hidden="true" /></span><h2 id="fa">What happened</h2></div>
      <div class="facts" data-testid="facts">
        {#each facts as f (f.text)}<div class="fact"><b>{f.big}</b><span>{f.text}</span></div>{/each}
      </div>
      {#if id !== 'pitch'}
        <div class="note" role="note"><Headphones size={18} aria-hidden="true" /><div><b>Compare by ear</b></div></div>
        <div class="exs">
          <div class="ex"><ClipButton clip="attempt" what="your attempt" source={local} /><div class="t"><b>Your attempt</b></div></div>
          {#if examples[0]}<div class="ex"><ClipButton clip={examples[0].clip} what={examples[0].title} /><div class="t"><b>{examples[0].title}</b></div></div>{/if}
        </div>
      {/if}
    </section>
    <section class="card nextcard" aria-labelledby="nx" data-testid="next-step">
      <div class="card-head"><span class="ico"><ArrowRight size={18} aria-hidden="true" /></span><h2 id="nx">Next step</h2></div>
      <b>{next.title}</b>
      <p class="small muted">{next.text}</p>
      <div class="row wrap">
        <Button variant="secondary" icon={Repeat} onclick={again} data-testid="try-again">Try again</Button>
        <Button variant="secondary" icon={next.icon} onclick={next.go} data-testid="next-go">{next.label}</Button>
        <Button variant="ghost" onclick={leave} data-testid="back-to-practice">Back to Practice</Button>
      </div>
    </section>
  {/if}

  {#snippet dock()}
    {#if step === 'listen'}
      <div class="dockl">
        <span class="muted"><Timer size={22} aria-hidden="true" /></span>
        <div><b>Short attempt</b><div class="xs muted">{id === 'pitch' ? 'Hold “mmm-aaah”' : id === 'resonance' ? `Say “${word}” three ways` : 'Read the sentence'} · about 10 s</div></div>
      </div>
      <Button variant="primary" size="lg" icon={Mic} onclick={() => void startAttempt()} disabled={starting || (id !== 'resonance' && range.aim !== 'explore' && !complete(range))} data-testid="start-attempt">Start attempt</Button>
    {:else if step === 'try'}
      <div class="dockl">
        <span class="stopring" aria-hidden="true"><Square size={20} /></span>
        <div>
          <b class="timer" data-testid="timer">{clock(elapsed)} <span class="muted regular">of about 0:10</span></b>
          <div class="xs muted">Not saved</div>
        </div>
      </div>
      <button type="button" class="btn secondary lg stop" onclick={() => void finish()} disabled={!trying} data-testid="stop-attempt"><Square size={18} aria-hidden="true" />Stop</button>
    {/if}
  {/snippet}
</PracticeShell>

<style>
  .head h1.title {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    margin: var(--sp-1) 0 0;
    font-size: var(--fs-2xl);
  }
  .head p {
    margin: var(--sp-1) 0 0;
  }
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
  .xs {
    font-size: var(--fs-xs);
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
  }
  .row.wrap {
    flex-wrap: wrap;
    gap: var(--sp-2);
    margin-top: var(--sp-4);
  }
  .exs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-3);
    margin-top: var(--sp-3);
  }
  @media (max-width: 639px) {
    .exs {
      grid-template-columns: 1fr;
    }
  }
  .ex {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-3);
    border-radius: var(--r-md);
    background: var(--surface-2);
  }
  .ex .t {
    flex: 1;
    min-width: 0;
  }
  .ex .t b {
    display: block;
  }
  .cues {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }
  .cues li {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
  }
  .n {
    flex: none;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
    display: grid;
    place-items: center;
    font-size: var(--fs-xs);
    font-weight: var(--fw-bold);
    margin-top: 1px;
  }
  .gloss {
    margin-top: var(--sp-2);
    font-size: var(--fs-sm);
  }
  .words {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
    margin-top: var(--sp-4);
  }
  .word {
    display: inline-flex;
    align-items: center;
    min-height: 36px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    border: 1px solid var(--border-strong);
    font-weight: var(--fw-semibold);
    background: var(--surface);
  }
  .word.cur {
    background: var(--accent-soft);
    border-color: var(--accent);
  }
  .tokens {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
    margin-top: var(--sp-3);
  }
  .tok {
    flex: 1;
    min-width: 110px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: var(--sp-3);
    border-radius: var(--r-md);
    border: 1px solid var(--border);
    background: var(--surface);
    font-size: var(--fs-sm);
  }
  .tok b {
    font-size: var(--fs-md);
  }
  .tok.cur {
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
    background: var(--accent-soft);
  }
  .tok .s {
    display: flex;
    align-items: center;
    gap: 6px;
    font-weight: var(--fw-semibold);
  }
  .tok .s.ok {
    color: var(--ok);
  }
  .tok .s.bad {
    color: var(--warn);
  }
  .tok.bad {
    background: var(--warn-soft);
  }
  .sentence {
    font-family: var(--font-display);
    font-size: var(--fs-xl);
    line-height: 1.5;
    margin: var(--sp-4) 0 0;
    max-width: none;
  }
  .facts {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: var(--sp-3);
  }
  @media (max-width: 639px) {
    .facts {
      grid-template-columns: 1fr;
    }
  }
  .fact {
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-md);
    background: var(--surface-2);
  }
  .fact b {
    display: block;
    font-family: var(--font-display);
    font-size: var(--fs-xl);
    font-variant-numeric: tabular-nums;
  }
  .fact span {
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .note {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
    margin-top: var(--sp-3);
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-md);
    background: var(--surface-2);
    font-size: var(--fs-sm);
  }
  .nextcard {
    border-left: 4px solid var(--accent);
  }
  .wave {
    flex: 1;
    min-width: 0;
    height: 48px;
  }
  .timer {
    font-variant-numeric: tabular-nums;
    font-weight: var(--fw-semibold);
  }
  .regular {
    font-weight: 400;
  }
  .dockl {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
    flex: 1;
    min-width: 0;
  }
  .stopring {
    display: grid;
    place-items: center;
    width: 56px;
    height: 56px;
    border-radius: 50%;
    border: 2px solid var(--text);
  }
  .stop {
    border: 2px solid var(--text);
  }
  .chip {
    align-self: flex-start;
    padding: 4px var(--sp-3);
    border-radius: var(--r-full);
    background: var(--surface-2);
    font-weight: var(--fw-semibold);
  }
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
  }
  @media (max-width: 639px) {
    .aimrow {
      grid-template-columns: 1fr;
    }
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
  .numin input {
    width: 4.5ch;
    border: 0;
    background: transparent;
    font: inherit;
    text-align: right;
    color: var(--text);
    outline: none;
    padding: 0;
  }
  .numin:focus-within {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .u {
    color: var(--text-muted);
  }
  .notice {
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-md);
    background: var(--warn-soft);
  }
</style>
