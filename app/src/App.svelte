<script lang="ts">
  import { onMount, tick, untrack } from 'svelte';
  import { decodeFile } from './lib/audio';
  import { openMic, REQUESTED, type Mic, type Recorder } from './lib/capture';
  import { analyze, analyzeFile, checkAudio, resample16k } from './lib/client';
  import { preloadWhenIdle } from './lib/preload';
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
  import {
    listSessions,
    memoryAudio,
    newId,
    type Session,
  } from './lib/storage';
  import { STORE_RATE } from './lib/pcm';
  import {
    commitDelete,
    endDelete,
    pendingDelete,
    requestDelete,
    undoDelete,
  } from './lib/deferredDelete.svelte';
  import type { TakeStatus } from './lib/sessionsStore.svelte';
  import {
    DEFAULT_PASSAGE,
    PASSAGES,
    loadLastPassage,
    passageCounts,
    passageOf,
    saveLastPassage,
    type PassageId,
  } from './lib/passages';
  import { activeDestination, placeName, saveTake } from './lib/destination';
  import { placeDisabled, savePlan } from './lib/storageSettings';
  import { reloadSettings, storageSettings, updateSettings } from './lib/settingsStore.svelte';
  import FirstUse from './components/FirstUse.svelte';
    import { bumpSessions, justSaved, sessionsRev } from './lib/sessionsStore.svelte';
  import { applyTheme, loadTheme, THEME_KEY, type Theme } from './design/theme';
  import { listenToOtherTabs } from './lib/crosstab';
  import { STORAGE_SETTINGS_KEY } from './lib/storageSettings';
  import { PERCEPTION_KEY } from './lib/perceptionSetting';
  import { GOAL_KEY } from './lib/goal';
  import { reloadPerception } from './lib/perceptionStore.svelte';
  import { reloadGoal } from './lib/goalStore.svelte';
  import IconBadge from './design/IconBadge.svelte';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import SoundCheck from './components/SoundCheck.svelte';
  import Reading from './components/Reading.svelte';
  import {
    CHECK_S,
    VOWEL_S,
    clock as fmtClock,
    expectedReadingS,
    LevelTracker,
    meterPos,
    zoneOf,
  } from './lib/level';
  import { loadThresholds, type Thresholds } from './lib/thresholds';
  import { listMics, rememberMic, savedMic, type MicInfo } from './lib/micpref';
  import Home from './components/Home.svelte';
  import AppNav from './design/AppNav.svelte';
  import DriveChip from './components/DriveChip.svelte';
  import { FEATURES } from './lib/features';
  import { startLiveSync } from './lib/drive/destination';
  import FocusHeader from './design/FocusHeader.svelte';
  import Toast from './design/Toast.svelte';
  import ConfirmDialog from './design/ConfirmDialog.svelte';
  import { media, startMedia } from './lib/media.svelte';
  import Practice from './components/Practice.svelte';
  import LivePitch from './components/LivePitch.svelte';
  import Drill from './components/Drill.svelte';
  import GoalStart from './components/GoalStart.svelte';
  import GoalEdit from './components/GoalEdit.svelte';
  import GoalCompare from './components/GoalCompare.svelte';
  import SettingsPage from './components/Settings.svelte';
  import PerceptionWhy from './components/PerceptionWhy.svelte';
  import PerceptionEvidence from './components/PerceptionEvidence.svelte';
  import SettingsIcon from '@lucide/svelte/icons/settings';
  import Findings from './components/Findings.svelte';
  import MapPage from './components/MapPage.svelte';
  import Progress from './components/Progress.svelte';
  import SessionPage from './components/SessionPage.svelte';
  import { router, startRouter } from './lib/router.svelte';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import CircleAlert from '@lucide/svelte/icons/circle-alert';

  const VERSION = '0.1.0';
  type Step =
    | 'start'
    | 'first-use'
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
  // The text to read: the one used last (the tiles on the reading screen change it). Every text is fetched at start, so
  // the offline preload holds them all.
  const firstPassage = loadLastPassage() ?? DEFAULT_PASSAGE;
  let passage = $state<PassageId>(firstPassage);
  let texts = $state<Record<string, string>>({});
  const passageText = $derived(texts[passage] ?? '');
  let counts = $state(passageCounts([]));
  // The text of your last session (or the remembered one): picking another says once that it is compared only with itself.
  let usual = $state<PassageId>(firstPassage);
  const sayOnce = $derived(
    passage !== usual &&
      PASSAGES.some((p) => p.id !== passage && counts[p.id] > 0),
  );
  $effect(() => {
    void sessionsRev.n;
    void listSessions().then(
      (l) => {
        counts = passageCounts(l);
        // nothing remembered in this browser (or storage is blocked): start from your latest session's text
        if (!loadLastPassage() && l.length && untrack(() => step) === 'start') {
          passage = usual = passageOf(l[0]);
        }
      },
      () => {},
    );
  });
  let mic: Mic | null = null;
  let recorder: Recorder | null = null;
  let level = $state(0);
  let micLabel = $state('');
  let micId = $state<string | undefined>();
  let mics = $state<MicInfo[]>([]);
  let thr = $state<Thresholds | null>(null);
  let tracker: LevelTracker | null = null;
  let loudRms = $state(0);
  let clipShare = $state(0);
  const pos = $derived(thr ? meterPos(level, thr) : 0);
  const zone = $derived(thr ? zoneOf(loudRms, clipShare, thr) : null);
  let elapsed = $state(0);
  let sessionCheck = $state<CheckReport | null>(null);
  let checkFlags = $state<Flag[]>([]);
  // A session the browser would not store (private mode): its result page is shown from memory.
  let unsaved = $state<Session | null>(null);
  let unsavedNote = $state('');
  let unsavedStatus = $state<TakeStatus>('none');
  // This session only: off, and nothing of the take is written. On at every new recording.
  let saveThis = $state(true);
  const locked = $derived(placeDisabled(storageSettings));
  const place = $derived(placeName(activeDestination(storageSettings)));
  // What is stored of the take on this result page (the status line); a pending Delete shows "nothing".
  const statusOf = (id: string): TakeStatus =>
    pendingDelete.session?.id === id
      ? 'none'
      : justSaved.id === id
        ? justSaved.status
        : unsaved?.id === id
          ? unsavedStatus
          : 'none';
  let message = $state('');
  let messageError = $state(false);
  let mainEl: HTMLElement | undefined = $state();
  let timer: ReturnType<typeof setInterval> | undefined;
  const base = import.meta.env.BASE_URL;

  // Focus mode (sound check, reading): navigation is hidden, a stepper and a close button take its place.
  const FOCUS_STEPS: Step[] = [
    'first-use',
    'checking',
    'check-result',
    'passage',
    'recording',
  ];
  // Live pitch and the drills are full-screen too; they draw their own header (components/PracticeShell.svelte).
  const pfocus = $derived(
    router.route === 'live' ||
      router.route === 'drill' ||
      router.route === 'goal' ||
      router.route === 'goaledit',
  );
  const focus = $derived(router.route === 'home' && FOCUS_STEPS.includes(step));
  const stepIndex = $derived(
    step === 'passage' || step === 'recording' ? 1 : 0,
  );
  // "Before you record" is a step of the first recording only; it names itself in the stepper, as in its mockup.
  const STEPS = $derived(
    step === 'first-use'
      ? ['Before you start', 'Sound check', 'Read']
      : ['Sound check', 'Read', 'Result'],
  );

  async function firstUseDone() {
    updateSettings({ introduced: true });
    const f = pendingFile;
    pendingFile = null;
    if (f) await processFile(f);
    else await startMic();
  }
  let leaveOpen = $state(false);
  const recording = $derived(step === 'recording');
  const clock = $derived(fmtClock(elapsed));
  const expectedS = $derived(expectedReadingS(passageText));

  // Delete on the result page waits for its Undo toast; leaving the result, or closing the page, carries it out.
  $effect(() => {
    const r = router.route;
    const id = router.id;
    const st = step;
    const p = pendingDelete.session;
    if (!p) return;
    const here =
      (r === 'session' && id === p.id) ||
      (r === 'home' && st === 'results' && unsaved?.id === p.id);
    if (!here) untrack(() => void endDelete());
  });
  // Another tab changed the sessions or a setting: follow it (nothing here writes back, so the tabs cannot loop).
  onMount(() =>
    listenToOtherTabs(bumpSessions, (key) => {
      const all = key === null;
      if (all || key === STORAGE_SETTINGS_KEY) reloadSettings();
      if (all || key === PERCEPTION_KEY) reloadPerception();
      if (all || key === GOAL_KEY) reloadGoal();
      if (all || key === THEME_KEY) {
        theme = loadTheme();
        document.documentElement.toggleAttribute('data-theme', false);
        if (theme !== 'auto') document.documentElement.setAttribute('data-theme', theme);
      }
    }),
  );
  onMount(() => {
    const onHide = () => void commitDelete();
    window.addEventListener('pagehide', onHide);
    return () => window.removeEventListener('pagehide', onHide);
  });

  // After a route change, move focus to the page so keyboard and screen-reader users start at its top.
  let lastRoute = router.route;
  $effect(() => {
    const r = router.route;
    if (r === lastRoute) return;
    lastRoute = r;
    untrack(() => mainEl?.focus());
  });

  // After a step change inside focus mode, move focus to the screen's own target: the heading, or the record and stop
  // button while reading (so Enter or Space starts and stops the take).
  let lastStep: Step = 'start';
  $effect(() => {
    const st = step;
    if (st === lastStep) return;
    lastStep = st;
    if (!FOCUS_STEPS.includes(st)) return;
    void tick().then(() => {
      const t = mainEl?.querySelector<HTMLElement>('[data-autofocus]');
      (t ?? mainEl)?.focus();
    });
  });
  // Sound check and recording share the timer slot; the passage text is needed for the expected length.
  // Drive: sync when the app opens, when the page is visible again and when the connection returns (only with a token).
  onMount(() => (FEATURES.cloudStorage ? startLiveSync() : undefined));
  onMount(() => {
    const stopRouter = startRouter();
    const stopMedia = startMedia();
    applyTheme(theme);
    const loads: Promise<unknown>[] = [];
    loads.push(loadReference(`${base}data/reference.json`).then(
      (r) => (reference = r),
      () =>
        (error =
          'The comparison voices could not be loaded. Reload the page to try again.'),
    ));
    loads.push(loadThresholds(`${base}data/thresholds.json`).then(
      (t) => (thr = t),
      () => (thr = null),
    ));
    for (const p of PASSAGES)
      loads.push(
        fetch(`${base}data/${p.text}`)
          .then((r) => r.text())
          .then((t) => (texts[p.id] = t.trim())),
      );
    preloadWhenIdle(loads);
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
    pendingFile = null;
    memoryAudio.clear();
    mic?.close();
    mic = null;
    clearInterval(timer);
    error = '';
    unsaved = null;
    justSaved.id = null;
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

  async function openChosen(id: string | undefined) {
    mic = await openMic(id, () => rememberMic(undefined), thr?.fullScale);
    micLabel = mic.label;
    micId = mic.settings.deviceId;
    await refreshMics();
  }
  async function refreshMics() {
    try {
      mics = await listMics();
    } catch {
      mics = [];
    }
  }
  async function startMic() {
    error = '';
    saveThis = true;
    // The first recording starts with "Before you record"; the microphone is asked for after it.
    if (!storageSettings.introduced) {
      step = 'first-use';
      return;
    }
    try {
      await openChosen(savedMic());
      beginCheck();
    } catch (e) {
      error = explainError(e);
    }
  }
  // Another microphone: the sound check is per microphone, so it starts again.
  async function pickMic(id: string) {
    if (id === micId || step === 'checking' || step === 'recording') return;
    error = '';
    try {
      mic?.close();
      mic = null;
      rememberMic(id);
      await openChosen(id);
      beginCheck();
    } catch (e) {
      error = explainError(e);
      reset();
    }
  }
  // A new take: a fresh level history. The words use the loud frames of the last second and the clipped share so far.
  function startTake(m: Mic): Recorder {
    const tr = new LevelTracker(m.rate);
    tracker = tr;
    level = 0;
    loudRms = 0;
    clipShare = 0;
    return m.start((r, c, n) => {
      level = r;
      tr.push(r, c, n);
    });
  }
  function refreshLevel() {
    if (!tracker) return;
    loudRms = tracker.loud();
    clipShare = tracker.clipShare();
  }

  // Microphones whose check passed earlier in this page visit (kept in memory only): their check is not asked again.
  const checkedMics = new Map<string, { report: CheckReport; flags: Flag[] }>();
  const micKey = () => micId ?? micLabel;
  // The check starts at once; a microphone checked earlier in this visit goes straight to the passage.
  function beginCheck() {
    const known = checkedMics.get(micKey());
    if (known) {
      sessionCheck = known.report;
      checkFlags = known.flags;
      step = 'passage';
    } else void runCheck();
  }
  // Skip: no check is kept, as for a recording that never had one, and nothing is remembered for the next recording.
  function skipCheck() {
    clearInterval(timer);
    recorder?.stop();
    recorder = null;
    sessionCheck = null;
    checkFlags = [];
    step = 'passage';
  }

  async function runCheck() {
    if (!mic) return;
    sessionCheck = null;
    checkFlags = [];
    step = 'checking';
    elapsed = 0;
    recorder = startTake(mic);
    const t0 = performance.now();
    timer = setInterval(() => {
      elapsed = (performance.now() - t0) / 1000;
      refreshLevel();
      if (elapsed >= CHECK_S) void finishCheck();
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
      if (!blocked) checkedMics.set(micKey(), { report: sessionCheck, flags: checkFlags });
      step = 'check-result';
    } catch (e) {
      const msg = explainError(e);
      reset();
      error = msg;
    }
  }
  const blocked = $derived(
    checkFlags.some((f) => f.level === 'problem' && BLOCKING.has(f.id)),
  );

  function startPassage() {
    if (!mic) return;
    recorder = startTake(mic);
    const t0 = performance.now();
    elapsed = 0;
    timer = setInterval(() => {
      elapsed = (performance.now() - t0) / 1000;
      refreshLevel();
    }, 200);
    step = 'recording';
  }
  // "Start again" while reading: drop the take so far and wait for the next press of Record.
  function restartPassage() {
    clearInterval(timer);
    recorder?.stop();
    recorder = null;
    elapsed = 0;
    level = 0;
    step = 'passage';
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
      let used = passage;
      let result;
      if (source === 'file') {
        // a file is of any text: found by the gate on each graph, the last one used first
        ({ passage: used, result } = await analyzeFile(audio, rate, usual));
        passage = used;
      } else result = await analyze(audio, rate, used);
      const s: Session = {
        id: newId(),
        createdAt: new Date().toISOString(),
        source,
        passage: used,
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
        result,
        appVersion: VERSION,
        methodVersion: METHOD_VERSION,
      };
      saveLastPassage(used);
      usual = used;
      memoryAudio.clear();
      let pcm: Int16Array | null = null;
      try {
        // The recording is kept at 16 kHz mono (lib/pcm.ts) so the analysis can be re-run on it. It is always
        // made: a take that is not stored still plays from memory until the page closes.
        try {
          pcm = toInt16(rate === RATE ? audio : await resample16k(audio, rate));
        } catch {
          pcm = null;
        }
        // What is stored follows the storage settings (lib/storageSettings.ts, savePlan) and this session's switch:
        // the recording only with Keep recordings, the result only with Keep progress.
        const eff = {
          ...$state.snapshot(storageSettings),
          keepRecordings: storageSettings.keepRecordings && saveThis,
          keepProgress: storageSettings.keepProgress && saveThis,
        };
        const saved = await saveTake(eff, $state.snapshot(s) as Session, pcm);
        const status: TakeStatus = saved.progressSaved
          ? saved.recordingSaved
            ? 'both'
            : 'results'
          : saved.recordingOnly
            ? 'recording'
            : 'none';
        if (pcm && !saved.recordingSaved && !saved.recordingOnly)
          memoryAudio.set(s.id, { id: s.id, rate: STORE_RATE, pcm });
        if (saved.progressSaved) {
          bumpSessions();
          justSaved.id = s.id;
          justSaved.status = status;
          justSaved.note = saved.recordingFailed
            ? 'Your result is saved, but the recording is not. There was not enough space. Delete old recordings in Settings to free space.'
            : '';
          unsaved = null;
        } else {
          // shown from memory; a recording kept alone is stored and the status line says so
          unsaved = pcm
            ? {
                ...s,
                audio: {
                  rate: STORE_RATE,
                  samples: pcm.length,
                  bytes: pcm.byteLength,
                },
              }
            : s;
          unsavedStatus = status;
          unsavedNote = '';
        }
      } catch (e) {
        // Shown and logged on this device only; the name says which failure it was (e.g. UnknownError).
        console.error('Save failed', e);
        if (pcm) memoryAudio.set(s.id, { id: s.id, rate: STORE_RATE, pcm });
        unsaved = pcm
          ? {
              ...s,
              audio: {
                rate: STORE_RATE,
                samples: pcm.length,
                bytes: pcm.byteLength,
              },
            }
          : s;
        unsavedStatus = 'none';
        unsavedNote = `Not saved (${(e as Error)?.name || 'Error'}). Gone when you close this page.`;
      }
      mic?.close();
      mic = null;
      if (unsaved) step = 'results';
      else {
        step = 'start';
        location.hash = `#/session/${encodeURIComponent(s.id)}`;
      }
    } catch (e) {
      error = explainError(e);
      // back to the passage with a clean timer ("0:00", Press Start), not the length of the take that failed
      elapsed = 0;
      level = 0;
      step = source === 'microphone' ? 'passage' : 'start';
    }
  }

  // A file chosen before "Before you record" was shown waits for it, like the first microphone recording.
  let pendingFile: File | null = null;
  async function onFile(e: Event) {
    const input = e.target as HTMLInputElement;
    const f = input.files?.[0];
    input.value = ''; // the same file can be chosen again
    if (!f) return;
    if (!storageSettings.introduced) {
      pendingFile = f;
      step = 'first-use';
      return;
    }
    await processFile(f);
  }
  async function processFile(f: File) {
    step = 'analyzing';
    saveThis = true; // a file has no sound check, so no switch: the settings decide
    try {
      const pcm = await decodeFile(f);
      sessionCheck = null;
      await finish(pcm.samples, pcm.rate, 'file', f.name);
    } catch (err) {
      error = explainError(err);
      step = 'start';
    }
  }
  // Every saved session has its own page; the lists (Home, Progress) link to it.
  function openSession(s: Session) {
    location.hash = `#/session/${encodeURIComponent(s.id)}`;
    window.scrollTo({ top: 0 }); // the list was scrolled; the page starts at its top
  }
</script>

<div
  class="app"
  class:focus={focus || pfocus}
  class:compact={media.compact}
  class:inspector={router.route === 'map' && !focus && !media.compact}
>
  {#if router.route === 'goal'}
    <GoalStart />
  {:else if router.route === 'goaledit'}
    <GoalEdit {reference} />
  {:else if router.route === 'live'}
    <LivePitch />
  {:else if router.route === 'drill' && router.drill}
    {#key router.drill}<Drill id={router.drill} {reference} />{/key}
  {:else}
  {#if focus}
    <FocusHeader
      steps={STEPS}
      current={stepIndex}
      onclose={leave}
      closeLabel={step === 'first-use' ? 'Back' : undefined}
      mic={micLabel}
      {mics}
      {micId}
      micLocked={step === 'checking' || step === 'recording'}
      onmic={(id) => void pickMic(id)}
      onmics={refreshMics}
    />
  {:else if media.compact}
    <header class="topbar">
      <button
        type="button"
        class="brand"
        onclick={reset}
        aria-label="Vocalotl, go to Home"
      >
        vocalotl
      </button>
      {#if recording}
        <span class="rec-badge" role="status"
          ><span class="rec-dot"></span>REC {clock}</span
        >
      {/if}
      <a
        class="gear"
        href="#/settings"
        aria-label="Settings"
        aria-current={router.route === 'settings' ? 'page' : undefined}
        data-testid="nav-settings"
      >
        <SettingsIcon size={22} aria-hidden="true" />
      </a>
    </header>
  {:else}
    <AppNav
      where="side"
      live={recording}
      time={clock}
      onrecord={record}
      onhome={reset}
    />
  {/if}

  <main
    class="stack page"
    class:focusmain={focus}
    class:session={router.route === 'session'}
    class:wide={
      router.route === 'map' ||
      router.route === 'compare' ||
      router.route === 'progress' ||
      router.route === 'session' ||
      router.route === 'settings' ||
      (router.route === 'home' && (step === 'start' || step === 'results'))
    }
    id="main"
    tabindex="-1"
    bind:this={mainEl}
  >
    {#if FEATURES.cloudStorage && !focus}<DriveChip />{/if}
    {#if error}
      <p class="notice" role="alert" data-testid="error">{error}</p>
    {/if}

    {#if router.route === 'progress'}
      <Progress onopen={openSession} {reference} />
    {:else if router.route === 'map'}
      <MapPage {reference} />
    {:else if router.route === 'compare'}
      <GoalCompare {reference} />
    {:else if router.route === 'practice'}
      <Practice />
    {:else if router.route === 'settings'}
      <SettingsPage
        {theme}
        onTheme={setTheme}
        onMessage={(m, kind) => {
          messageError = kind === 'error';
          message = m;
        }}
        version={VERSION}
      />
    {:else if router.route === 'perception'}
      <PerceptionWhy />
    {:else if router.route === 'evidence'}
      <PerceptionEvidence />
    {:else if router.route === 'gallery' && import.meta.env.DEV}
      {#await import('./components/Gallery.svelte') then m}
        <m.default />
      {/await}
    {:else if router.route === 'listen' && import.meta.env.DEV}
      {#await import('./components/ListenPage.svelte') then m}
        <m.default />
      {/await}
    {:else if router.route === 'session' && router.id}
      <SessionPage
        id={router.id}
        {reference}
        fresh={justSaved.id === router.id}
        note={justSaved.id === router.id ? justSaved.note : ''}
        transient={
          pendingDelete.session?.id === router.id
            ? pendingDelete.session
            : undefined
        }
        status={statusOf(router.id)}
        {place}
        ondelete={(x) => void requestDelete(x)}
        onnew={record}
      />
    {:else if step === 'start'}
      <Home
        {reference}
        onrecord={startMic}
        onfile={onFile}
        onopen={openSession}
      />
    {:else if step === 'first-use'}
      <FirstUse oncontinue={() => void firstUseDone()} />
    {:else if step === 'checking' || step === 'check-result'}
      <SoundCheck
        stage={step === 'checking' ? 'checking' : 'result'}
        {elapsed}
        {pos}
        {zone}
        flags={checkFlags}
        {blocked}
        report={sessionCheck}
        onskip={skipCheck}
        onagain={runCheck}
        oncontinue={() => (step = 'passage')}
      />
    {:else if step === 'passage' || step === 'recording'}
      <Reading
        text={passageText}
        bind:passage
        {counts}
        {sayOnce}
        recording={step === 'recording'}
        {elapsed}
        expected={expectedS}
        {pos}
        {zone}
        bind:saveSession={saveThis}
        {locked}
        onstart={startPassage}
        onstop={stopPassage}
        onagain={restartPassage}
      />
    {:else if step === 'analyzing'}
      <div class="analysing">
        <IconBadge icon={AudioLines} name="audio-lines" pulse size={96} />
        <h1>Analysing</h1>
        <p role="status" data-testid="analyzing">
          Measuring your recording. This takes a few seconds.
        </p>
      </div>
    {:else if step === 'results' && unsaved}
      <SessionPage
        id={unsaved.id}
        {reference}
        fresh
        note={unsavedNote}
        transient={unsaved}
        status={statusOf(unsaved.id)}
        {place}
        ondelete={(x) => void requestDelete(x)}
        onnew={record}
      />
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
  {/if}
</div>

{#if message}
  {#key message}
    <div class="toasts" class:high={media.compact && !focus}>
      <Toast
        {message}
        icon={messageError ? CircleAlert : CircleCheck}
        error={messageError}
        ms={6000}
        onclose={() => (message = '')}
      />
    </div>
  {/key}
{/if}

{#if pendingDelete.session && !pendingDelete.committed}
  <div class="toasts" class:high={media.compact && !focus}>
    <Toast
      message="Session deleted"
      action="Undo"
      onaction={undoDelete}
      onclose={() => void commitDelete()}
    />
  </div>
{/if}

<ConfirmDialog
  bind:open={leaveOpen}
  title="Leave this recording?"
  body="This recording will be deleted. Your saved sessions are kept."
  confirm="Delete and leave"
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
  /* the Map's inspector is a fixed 360 px panel at the right edge: the page makes room for it on the expanded layout */
  @media (min-width: 1024px) {
    .app.inspector {
      padding-right: var(--inspector-w);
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
  .gear {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: var(--touch);
    min-height: var(--touch);
    border-radius: var(--r-full);
    color: var(--text-muted);
  }
  .gear:hover {
    background: var(--surface-2);
    color: var(--text);
  }
  .gear[aria-current="page"] {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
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
  /* the session page uses the mockup's 1080 px content column, padding outside it (header fits one row) */
  .page.session {
    max-width: calc(var(--content-max) + 2 * var(--sp-10));
  }
  .page.focusmain {
    max-width: 760px;
    padding: var(--sp-8) var(--sp-6) 160px; /* room for the reading dock */
  }
  .compact .page {
    padding: var(--sp-4) var(--sp-4) calc(var(--tabbar-h) + var(--sp-8));
  }
  .compact .page.focusmain {
    padding: var(--sp-5) var(--sp-4) 150px;
  }
  .analysing {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: var(--sp-6) 0;
  }
</style>
