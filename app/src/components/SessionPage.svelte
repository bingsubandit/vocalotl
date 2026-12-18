<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  // The details page of one saved session (`#/session/<id>`), and the result screen right after a recording (the same
  // page with the result header). Header, compare panel, player, pitch and resonance, map preview, nearest voices and the
  // recording checks; docs/design/mockups/session.html and result.html.
  import { Dialog, DropdownMenu } from 'bits-ui';
  import { onMount } from 'svelte';
  import type { Reference } from '../lib/reference';
  import { groupBands } from '../lib/bands';
  import { describePitch, describeScale, noteName } from '../lib/describe';
  import { describeQuality } from '../lib/describe';
  import { sessionsRev, bumpSessions } from '../lib/sessionsStore.svelte';
  import { predictor, type PredictionResult } from '../lib/prediction';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { media } from '../lib/media.svelte';
  import { downloadRecording } from '../lib/download';
  import { checkTiles, compare, signed, verdict } from '../lib/sessionview';
  import {
    deleteAudio,
    deleteSession,
    listSessions,
    memoryAudio,
    type Session,
  } from '../lib/storage';
  import type { TakeStatus } from '../lib/sessionsStore.svelte';
  import StatusLine from './StatusLine.svelte';
  import { activeDestination } from '../lib/destination';
  import { storageSettings } from '../lib/settingsStore.svelte';
  import { driveUi, takeSync, type TakeSync } from '../lib/drive/store.svelte';
  import { syncNow } from '../lib/drive/destination';
  import Badge from '../design/Badge.svelte';
  import Button from '../design/Button.svelte';
  import Collapsible from '../design/Collapsible.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import DistStrip from './DistStrip.svelte';
  import NearVoices from './NearVoices.svelte';
  import VoiceMap from './VoiceMap.svelte';
  import VoiceQuality from './VoiceQuality.svelte';
  import PerceptionCard from './PerceptionCard.svelte';
  import Waveform from './Waveform.svelte';
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import ArrowLeftRight from '@lucide/svelte/icons/arrow-left-right';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Check from '@lucide/svelte/icons/check';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import ChevronLeft from '@lucide/svelte/icons/chevron-left';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import Download from '@lucide/svelte/icons/download';
  import Ellipsis from '@lucide/svelte/icons/ellipsis';
  import Info from '@lucide/svelte/icons/info';
  import MapIcon from '@lucide/svelte/icons/map';
  import Mic from '@lucide/svelte/icons/mic';
  import MicOff from '@lucide/svelte/icons/mic-off';
  import Minus from '@lucide/svelte/icons/minus';
  import Activity from '@lucide/svelte/icons/activity';
  import AudioWaveform from '@lucide/svelte/icons/audio-waveform';
  import SlidersVertical from '@lucide/svelte/icons/sliders-vertical';
  import Smartphone from '@lucide/svelte/icons/smartphone';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import Users from '@lucide/svelte/icons/users';
  import Volume2 from '@lucide/svelte/icons/volume-2';
  import Waves from '@lucide/svelte/icons/waves';
  import X from '@lucide/svelte/icons/x';

  let {
    id,
    reference,
    fresh = false,
    note = '',
    transient,
    status = 'none',
    place = 'this browser',
    ondelete,
    onnew,
  }: {
    id: string;
    reference: Reference | null;
    /** The page is the result of the recording that just ended. */
    fresh?: boolean;
    /** What could not be stored after a recording, if anything. */
    note?: string;
    /** A session that could not be stored (private mode): shown, but with no list, navigation or menu. */
    transient?: Session;
    /** The result of the recording that just ended: what is stored of it (the status line under the player). */
    status?: TakeStatus;
    /** The destination as written in a sentence. */
    place?: string;
    /** Delete pressed on the status line (the page then shows the session from memory until the delete is carried out). */
    ondelete?: (s: Session) => void;
    onnew: () => void;
  } = $props();

  // With a cloud destination the status line also says whether the take is in the cloud yet.
  let cloudSync = $state<TakeSync | null>(null);
  $effect(() => {
    void [driveUi.pending, driveUi.lastSyncAt, driveUi.error, driveUi.signedIn];
    const sid = id;
    if (!fresh || activeDestination(storageSettings).kind !== 'cloud') {
      cloudSync = null;
      return;
    }
    void takeSync(sid).then((v) => {
      if (sid === id) cloudSync = v;
    });
  });

  let sessions = $state<Session[] | null>(null); // newest first
  $effect(() => {
    void sessionsRev.n;
    void listSessions().then(
      (l) => (sessions = l),
      () => (sessions = []),
    );
  });
  const idx = $derived(sessions ? sessions.findIndex((s) => s.id === id) : -1);
  const session = $derived<Session | null>(
    transient ?? (idx >= 0 && sessions ? sessions[idx] : null),
  );
  const total = $derived(sessions?.length ?? 0);
  const latest = $derived(sessions?.[0] ?? null);
  const isLatest = $derived(idx === 0);
  // older and newer neighbours ("previous" is the older session)
  const older = $derived(
    sessions && idx >= 0 ? (sessions[idx + 1] ?? null) : null,
  );
  const newer = $derived(sessions && idx > 0 ? sessions[idx - 1] : null);
  const ordinal = $derived(total - idx);

  const EMPTY: Reference = {
    n: 0,
    f0: [],
    scale: [],
    lo: [],
    hi: [],
    label: [],
    corpus: [],
  };
  const dayOf = (iso: string, year = false) =>
    new Date(iso).toLocaleDateString(undefined, {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      ...(year || new Date(iso).getFullYear() !== new Date().getFullYear()
        ? { year: 'numeric' }
        : {}),
    });
  const shortDay = (iso: string) =>
    new Date(iso).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
    });
  const timeOf = (iso: string) =>
    new Date(iso).toLocaleTimeString(undefined, {
      hour: '2-digit',
      minute: '2-digit',
    });

  const cues = $derived(session?.result.cues);
  const tiles = $derived(
    session
      ? checkTiles(
          session.result,
          session.source === 'file' || !!session.sessionCheck,
        )
      : [],
  );
  const fine = $derived(tiles.filter((t) => t.status === 'ok').length);
  const notes = $derived(tiles.filter((t) => t.status === 'warn').length);
  const problems = $derived(
    session?.result.flags.filter((f) => f.level === 'problem').length ?? 0,
  );
  const checksWarn = $derived(
    problems > 0 || tiles.some((t) => t.status !== 'ok'),
  );
  const pitch = $derived(cues ? describePitch(cues) : null);
  const scaleText = $derived(cues ? describeScale(cues, reference) : null);
  const pitchVerdict = $derived(
    cues
      ? verdict(
          cues.f0MedianHz,
          groupBands(reference, 'F', 'f0'),
          groupBands(reference, 'M', 'f0'),
        )
      : null,
  );
  const scaleVerdict = $derived(
    cues
      ? verdict(
          cues.scale,
          groupBands(reference, 'F', 'scale'),
          groupBands(reference, 'M', 'scale'),
        )
      : null,
  );
  const VERDICT = {
    female: 'In the typical female range',
    male: 'In the typical male range',
    both: 'In both ranges',
    above: 'Above both ranges',
    below: 'Below both ranges',
    between: 'Between the two ranges',
  } as const;
  const marks = (v: keyof typeof VERDICT) => ({
    f: v === 'female' || v === 'both',
    m: v === 'male' || v === 'both',
  });
  const mapUser = $derived(
    cues
      ? {
          f0: cues.f0MedianHz,
          scale: cues.scale,
          f0Ci: cues.f0MedianCi,
          ci: cues.scaleCi,
        }
      : undefined,
  );

  // Compare: a past session with the latest, the latest with the one before it.
  let cmpOpen = $state(true);
  const cmp = $derived.by(() => {
    if (!session || !sessions || sessions.length < 2 || transient) return null;
    if (isLatest) {
      return older
        ? { from: older, to: session, label: 'Change since previous' }
        : null;
    }
    return latest
      ? { from: session, to: latest, label: 'Change to latest' }
      : null;
  });
  const cmpData = $derived(cmp ? compare(cmp.from, cmp.to) : null);
  const cmpReliable = $derived(!!cmpData?.scale.change?.reliable);
  const cmpOther = $derived(
    cmp ? (cmp.from === session ? cmp.to : cmp.from) : null,
  );
  const canToggle = $derived(!isLatest);
  const showCmp = $derived(cmp && (isLatest || cmpOpen));

  // Recording checks disclosure, opened by its summary or by the chip in the header.
  let checksOpen = $state(false);
  let checksEl: HTMLElement | undefined = $state();
  function toggleChecks() {
    checksOpen = !checksOpen;
    if (checksOpen)
      setTimeout(
        () =>
          checksEl?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' }),
        0,
      );
  }
  const TILE_ICON = {
    level: Volume2,
    clipping: Activity,
    noise: AudioWaveform,
    gate: MicOff,
    agc: SlidersVertical,
    band: Waves,
    isolation: Smartphone,
    creaky: AudioLines,
  } as const;

  // Menu and deletes.
  let confirm = $state<'session' | 'recording' | null>(null);
  let confirmOpen = $state(false);
  const ask = (k: 'session' | 'recording') => {
    confirm = k;
    confirmOpen = true;
  };
  async function doDelete() {
    const k = confirm;
    if (!k || !session) return;
    localPlayer.forget(session.id);
    confirmOpen = false;
    if (k === 'session') {
      await deleteSession(session.id);
      bumpSessions();
      location.hash = '#/progress';
    } else {
      await deleteAudio(session.id);
      bumpSessions();
    }
  }
  const downloadWav = () => (session ? downloadRecording(session) : undefined);

  let help = $state<'pitch' | 'resonance' | null>(null);
  let helpOpen = $state(false);
  const askHelp = (k: 'pitch' | 'resonance') => {
    help = k;
    helpOpen = true;
  };

  let prediction = $state<PredictionResult | null>(null);
  $effect(() => {
    const c = cues;
    if (c && fresh) void predictor.predict(c).then((p) => (prediction = p));
  });
  onMount(() => window.scrollTo({ top: 0 }));
  const source = $derived(
    session?.source === 'file' ? 'From a file' : 'Microphone',
  );
</script>

{#snippet help_btn(k: 'pitch' | 'resonance')}
  <button
    type="button"
    class="qbtn"
    aria-label="About {k}"
    onclick={() => askHelp(k)}
  >
    <CircleHelp size={18} aria-hidden="true" />
  </button>
{/snippet}

{#snippet sessnav()}
  <div class="sessnav" role="group" aria-label="Sessions">
    {#if older}
      <a
        class="navbtn"
        href="#/session/{older.id}"
        aria-label="Previous session, {dayOf(older.createdAt)}"
        title="Previous session, {dayOf(older.createdAt)}"
        data-testid="prev-session"
      >
        <ChevronLeft size={20} aria-hidden="true" />
      </a>
    {:else}
      <button
        type="button"
        class="navbtn"
        disabled
        aria-label="Previous session (none)"
      >
        <ChevronLeft size={20} aria-hidden="true" />
      </button>
    {/if}
    {#if newer}
      <a
        class="navbtn"
        href="#/session/{newer.id}"
        aria-label="Next session, {dayOf(newer.createdAt)}"
        title="Next session, {dayOf(newer.createdAt)}"
        data-testid="next-session"
      >
        <ChevronRight size={20} aria-hidden="true" />
      </a>
    {:else}
      <button
        type="button"
        class="navbtn"
        disabled
        aria-label="Next session (none)"
      >
        <ChevronRight size={20} aria-hidden="true" />
      </button>
    {/if}
  </div>
{/snippet}

{#snippet more()}
  <DropdownMenu.Root>
    <DropdownMenu.Trigger
      class="navbtn plain"
      aria-label="Session actions"
      data-testid="session-menu"
    >
      <Ellipsis size={20} aria-hidden="true" />
    </DropdownMenu.Trigger>
    <DropdownMenu.Portal>
      <DropdownMenu.Content class="menu" align="end" sideOffset={6}>
        <DropdownMenu.Item
          class="menu-item"
          disabled={!session?.audio}
          onSelect={downloadWav}
          data-testid="download-recording"
        >
          <Download size={16} aria-hidden="true" />Download recording (WAV)
        </DropdownMenu.Item>
        <DropdownMenu.Separator class="menu-sep" />
        <DropdownMenu.Item
          class="menu-item danger"
          disabled={!session?.audio}
          onSelect={() => ask('recording')}
          data-testid="delete-recording-only"
        >
          <MicOff size={16} aria-hidden="true" />Delete recording only…
        </DropdownMenu.Item>
        <DropdownMenu.Item
          class="menu-item danger"
          onSelect={() => ask('session')}
          data-testid="delete-this-session"
        >
          <Trash2 size={16} aria-hidden="true" />Delete session…
        </DropdownMenu.Item>
      </DropdownMenu.Content>
    </DropdownMenu.Portal>
  </DropdownMenu.Root>
{/snippet}

{#snippet checkchip()}
  <button
    type="button"
    class="chip"
    class:warn={checksWarn}
    aria-expanded={checksOpen}
    aria-controls="checks-panel"
    data-testid="checks-chip"
    onclick={toggleChecks}
  >
    {#if checksWarn}
      <TriangleAlert size={16} aria-hidden="true" class="tw" />
    {:else}
      <CircleCheck size={16} aria-hidden="true" class="tok" />
    {/if}
    {fine} of {tiles.length} {media.compact ? '' : 'checks '}fine
    <ChevronDown size={16} aria-hidden="true" class="muted" />
  </button>
{/snippet}

{#if sessions === null && !transient}
  <p class="muted" role="status">Loading…</p>
{:else if !session || !cues}
  <div class="stack" data-testid="session-missing">
    <h1>This session was not found</h1>
    <p class="muted">
      It may have been deleted, or it was saved in a different browser.
    </p>
    <div class="row">
      <Button variant="secondary" icon={ArrowLeft} href="#/progress"
        >Back to Progress</Button
      >
    </div>
  </div>
{:else}
  <div class="page-session" data-testid="session-page">
    {#if media.compact && !fresh && !transient}
      <div class="toprow">
        <a class="back" href="#/progress"
          ><ChevronLeft size={18} aria-hidden="true" />Progress</a
        >
        <span class="spacer"></span>
        {@render sessnav()}
        {@render more()}
      </div>
    {/if}
    <div class="pagehead">
      <div class="phead1">
        <div>
          {#if fresh}
            <div class="sub row">
              <span
                >{dayOf(session.createdAt)} · {timeOf(session.createdAt)} ·
                {source}</span
              >
            </div>
            <h1 data-testid="session-title">Your result today</h1>
          {:else}
            <div class="sub">
              {#if transient}
                {timeOf(session.createdAt)} · {source}
              {:else}
                Session {ordinal} of {total} · {timeOf(session.createdAt)} ·
                {source}
              {/if}
            </div>
            <h1 data-testid="session-title">{dayOf(session.createdAt)}</h1>
          {/if}
        </div>
        {#if !media.compact && !fresh && !transient}
          {@render sessnav()}
        {/if}
      </div>
      <span class="spacer"></span>
      <div class="right">
        <div class="acts">
          {@render checkchip()}
          {#if canToggle && cmp}
            <button
              type="button"
              class="chip tonal"
              aria-expanded={cmpOpen}
              aria-controls="cmp"
              onclick={() => (cmpOpen = !cmpOpen)}
              data-testid="compare-chip"
            >
              <ArrowLeftRight size={16} aria-hidden="true" />Compare with latest
            </button>
          {/if}
        </div>
        {#if fresh}
          {#if !media.compact}
            <Button
              variant="secondary"
              icon={Mic}
              onclick={onnew}
              title="Start a new session; this one stays saved"
              data-testid="new-recording"
              >New recording</Button
            >
          {/if}
        {:else if !media.compact && !transient}
          <Button
            variant="secondary"
            icon={ArrowLeft}
            href="#/progress"
            data-testid="back-progress"
            >Back to Progress</Button
          >
          {@render more()}
        {/if}
      </div>
    </div>

    {#if note}
      <p class="small muted" role="status" data-testid="saved-note">{note}</p>
    {/if}

    {#if showCmp && cmp && cmpData && cmpOther}
      <section
        class="cmp"
        id="cmp"
        aria-label={cmp.label}
        data-testid="compare"
      >
        <div class="h">
          {cmp.label}
          {#if media.compact}
            &nbsp;·&nbsp;
          {:else}
            <br />
          {/if}
          <span class="muted fw4">{dayOf(cmpOther.createdAt)}</span>
        </div>
        <div class="m" data-testid="compare-pitch">
          <AudioLines size={16} aria-hidden="true" class="ic" />
          {#if cmpData.pitch}
            <span
              >Pitch <b>{signed(cmpData.pitch.st, 1)} st</b></span
            >
            <span class="muted"
              >{cmpData.pitch.a.toFixed(0)} → {cmpData.pitch.b.toFixed(0)} Hz ·
              difference only</span
            >
          {:else}
            <span><b>Pitch not compared</b></span>
            <span class="muted"
              >Pitch could not be measured in one or both sessions.</span
            >
          {/if}
        </div>
        <div class="m" data-testid="compare-resonance">
          <Waves size={16} aria-hidden="true" class="ic" />
          <span
            >Resonance <b>{signed(cmpData.scale.rel)}%</b></span
          >
          <span class="muted"
            >{resPct(cmpData.scale.a)} → {fmtRes(cmpData.scale.b)} ·
            {
              cmpReliable
                ? 'larger than the usual measurement error'
                : 'small enough that it may be measurement error'
            }</span
          >
        </div>
      </section>
    {/if}

    {#if session.audio || memoryAudio.has(session.id)}
      <Waveform
        id={session.id}
        where={
          fresh
            ? status === 'both' || status === 'recording'
              ? `from ${place}`
              : 'temporary copy'
            : undefined
        }
      />
    {:else if transient}
      <!-- nothing is stored and the recording was not kept in memory: no player -->
    {:else}
      <section class="card noaudio" data-testid="no-recording">
        <span class="i"><MicOff size={20} aria-hidden="true" /></span>
        <span
          ><b>No recording saved.</b>
          <span class="muted"
            >The recording was deleted. The results below are still saved.</span
          ></span
        >
      </section>
    {/if}

    {#if fresh}
      <StatusLine
        {status}
        {place}
        sync={cloudSync}
        onretry={() => void syncNow({ interactive: true })}
        ondelete={() => session && ondelete?.(session)}
      />
    {/if}

    <div class="grid2">
      <section class="card metric" aria-labelledby="hp" data-testid="pitch">
        <div class="label" id="hp">
          <AudioLines size={16} aria-hidden="true" />Pitch<span
            class="spacer"
          ></span>
          {@render help_btn('pitch')}
        </div>
        {#if Number.isFinite(cues.f0MedianHz)}
          <div class="top">
            <span class="val num">{cues.f0MedianHz.toFixed(0)}</span
            ><span class="unit">Hz</span>
            <span class="pillval" title="Nearest note"
              >{noteName(cues.f0MedianHz)}</span
            >
            <span class="spacer"></span>
            {#if pitchVerdict}
              <span
                class="verdict"
                class:f={pitchVerdict === 'female'}
                class:m={pitchVerdict === 'male'}
              >
                {#if marks(pitchVerdict).f}
                  <span class="mk f"></span>
                {/if}
                {#if marks(pitchVerdict).m}
                  <span class="mk m"></span>
                {/if}
                {VERDICT[pitchVerdict]}
              </span>
            {/if}
          </div>
          <div class="ci num">
            {#if cues.f0MedianCi}
              95% range {cues.f0MedianCi[0].toFixed(0)}–{
              cues.f0MedianCi[1].toFixed(0)} Hz ·
            {/if}
            highest 10% above {cues.f0P90Hz.toFixed(0)} Hz
          </div>
          <div class="strip">
            <DistStrip
              metric="f0"
              {reference}
              value={cues.f0MedianHz}
              ci={cues.f0MedianCi}
              p90={cues.f0P90Hz}
              labels
              label="Pitch"
              female={groupBands(reference, 'F', 'f0')}
              male={groupBands(reference, 'M', 'f0')}
            />
          </div>
        {:else}
          <p class="miss" data-testid="pitch-missing">{pitch?.headline}</p>
          <p class="muted">{pitch?.line}</p>
        {/if}
      </section>
      <section class="card metric" aria-labelledby="hr" data-testid="resonance">
        <div class="label" id="hr">
          <Waves size={16} aria-hidden="true" />Resonance<span
            class="spacer"
          ></span>
          {@render help_btn('resonance')}
        </div>
        <div class="top">
          <span class="val num">{resPct(cues.scale)}</span
          ><span class="unit">%</span>
          <span class="spacer"></span>
          {#if scaleVerdict}
            <span
              class="verdict"
              class:f={scaleVerdict === 'female'}
              class:m={scaleVerdict === 'male'}
            >
              {#if marks(scaleVerdict).f}
                <span class="mk f"></span>
              {/if}
              {#if marks(scaleVerdict).m}
                <span class="mk m"></span>
              {/if}
              {VERDICT[scaleVerdict]}
            </span>
          {/if}
        </div>
        <div class="ci num">
          95% range {resPct(cues.scaleCi[0])}–{resPct(cues.scaleCi[1])} % ·
          100 % is the reference
        </div>
        <div class="strip">
          <DistStrip
            metric="scale"
            {reference}
            value={cues.scale}
            ci={cues.scaleCi}
            labels
            label="Resonance"
            female={groupBands(reference, 'F', 'scale')}
            male={groupBands(reference, 'M', 'scale')}
          />
        </div>
      </section>
    </div>

    <PerceptionCard {session} {onnew} />

    {#if sessions}
      <VoiceQuality {session} {sessions} />
    {/if}

    <div class="grid2">
      <section class="card" aria-labelledby="hm">
        <div class="card-head">
          <span class="ico"><MapIcon size={18} aria-hidden="true" /></span>
          <h2 id="hm">{fresh ? 'Where you are' : 'Where this session is'}</h2>
          <span class="spacer"></span>
          <a
            class="explore"
            href={transient ? '#/map' : `#/map?session=${session.id}`}
            data-testid="explore-map"
            >Explore map<ArrowUpRight size={16} aria-hidden="true"
          /></a>
        </div>
        <VoiceMap
          reference={reference ?? EMPTY}
          user={mapUser}
          variant="preview"
          href={transient ? '#/map' : `#/map?session=${session.id}`}
          youLabel={fresh ? 'You' : shortDay(session.createdAt)}
        />
        <div class="legend">
          <span><span class="mk f"></span>Female</span>
          <span><span class="mk m"></span>Male</span>
          <span
            ><span class="mk you"></span>&nbsp;{
            fresh ? 'You' : shortDay(session.createdAt)}, 95% range</span
          >
        </div>
      </section>
      {#if reference && Number.isFinite(cues.f0MedianHz)}
        <NearVoices
          {reference}
          f0={cues.f0MedianHz}
          scale={cues.scale}
          sessionId={session.id}
          title={fresh ? 'Voices near you' : 'Voices near this session'}
        />
      {:else}
        <section class="card near-empty">
          <div class="card-head">
            <span class="ico"><Users size={18} aria-hidden="true" /></span>
            <h2>{fresh ? 'Voices near you' : 'Voices near this session'}</h2>
          </div>
          <p class="muted">
            Voices near yours cannot be shown because your pitch was not
            measured.
          </p>
        </section>
      {/if}
    </div>

    <details
      class="disc"
      id="checks-panel"
      bind:open={checksOpen}
      bind:this={checksEl}
      data-testid="checks"
    >
      <summary>
        {#if checksWarn}
          <TriangleAlert size={20} aria-hidden="true" class="tw" />
        {:else}
          <CircleCheck size={20} aria-hidden="true" class="tok" />
        {/if}
        Recording checks
        <Badge kind="ok">{fine} fine</Badge>
        {#if notes + (problems > notes ? problems - notes : 0) > 0}
          <Badge kind="warn"
            >{Math.max(notes, problems)}
            {Math.max(notes, problems) === 1 ? 'note' : 'notes'}</Badge
          >
        {/if}
        <span class="chev"><ChevronDown size={20} aria-hidden="true" /></span>
      </summary>
      <div class="body">
        <ul class="checks">
          {#each tiles as t (t.id)}
            {@const Ic = TILE_ICON[t.id as keyof typeof TILE_ICON]}
            <li class="chk {t.status}" data-testid="check-{t.id}">
              <Ic size={16} aria-hidden="true" />{t.label}
              <span class="s num">{t.value}</span>
              {#if t.status === 'ok'}
                <Check size={16} aria-hidden="true" class="tok" />
                <span class="sr-only">fine</span>
              {:else if t.status === 'warn'}
                <TriangleAlert size={16} aria-hidden="true" class="tw" />
                <span class="sr-only">needs a look</span>
              {:else}
                <Minus size={16} aria-hidden="true" />
              {/if}
            </li>
          {/each}
        </ul>
        {#each session.result.flags as f (f.id)}
          <div class="fix" data-testid="flag-{f.id}">
            <Info size={18} aria-hidden="true" class="tw" />
            <div>
              <b>{f.title}</b>
              {#if f.fix}
                <span class="muted"> {f.fix}</span>
              {/if}
              {#if f.effect}
                <span class="muted"> {f.effect}</span>
              {/if}
            </div>
          </div>
        {/each}
        <p class="small muted">
          These checks are still being tested and may change.
        </p>
      </div>
    </details>

    {#if fresh}
      <div class="grid2 last">
        <section class="soon" data-testid="prediction">
          <Users size={20} aria-hidden="true" />
          <div>
            <b>How listeners may hear you</b>
            <div class="small muted">
              {
                prediction?.status === 'unavailable'
                  ? 'Not available yet'
                  : prediction
                    ? prediction.explanation
                    : 'Not available yet'
              }
            </div>
          </div>
        </section>
        <Collapsible title="How are these measured?" icon={CircleHelp}>
          <p>
            The app finds each vowel in your reading and measures how it
            resonates. It compares this with typical values measured from the
            comparison voices. The resonance number is the average ratio over
            all vowels. Pitch is measured across the whole recording. Everything
            is done in your browser. Nothing is uploaded.
          </p>
          <p>{describeQuality(session.result.passage)}</p>
          <p>
            The comparison voices are {reference?.n ?? 0} recordings from two
            public collections (LibriSpeech and VCTK). Female and Male are the
            labels those collections give. A person may describe themselves
            differently.
          </p>
          <p>
            Voice clips: LibriSpeech (Panayotov et al., 2015) and VCTK
            (Yamagishi et al., University of Edinburgh), both
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a
            >. Clips are loudness-normalised and re-encoded.
          </p>
        </Collapsible>
      </div>
    {/if}

    {#if media.compact && !fresh && !transient}
      <Button
        variant="secondary"
        size="lg"
        icon={ArrowLeft}
        href="#/progress"
        data-testid="back-progress"
        >Back to Progress</Button
      >
    {/if}
    {#if media.compact && fresh}
      <Button
        variant="secondary"
        size="lg"
        icon={Mic}
        onclick={onnew}
        title="Start a new session; this one stays saved"
        data-testid="new-recording"
        >New recording</Button
      >
    {/if}
  </div>
{/if}

<Dialog.Root bind:open={helpOpen}>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="dialog" data-testid="help-dialog">
      <Dialog.Title class="dialog-title"
        >{help === 'pitch' ? 'About pitch' : 'About resonance'}</Dialog.Title
      >
      <Dialog.Description class="muted">
        {help === 'pitch' ? pitch?.detail : scaleText?.detail}
      </Dialog.Description>
      <Dialog.Close class="btn primary dialog-close">
        <X size={18} aria-hidden="true" />Close
      </Dialog.Close>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<ConfirmDialog
  bind:open={confirmOpen}
  title={
    confirm === 'session' ? 'Delete this session?' : 'Delete this recording?'
  }
  body={
    confirm === 'session'
      ? `${session ? dayOf(session.createdAt, true) : ''}: its numbers${session?.audio ? ' and its recording' : ''} are deleted from this browser. You cannot undo this.`
      : `The recording of ${session ? dayOf(session.createdAt, true) : ''} is deleted from this browser. Its numbers are kept, but the session cannot be measured again when the app is updated. You cannot undo this.`
  }
  confirm={confirm === 'session' ? 'Delete session' : 'Delete recording'}
  cancel={confirm === 'session' ? 'Keep session' : 'Keep recording'}
  onconfirm={doDelete}
  testid="confirm-session-delete"
/>

<style>
  .page-session {
    display: flex;
    flex-direction: column;
    gap: var(--sp-6);
  }
  .spacer {
    flex: 1;
  }
  .small {
    font-size: var(--fs-sm);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .fw4 {
    font-weight: var(--fw-regular, 400);
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    flex-wrap: wrap;
  }
  .pagehead {
    display: flex;
    align-items: flex-end;
    gap: var(--sp-4);
    flex-wrap: wrap;
  }
  .pagehead h1 {
    display: block;
    margin: 0;
    font-size: var(--fs-2xl);
  }
  .sub {
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
  .phead1 {
    display: flex;
    align-items: flex-end;
    gap: var(--sp-4);
  }
  .right {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--sp-2) var(--sp-4);
    margin-left: auto;
  }
  .acts {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
  }
  .toprow {
    display: flex;
    align-items: center;
    gap: var(--sp-1);
  }
  .back {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-1);
    min-height: var(--touch);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    text-decoration: none;
  }
  .sessnav {
    display: flex;
    gap: var(--sp-1);
    align-self: center;
  }
  :global(.navbtn) {
    display: inline-grid;
    place-items: center;
    width: var(--touch);
    height: var(--touch);
    padding: 0;
    border: 1px solid var(--border);
    border-radius: var(--r-full);
    background: var(--surface);
    color: var(--text);
    cursor: pointer;
    text-decoration: none;
  }
  :global(.navbtn.plain) {
    border-color: transparent;
    background: transparent;
    color: var(--text-muted);
  }
  :global(.navbtn:hover:not(:disabled)) {
    background: var(--surface-2);
  }
  :global(.navbtn:disabled) {
    color: var(--text-muted);
    opacity: 0.45;
    cursor: default;
  }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: var(--touch);
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    border: 1px solid var(--ok);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
    cursor: pointer;
    white-space: nowrap;
  }
  .chip:hover {
    background: var(--surface-2);
  }
  .chip.warn {
    border-color: var(--warn);
  }
  .chip.tonal {
    background: var(--accent-soft);
    border-color: var(--accent);
  }
  .chip :global(.tok),
  .disc :global(.tok) {
    color: var(--ok);
  }
  .chip :global(.tw),
  .disc :global(.tw) {
    color: var(--warn);
  }
  .chip :global(.muted) {
    color: var(--text-muted);
  }
  .wide-only {
    display: inline;
  }
  .narrow-only {
    display: none;
  }
  .cmp {
    display: grid;
    grid-template-columns: auto 1fr 1fr;
    gap: var(--sp-2) var(--sp-6);
    align-items: center;
    padding: var(--sp-3) var(--sp-5);
    background: var(--surface-2);
    border-radius: var(--r-lg);
    font-size: var(--fs-sm);
  }
  .cmp .h {
    font-weight: var(--fw-semibold);
  }
  .cmp .m {
    display: flex;
    align-items: baseline;
    gap: var(--sp-2);
    flex-wrap: wrap;
  }
  .cmp .m :global(.ic) {
    color: var(--text-muted);
    align-self: center;
  }
  .cmp b {
    font-variant-numeric: tabular-nums;
  }
  .noaudio {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-3) var(--sp-5);
    font-size: var(--fs-sm);
  }
  .noaudio .i {
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: var(--r-full);
    background: var(--surface-2);
    color: var(--text-muted);
    flex: none;
  }
  .grid2 {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: var(--sp-5);
    align-items: stretch;
  }
  .metric {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
  }
  .label {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    font-weight: var(--fw-semibold);
    color: var(--text-muted);
    font-size: var(--fs-sm);
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }
  .qbtn {
    display: inline-grid;
    place-items: center;
    width: 32px;
    height: 32px;
    margin: -6px -8px;
    padding: 0;
    border: 0;
    border-radius: var(--r-full);
    background: none;
    color: var(--text-muted);
    cursor: pointer;
  }
  /* 32 px drawn, 44 px to hit (touch target) */
  .qbtn {
    position: relative;
  }
  .qbtn::after {
    content: "";
    position: absolute;
    inset: -6px;
  }
  .qbtn:focus-visible,
  .chip:focus-visible,
  :global(.navbtn:focus-visible),
  .explore:focus-visible,
  .back:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
  .qbtn:hover {
    background: var(--surface-2);
    color: var(--text);
  }
  .top {
    display: flex;
    align-items: baseline;
    gap: var(--sp-2);
    flex-wrap: wrap;
  }
  .val {
    font-family: var(--font-display);
    font-size: var(--fs-4xl);
    font-weight: var(--fw-semibold);
    line-height: 1;
    letter-spacing: -0.03em;
  }
  .unit {
    font-size: var(--fs-lg);
    color: var(--text-muted);
    font-weight: var(--fw-medium);
  }
  .pillval {
    display: inline-flex;
    align-items: center;
    height: 26px;
    padding: 0 var(--sp-2);
    border-radius: var(--r-sm);
    background: var(--surface-2);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .verdict {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    color: var(--text-muted);
  }
  .verdict.f {
    color: var(--female-text);
  }
  .verdict.m {
    color: var(--male-text);
  }
  .ci {
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .miss {
    margin: 0;
    font-weight: var(--fw-semibold);
  }
  .strip {
    min-width: 0;
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-3);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .ico {
    display: grid;
    color: var(--text-muted);
  }
  .explore {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-1);
    min-height: var(--touch);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    text-decoration: none;
  }
  .legend {
    display: flex;
    gap: var(--sp-4);
    flex-wrap: wrap;
    align-items: center;
    margin-top: var(--sp-2);
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .legend > span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .mk {
    display: inline-block;
    flex: none;
  }
  .mk.f {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--female);
  }
  .mk.m {
    width: 0;
    height: 0;
    border-left: 6px solid transparent;
    border-right: 6px solid transparent;
    border-bottom: 10px solid var(--male);
  }
  .mk.you {
    width: 10px;
    height: 10px;
    background: var(--you);
    transform: rotate(45deg);
    box-shadow:
      0 0 0 2px var(--you-ring),
      0 0 0 5px var(--you-halo);
  }
  .disc {
    border: 1px solid var(--border);
    border-radius: var(--r-lg);
    background: var(--surface);
  }
  .disc > summary {
    list-style: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--sp-3);
    row-gap: var(--sp-1);
    min-height: 52px;
    padding: var(--sp-2) var(--sp-4);
    border-radius: var(--r-lg);
    cursor: pointer;
    font-weight: var(--fw-semibold);
  }
  .disc > summary::-webkit-details-marker {
    display: none;
  }
  .disc > summary:hover {
    background: var(--surface-2);
  }
  .chev {
    display: inline-flex;
    margin-left: auto;
    color: var(--text-muted);
    transition: transform var(--dur-base) var(--ease-standard);
  }
  .disc[open] .chev {
    transform: rotate(180deg);
  }
  .body {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
    padding: 0 var(--sp-4) var(--sp-4);
  }
  .checks {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: var(--sp-2);
  }
  .chk {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    padding: var(--sp-2) var(--sp-3);
    border-radius: var(--r-md);
    background: var(--surface-2);
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
  }
  .chk .s {
    margin-left: auto;
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .chk.warn {
    background: var(--warn-soft);
  }
  .chk.skip {
    color: var(--text-muted);
  }
  .chk :global(.tok) {
    color: var(--ok);
  }
  .chk :global(.tw) {
    color: var(--warn);
  }
  .fix {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
    padding: var(--sp-3);
    border-left: 3px solid var(--warn);
    background: var(--surface-2);
    border-radius: 0 var(--r-sm) var(--r-sm) 0;
    font-size: var(--fs-sm);
  }
  .fix :global(.tw) {
    color: var(--warn);
    flex: none;
  }
  .last {
    align-items: start;
  }
  .soon {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-5);
    border: 1px dashed var(--border-strong);
    border-radius: var(--r-lg);
    color: var(--text-muted);
  }
  .soon b {
    color: var(--text);
  }
  :global(.menu-item.danger) {
    color: var(--danger);
  }
  :global(.menu-item[data-disabled]) {
    color: var(--text-muted);
    opacity: 0.6;
  }
  @media (max-width: 1100px) {
    .checks {
      grid-template-columns: 1fr 1fr;
    }
  }
  @media (max-width: 899px) {
    .grid2 {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  @media (max-width: 639px) {
    .checks {
      grid-template-columns: 1fr;
    }
    .pagehead {
      gap: var(--sp-3);
    }
    .pagehead > .spacer {
      display: none;
    }
    .right {
      margin-left: 0;
      width: 100%;
      justify-content: flex-start;
    }
    .phead1 {
      width: 100%;
    }
    .phead1 > div {
      flex: 1;
    }
    .cmp {
      grid-template-columns: 1fr;
      padding: var(--sp-3) var(--sp-4);
    }
    .cmp .m .muted {
      flex-basis: 100%;
      padding-left: 24px;
    }
    .wide-only {
      display: none;
    }
    .narrow-only {
      display: inline;
    }
    .val {
      font-size: var(--fs-3xl);
    }
  }
</style>
