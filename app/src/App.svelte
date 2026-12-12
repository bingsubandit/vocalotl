<script lang="ts">
  import { onMount } from 'svelte';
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
  import Findings from './components/Findings.svelte';
  import History from './components/History.svelte';
  import Results from './components/Results.svelte';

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
    | 'results'
    | 'history';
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
  let timer: ReturnType<typeof setInterval> | undefined;
  const base = import.meta.env.BASE_URL;

  onMount(() => {
    applyTheme(theme);
    void loadReference(`${base}data/reference.json`).then(
      (r) => (reference = r),
      () => (error = 'The reference speakers could not be loaded.'),
    );
    void fetch(`${base}data/rainbow.txt`)
      .then((r) => r.text())
      .then((t) => (passageText = t.trim()));
    return () => clearInterval(timer);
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
        savedNote = 'Saved in this browser (see "Your sessions").';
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
  }
</script>

<header class="top">
  <button class="home" onclick={reset} aria-label="vocalotl, back to start">
    <strong>vocalotl</strong>
  </button>
  <nav class="row" aria-label="Main">
    <Button onclick={() => (step = 'history')}>Your sessions</Button>
    <label class="theme small">
      <span class="sr-only">Colour theme</span>
      <select
        value={theme}
        onchange={
          (e) => setTheme((e.currentTarget as HTMLSelectElement).value as Theme)
        }
      >
        <option value="auto">Theme: automatic</option>
        <option value="light">Theme: light</option>
        <option value="dark">Theme: dark</option>
      </select>
    </label>
  </nav>
</header>

<main class="stack page">
  <p class="notice info small" role="note">
    Early version: it measures your pitch and resonance. The prediction of how
    listeners hear a voice is not ready yet. Recordings stay in your browser.
  </p>
  {#if error}
    <p class="notice" role="alert" data-testid="error">{error}</p>
  {/if}

  {#if step === 'start'}
    <h1>Measure your voice</h1>
    <p>
      You will read a short passage aloud (about a minute). The app measures
      your typical pitch and the resonance of your vowels, and shows where you
      sit among reference speakers.
    </p>
    <div class="row">
      <Button variant="primary" onclick={startMic} data-testid="start-mic"
        >Record with the microphone</Button
      >
      <label class="btn secondary filelabel">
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
    <p class="small muted">
      A quiet room and the microphone about a hand span from your mouth work
      best.
    </p>
  {:else if step === 'check-intro'}
    <h1>First, a quick sound check</h1>
    <p>
      It takes about 9 seconds: stay quiet for a moment, say "aaah" steadily for
      four seconds, then stay quiet again. This shows whether your microphone or
      phone is changing the sound.
    </p>
    <Button variant="primary" onclick={runCheck} data-testid="run-check"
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
    {#if sessionCheck}
      <p class="small muted">
        Loudest parts {sessionCheck.peak_db.toFixed(0)} dBFS{

          sessionCheck.snr_db !== null
            ? `, voice ${sessionCheck.snr_db.toFixed(0)} dB above the background`
            : ''

        }.
      </p>
    {/if}
    <div class="row">
      <Button variant={blocked ? 'primary' : 'secondary'} onclick={runCheck}
        >Do the check again</Button
      >
      <Button
        variant={blocked ? 'secondary' : 'primary'}
        onclick={() => (step = 'passage')}
        data-testid="continue"
      >
        {blocked ? 'Continue anyway' : 'Continue to the reading'}
      </Button>
    </div>
    {#if blocked}
      <p class="small muted">
        If you continue, the results will carry these warnings.
      </p>
    {/if}
  {:else if step === 'passage' || step === 'recording'}
    <h1>Read the passage</h1>
    <p>
      Stay quiet for a second, read the text below at your usual pace, then stay
      quiet for a second before you stop.
    </p>
    <blockquote class="passage card" data-testid="passage">
      {passageText}
    </blockquote>
    {#if step === 'passage'}
      <Button
        variant="primary"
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
          onclick={stopPassage}
          data-testid="stop-reading"
          >Stop and analyse</Button
        >
      </div>
    {/if}
  {:else if step === 'analyzing'}
    <h1>Analysing</h1>
    <p role="status" data-testid="analyzing">
      Finding the vowels and measuring them. This takes a few seconds.
    </p>
    <progress aria-label="Analysing"></progress>
  {:else if step === 'results' && result}
    <Results {result} {reference} />
    {#if savedNote}
      <p class="small muted" role="status">{savedNote}</p>
    {/if}
    <div class="row"><Button onclick={reset}>Measure again</Button></div>
  {:else if step === 'history'}
    <History onopen={openSession} />
  {/if}
</main>

<style>
  .top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-2) var(--space-4);
    border-bottom: 1px solid var(--border-soft);
  }
  .home {
    background: none;
    border: 0;
    font: inherit;
    font-size: var(--text-lg);
    color: var(--text);
    min-height: var(--touch);
    cursor: pointer;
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
  select {
    min-height: var(--touch);
    font: inherit;
    background: var(--surface);
    color: var(--text);
    border: 2px solid var(--border);
    border-radius: var(--radius-md);
    padding: 0 var(--space-2);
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
