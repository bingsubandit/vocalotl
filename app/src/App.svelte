<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import type { AnalysisResult } from './lib/analysis';
  import { decodeFile } from './lib/audio';
  import { openMic, REQUESTED, type Mic, type Recorder } from './lib/capture';
  import { analyze, checkAudio, resample16k } from './lib/client';
  import { METHOD_VERSION } from './lib/method';
  import { RATE } from './lib/analysis';
  import { toInt16 } from './lib/pcm';
  import type { CheckReport } from './lib/dsp';
  import { explainError } from './lib/errors';
  import {
    BLOCKING,
    findingsToFlags,
    settingsFlag,
    type Flag,
  } from './lib/quality';
  import { loadReference, type Reference } from './lib/reference';
  import { newId, saveSessionWithAudio, type Session } from './lib/storage';
  import { bumpSessions } from './lib/sessionsStore.svelte';
  import { applyTheme, loadTheme, type Theme } from './design/theme';
  import Button from './design/Button.svelte';
  import IconBadge from './design/IconBadge.svelte';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import LevelMeter from './design/LevelMeter.svelte';
  import Home from './components/Home.svelte';
  import AppNav from './design/AppNav.svelte';
  import FocusHeader from './design/FocusHeader.svelte';
  import Toast from './design/Toast.svelte';
  import ConfirmDialog from './design/ConfirmDialog.svelte';
  import { media, startMedia } from './lib/media.svelte';
  import Practice from './components/Practice.svelte';
  import Gallery from './components/Gallery.svelte';
  import About from './design/About.svelte';
  import SettingsMenu from './design/SettingsMenu.svelte';
  import Findings from './components/Findings.svelte';
  import MapPage from './components/MapPage.svelte';
  import Progress from './components/Progress.svelte';
  import Results from './components/Results.svelte';
  import { router, startRouter } from './lib/router.svelte';
  import MicIcon from '@lucide/svelte/icons/mic';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import Ear from '@lucide/svelte/icons/ear';
  import BookOpen from '@lucide/svelte/icons/book-open';
  import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
  import Play from '@lucide/svelte/icons/play';
  import Square from '@lucide/svelte/icons/square';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';

  const VERSION = '0.1.0';
  const SILENCE_S = 2.5;
  const VOWEL_S = 4;
  type Step =
    | 'start'
    | 'check-intro'
    | 'checking'
    | 'check-result'
    | 'passage'
    | 'recording'
    | 'analyzing'
    | 'results';
  let step = $state<Step>('start');
  let error = $state('');
  let theme = $state<Theme>(loadTheme());
  let reference = $state<Reference | null>(null);
  let passageText = $state('');
  let mic: Mic | null = null;
  let recorder: Recorder | null = null;
  let level = $state(0);
  let phase = $state('');
  let elapsed = $state(0);
  let sessionCheck = $state<CheckReport | null>(null);
  let checkFlags = $state<Flag[]>([]);
  let result = $state<AnalysisResult | null>(null);
  let resultId = $state<string | undefined>();
  let savedNote = $state('');
  let message = $state('');
  let aboutOpen = $state(false);
  let mainEl: HTMLElement | undefined = $state();
  let timer: ReturnType<typeof setInterval> | undefined;
  const base = import.meta.env.BASE_URL;

  // Focus mode (sound check, reading): navigation is hidden, a stepper and a close button take its place.
  const FOCUS_STEPS: Step[] = [
    'check-intro',
    'checking',
    'check-result',
    'passage',
    'recording',
  ];
  const focus = $derived(router.route === 'home' && FOCUS_STEPS.includes(step));
  const stepIndex = $derived(
    step === 'passage' || step === 'recording' ? 1 : 0,
  );
  const STEPS = ['Sound check', 'Read', 'Result'];
  let leaveOpen = $state(false);
  const recording = $derived(step === 'recording');
  const clock = $derived(
    `${Math.floor(elapsed / 60)}:${String(Math.floor(elapsed % 60)).padStart(2, '0')}`,
  );

  // After a route change, move focus to the page so keyboard and screen-reader users start at its top.
  let lastRoute = router.route;
  $effect(() => {
    const r = router.route;
    if (r === lastRoute) return;
    lastRoute = r;
    untrack(() => mainEl?.focus());
  });

  onMount(() => {
    const stopRouter = startRouter();
    const stopMedia = startMedia();
    applyTheme(theme);
    void loadReference(`${base}data/reference.json`).then(
      (r) => (reference = r),
      () => (error = 'The reference speakers could not be loaded.'),
    );
    void fetch(`${base}data/rainbow.txt`)
      .then((r) => r.text())
      .then((t) => (passageText = t.trim()));
    return () => {
      clearInterval(timer);
      stopRouter();
      stopMedia();
    };
  });
  function setTheme(t: Theme) {
    theme = t;
    applyTheme(t);
  }

  function reset() {
    mic?.close();
    mic = null;
    clearInterval(timer);
    error = '';
    savedNote = '';
    step = 'start';
    location.hash = '#/';
  }

  // The Record button of the navigation: resume a flow in progress, otherwise start one from Home.
  function record() {
    if (recording) {
      void stopPassage();
      return;
    }
    location.hash = '#/';
    if (!FOCUS_STEPS.includes(step)) void startMic();
  }
  // The close button of focus mode: leaving mid-take asks first.
  function leave() {
    if (step === 'checking' || step === 'recording') leaveOpen = true;
    else reset();
  }
  function leaveNow() {
    leaveOpen = false;
    reset();
  }

  async function startMic() {
    error = '';
    try {
      mic = await openMic();
      step = 'check-intro';
    } catch (e) {
      error = explainError(e);
    }
  }

  async function runCheck() {
    if (!mic) return;
    step = 'checking';
    level = 0;
    elapsed = 0;
    recorder = mic.start((r) => (level = r));
    const t0 = performance.now();
    timer = setInterval(() => {
      elapsed = (performance.now() - t0) / 1000;
      phase =
        elapsed < SILENCE_S
          ? 'Stay quiet'
          : elapsed < SILENCE_S + VOWEL_S
            ? 'Say "aaah" steadily, at your normal pitch'
            : 'Stay quiet again';
      if (elapsed >= 2 * SILENCE_S + VOWEL_S) void finishCheck();
    }, 100);
  }
  async function finishCheck() {
    clearInterval(timer);
    if (!recorder || !mic) return;
    const audio = recorder.stop();
    recorder = null;
    try {
      sessionCheck = await checkAudio(audio, mic.rate);
      checkFlags = findingsToFlags(
        sessionCheck.findings,
        settingsFlag({ ...REQUESTED }, mic.settings as Record<string, unknown>),
      );
      step = 'check-result';
    } catch (e) {
      error = explainError(e);
      step = 'check-intro';
    }
  }
  const blocked = $derived(
    checkFlags.some((f) => f.level === 'problem' && BLOCKING.has(f.id)),
  );

  function startPassage() {
    if (!mic) return;
    recorder = mic.start((r) => (level = r));
    const t0 = performance.now();
    elapsed = 0;
    timer = setInterval(() => (elapsed = (performance.now() - t0) / 1000), 200);
    step = 'recording';
  }
  async function stopPassage() {
    clearInterval(timer);
    if (!recorder || !mic) return;
    const audio = recorder.stop();
    recorder = null;
    await finish(audio, mic.rate, 'microphone');
  }

  async function finish(
    audio: Float32Array,
    rate: number,
    source: 'microphone' | 'file',
    fileName?: string,
  ) {
    step = 'analyzing';
    error = '';
    try {
      result = await analyze(audio, rate);
      const s: Session = {
        id: newId(),
        createdAt: new Date().toISOString(),
        source,
        fileName,
        device: {
          userAgent: navigator.userAgent,
          label: source === 'microphone' ? mic?.label : undefined,
          settings:
            source === 'microphone'
              ? (mic?.settings as Record<string, unknown>)
              : undefined,
          sampleRate: rate,
        },
        sessionCheck: sessionCheck ?? undefined,
        result: result as AnalysisResult,
        appVersion: VERSION,
        methodVersion: METHOD_VERSION,
      };
      try {
        // The recording is kept at 16 kHz mono (lib/pcm.ts) so a later method can recompute the session.
        let pcm: Int16Array | null = null;
        try {
          pcm = toInt16(rate === RATE ? audio : await resample16k(audio, rate));
        } catch {
          pcm = null;
        }
        const saved = await saveSessionWithAudio(
          $state.snapshot(s) as Session,
          pcm,
        );
        resultId = s.id;
        bumpSessions();
        savedNote = saved.audioSaved
          ? 'Saved in this browser with its recording (see Progress).'
          : 'Saved in this browser without the recording (there was no room). Delete old recordings in the settings menu to make space.';
      } catch {
        resultId = undefined;
        savedNote =
          'This browser would not store the session (private mode?). Your results are shown but not saved.';
      }
      mic?.close();
      mic = null;
      step = 'results';
    } catch (e) {
      error = explainError(e);
      step = source === 'microphone' ? 'passage' : 'start';
    }
  }

  async function onFile(e: Event) {
    const f = (e.target as HTMLInputElement).files?.[0];
    if (!f) return;
    step = 'analyzing';
    try {
      const pcm = await decodeFile(f);
      sessionCheck = null;
      await finish(pcm.samples, pcm.rate, 'file', f.name);
    } catch (err) {
      error = explainError(err);
      step = 'start';
    }
  }
  function openSession(s: Session) {
    result = s.result;
    resultId = s.id;
    savedNote = '';
    step = 'results';
    location.hash = '#/';
    window.scrollTo({ top: 0 }); // the list was scrolled; the result starts at its top
  }
</script>

<About bind:open={aboutOpen} version={VERSION} />

<div class="app" class:focus class:compact={media.compact}>
  {#if focus}
    <FocusHeader steps={STEPS} current={stepIndex} onclose={leave} />
  {:else if media.compact}
    <header class="topbar">
      <button
        type="button"
        class="brand"
        onclick={reset}
        aria-label="vocalotl, back to start"
      >
        vocalotl
      </button>
      {#if recording}
        <span class="rec-badge" role="status"
          ><span class="rec-dot"></span>REC {clock}</span
        >
      {/if}
      <SettingsMenu
        {theme}
        onTheme={setTheme}
        onAbout={() => (aboutOpen = true)}
        onMessage={(m) => (message = m)}
      />
    </header>
  {:else}
    <AppNav
      where="side"
      live={recording}
      time={clock}
      onrecord={record}
      onhome={reset}
    >
      {#snippet settings()}
        <SettingsMenu
          variant="nav"
          side="right"
          {theme}
          onTheme={setTheme}
          onAbout={() => (aboutOpen = true)}
          onMessage={(m) => (message = m)}
        />
      {/snippet}
    </AppNav>
  {/if}

  <main
    class="stack page"
    class:focusmain={focus}
    class:wide={
      router.route === 'map' ||
      (router.route === 'home' && (step === 'start' || step === 'results'))
    }
    id="main"
    tabindex="-1"
    bind:this={mainEl}
  >
    {#if error}
      <p class="notice" role="alert" data-testid="error">{error}</p>
    {/if}

    {#if router.route === 'progress'}
      <Progress onopen={openSession} />
    {:else if router.route === 'map'}
      <MapPage {reference} />
    {:else if router.route === 'practice'}
      <Practice />
    {:else if router.route === 'gallery'}
      <Gallery />
    {:else if step === 'start'}
      <Home
        {reference}
        onrecord={startMic}
        onfile={onFile}
        onopen={openSession}
      />
    {:else if step === 'check-intro'}
      <h1><Ear size={26} aria-hidden="true" />Sound check</h1>
      <p>9 seconds: stay quiet, say “aaah”, stay quiet.</p>
      <Button
        variant="primary"
        icon={Play}
        onclick={runCheck}
        data-testid="run-check"
        >Start the sound check</Button
      >
    {:else if step === 'checking'}
      <h1><Ear size={26} aria-hidden="true" />Sound check</h1>
      <p class="phase" role="status" data-testid="phase">
        {phase || 'Stay quiet'}
      </p>
      <LevelMeter level={Math.min(1, level * 4)} />
      <progress
        max={2 * SILENCE_S + VOWEL_S}
        value={elapsed}
        aria-label="Progress of the sound check"
      ></progress>
    {:else if step === 'check-result'}
      <h1>Sound check result</h1>
      <Findings flags={checkFlags} />
      <div class="row">
        <Button
          icon={RotateCcw}
          variant={blocked ? 'primary' : 'secondary'}
          onclick={runCheck}
          >Do the check again</Button
        >
        <Button
          icon={ArrowRight}
          variant={blocked ? 'secondary' : 'primary'}
          onclick={() => (step = 'passage')}
          data-testid="continue"
        >
          {blocked ? 'Continue anyway' : 'Continue to the reading'}
        </Button>
      </div>
      {#if blocked}
        <p class="small muted">Results will carry these warnings.</p>
      {/if}
    {:else if step === 'passage' || step === 'recording'}
      <h1><BookOpen size={26} aria-hidden="true" />Read the passage</h1>
      <p>Stay quiet a second, read the text, stay quiet a second.</p>
      <blockquote class="passage card" data-testid="passage">
        {passageText}
      </blockquote>
      {#if step === 'passage'}
        <Button
          variant="primary"
          icon={MicIcon}
          onclick={startPassage}
          data-testid="start-reading"
          >Start recording</Button
        >
      {:else}
        <p role="status" class="num">Recording: {elapsed.toFixed(0)} s</p>
        <LevelMeter level={Math.min(1, level * 4)} />
        <div>
          <Button
            variant="primary"
            icon={Square}
            onclick={stopPassage}
            data-testid="stop-reading"
            >Stop and analyse</Button
          >
        </div>
      {/if}
    {:else if step === 'analyzing'}
      <div class="analysing">
        <IconBadge icon={AudioLines} name="audio-lines" pulse size={96} />
        <h1>Analysing</h1>
        <p role="status" data-testid="analyzing">Measuring… a few seconds.</p>
      </div>
    {:else if step === 'results' && result}
      <Results {result} {reference} sessionId={resultId} />
      {#if savedNote}
        <p class="small muted" role="status">{savedNote}</p>
      {/if}
      <div class="row">
        <Button
          variant="primary"
          icon={RotateCcw}
          onclick={reset}
          title="Start a new session; this one stays saved"
          >New recording</Button
        >
      </div>
    {/if}
  </main>

  {#if media.compact && !focus}
    <AppNav
      where="tabs"
      live={recording}
      time={clock}
      onrecord={record}
      onhome={reset}
    />
  {/if}
</div>

{#if message}
  {#key message}
    <div class="toasts" class:high={media.compact && !focus}>
      <Toast
        {message}
        icon={CircleCheck}
        ms={6000}
        onclose={() => (message = '')}
      />
    </div>
  {/key}
{/if}

<ConfirmDialog
  bind:open={leaveOpen}
  title="Leave this recording?"
  body="The take in progress is discarded. Your saved sessions are not affected."
  confirm="Discard and leave"
  cancel="Keep recording"
  onconfirm={leaveNow}
  testid="confirm-leave"
/>

<style>
  /* Layout by breakpoint (design system, section 6): compact < 640 px top bar + tab bar; medium 640 to 1023 px an 88 px
     rail; expanded >= 1024 px a 240 px sidebar. Focus mode and compact are one column. */
  .app {
    display: grid;
    grid-template-columns: var(--sidebar-w) minmax(0, 1fr);
    min-height: 100dvh;
  }
  .app.focus,
  .app.compact {
    display: block;
  }
  /* The sidebar/rail background and divider: one grid cell as tall as the page, behind the sticky 100dvh nav. */
  .app:not(.focus, .compact)::before {
    content: "";
    grid-column: 1;
    grid-row: 1;
    background: var(--surface);
    border-right: 1px solid var(--border);
  }
  .app:not(.focus, .compact) > :global(.sidebar) {
    grid-column: 1;
    grid-row: 1;
  }
  .app:not(.focus, .compact) > main {
    grid-column: 2;
    grid-row: 1;
  }
  @media (max-width: 1023px) {
    .app {
      grid-template-columns: var(--rail-w) minmax(0, 1fr);
    }
  }
  .topbar {
    position: sticky;
    top: 0;
    z-index: var(--z-nav);
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    height: var(--topbar-h);
    padding: 0 var(--sp-2) 0 var(--sp-4);
    background: color-mix(in srgb, var(--bg) 88%, transparent);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
  }
  .brand {
    margin-right: auto;
    padding: 0;
    border: 0;
    background: none;
    color: var(--text);
    font-family: var(--font-display);
    font-weight: var(--fw-bold);
    font-size: var(--fs-lg);
    letter-spacing: var(--tracking-display);
    min-height: var(--touch);
    cursor: pointer;
  }
  .rec-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 24px;
    padding: 0 var(--sp-2);
    border-radius: var(--r-full);
    background: var(--danger-soft);
    color: var(--danger);
    font-size: var(--fs-xs);
    font-weight: var(--fw-semibold);
  }
  .rec-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--record);
  }
  .toasts {
    position: fixed;
    left: 50%;
    bottom: var(--sp-6);
    transform: translateX(-50%);
    z-index: var(--z-toast);
    width: max-content;
    max-width: calc(100vw - var(--sp-8));
  }
  .toasts.high {
    bottom: calc(var(--tabbar-h) + var(--sp-8));
  }
  main:focus {
    outline: none;
  }
  .page {
    width: 100%;
    max-width: 46rem;
    margin: 0 auto;
    padding: var(--sp-8) var(--sp-10) var(--sp-12);
  }
  .page.wide {
    max-width: var(--content-max);
  }
  .page.focusmain {
    max-width: 760px;
    padding: var(--sp-8) var(--sp-6) var(--sp-16);
  }
  .compact .page {
    padding: var(--sp-4) var(--sp-4) calc(var(--tabbar-h) + var(--sp-8));
  }
  .compact .page.focusmain {
    padding-bottom: var(--sp-8);
  }
  h1 {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .analysing {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: var(--sp-6) 0;
  }
  progress {
    width: 100%;
    height: 1rem;
  }
  .phase {
    font-size: var(--fs-2xl);
    font-weight: var(--fw-bold);
  }
  .passage {
    margin: 0;
    font-size: var(--fs-lg);
    line-height: 1.7;
  }
</style>
