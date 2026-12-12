<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import type { AnalysisResult } from './lib/analysis';
  import { decodeFile } from './lib/audio';
  import { openMic, REQUESTED, type Mic, type Recorder } from './lib/capture';
  import { analyze, checkAudio } from './lib/client';
  import type { CheckReport } from './lib/dsp';
  import { explainError } from './lib/errors';
  import {
    BLOCKING,
    findingsToFlags,
    settingsFlag,
    type Flag,
  } from './lib/quality';
  import { loadReference, type Reference } from './lib/reference';
  import { newId, saveSession, type Session } from './lib/storage';
  import { applyTheme, loadTheme, type Theme } from './design/theme';
  import Button from './design/Button.svelte';
  import Nav from './design/Nav.svelte';
  import About from './design/About.svelte';
  import SettingsMenu from './design/SettingsMenu.svelte';
  import Findings from './components/Findings.svelte';
  import MapPage from './components/MapPage.svelte';
  import Progress from './components/Progress.svelte';
  import Results from './components/Results.svelte';
  import { router, startRouter } from './lib/router.svelte';
  import MicIcon from '@lucide/svelte/icons/mic';
  import Upload from '@lucide/svelte/icons/upload';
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
  let savedNote = $state('');
  let message = $state('');
  let aboutOpen = $state(false);
  let mainEl: HTMLElement | undefined = $state();
  let timer: ReturnType<typeof setInterval> | undefined;
  const base = import.meta.env.BASE_URL;

  // After a route change, move focus to the page so keyboard and screen-reader users start at its top.
  let lastRoute = router.route;
  $effect(() => {
    const r = router.route;
    if (r === lastRoute) return;
    lastRoute = r;
    untrack(() => mainEl?.focus());
  });
  $effect(() => {
    if (!message) return;
    const t = setTimeout(() => (message = ''), 6000);
    return () => clearTimeout(t);
  });

  onMount(() => {
    const stopRouter = startRouter();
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
      };
      try {
        await saveSession($state.snapshot(s) as Session);
        savedNote = 'Saved in this browser (see Progress).';
      } catch {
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
    savedNote = '';
    step = 'results';
    location.hash = '#/';
  }
</script>

<header class="top">
  <button class="home" onclick={reset} aria-label="vocalotl, back to start">
    <strong>vocalotl</strong>
  </button>
  <div class="topnav"><Nav where="top" /></div>
  <SettingsMenu
    {theme}
    onTheme={setTheme}
    onAbout={() => (aboutOpen = true)}
    onMessage={(m) => (message = m)}
  />
</header>
<About bind:open={aboutOpen} version={VERSION} />

<main class="stack page" id="main" tabindex="-1" bind:this={mainEl}>
  <p class="notice info small" role="note">
    Early version: measures only, no prediction yet. Recordings stay in your
    browser.
  </p>
  {#if error}
    <p class="notice" role="alert" data-testid="error">{error}</p>
  {/if}

  {#if message}
    <p class="notice info small" role="status">{message}</p>
  {/if}

  {#if router.route === 'progress'}
    <Progress onopen={openSession} />
  {:else if router.route === 'map'}
    <MapPage {reference} />
  {:else if step === 'start'}
    <h1>Measure your voice</h1>
    <p>
      Read a short passage aloud (about a minute) to measure your pitch and
      resonance.
    </p>
    <div class="row">
      <Button
        variant="primary"
        icon={MicIcon}
        onclick={startMic}
        data-testid="start-mic"
        >Record with the microphone</Button
      >
      <label class="btn secondary filelabel">
        <Upload size={18} aria-hidden="true" />
        Use a recording file
        <input
          type="file"
          accept="audio/*"
          class="sr-only"
          onchange={onFile}
          data-testid="file-input"
        />
      </label>
    </div>
  {:else if step === 'check-intro'}
    <h1>Sound check</h1>
    <p>9 seconds: stay quiet, say “aaah”, stay quiet.</p>
    <Button
      variant="primary"
      icon={Play}
      onclick={runCheck}
      data-testid="run-check"
      >Start the sound check</Button
    >
  {:else if step === 'checking'}
    <h1>Sound check</h1>
    <p class="phase" role="status" data-testid="phase">
      {phase || 'Stay quiet'}
    </p>
    <meter
      min="0"
      max="1"
      value={Math.min(1, level * 4)}
      aria-label="Input level"
    ></meter>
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
    <h1>Read the passage</h1>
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
      <meter
        min="0"
        max="1"
        value={Math.min(1, level * 4)}
        aria-label="Input level"
      ></meter>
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
    <h1>Analysing</h1>
    <p role="status" data-testid="analyzing">Measuring… a few seconds.</p>
    <progress aria-label="Analysing"></progress>
  {:else if step === 'results' && result}
    <Results {result} {reference} />
    {#if savedNote}
      <p class="small muted" role="status">{savedNote}</p>
    {/if}
    <div class="row">
      <Button icon={RotateCcw} onclick={reset}>Measure again</Button>
    </div>
  {/if}
</main>

<div class="bottomnav"><Nav where="bottom" /></div>

<style>
  .top {
    position: sticky;
    top: 0;
    z-index: 5;
    display: flex;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-4);
    background: var(--bg);
    border-bottom: 1px solid var(--border-soft);
  }
  .topnav {
    margin-left: auto;
  }
  .home {
    background: none;
    border: 0;
    border-radius: var(--radius-md);
    font-family: var(--font-display);
    font-size: var(--text-xl);
    color: var(--accent);
    min-height: var(--touch);
    padding: 0 var(--space-2);
    cursor: pointer;
    transition:
      background-color var(--dur-1) var(--ease),
      transform var(--dur-1) var(--ease);
  }
  .home:hover {
    background: var(--accent-soft);
  }
  .home:active {
    transform: scale(0.97);
  }
  .bottomnav {
    display: none;
  }
  @media (max-width: 719px) {
    .topnav {
      display: none;
    }
    .top {
      justify-content: space-between;
    }
    .bottomnav {
      display: block;
      position: fixed;
      inset: auto 0 0 0;
      z-index: 5;
      padding: var(--space-1) var(--space-2)
        calc(var(--space-1) + env(safe-area-inset-bottom));
      background: var(--surface);
      border-top: 1px solid var(--border-soft);
      box-shadow: var(--elev-2);
    }
    .page {
      padding-bottom: calc(var(--nav-h) + var(--space-6)) !important;
    }
  }
  main:focus {
    outline: none;
  }
  .page {
    max-width: 46rem;
    margin: 0 auto;
    padding: var(--space-4);
  }
  .phase {
    font-size: var(--text-2xl);
    font-weight: 700;
  }
  .passage {
    margin: 0;
    font-size: var(--text-lg);
    line-height: 1.7;
  }
  meter,
  progress {
    width: 100%;
    height: 1.5rem;
  }
  .filelabel {
    display: inline-flex;
    align-items: center;
  }
  .filelabel:focus-within {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
</style>
