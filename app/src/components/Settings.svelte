<script lang="ts">
  // Settings (design v3 step 7, `docs/design/mockups/settings.html`): appearance, your data (what is stored, export,
  // import, delete), the measurement method, about and credits. Every destructive action asks first and says what
  // happened in a toast.
  import { onMount, untrack } from 'svelte';
  import SunMoon from '@lucide/svelte/icons/sun-moon';
  import Monitor from '@lucide/svelte/icons/monitor';
  import Sun from '@lucide/svelte/icons/sun';
  import Moon from '@lucide/svelte/icons/moon';
  import Download from '@lucide/svelte/icons/download';
  import Upload from '@lucide/svelte/icons/upload';
  import FileUp from '@lucide/svelte/icons/file-up';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Gauge from '@lucide/svelte/icons/gauge';
  import Info from '@lucide/svelte/icons/info';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import Users from '@lucide/svelte/icons/users';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import Button from '../design/Button.svelte';
  import Segmented from '../design/Segmented.svelte';
  import Switch from '../design/Switch.svelte';
  import Ear from '@lucide/svelte/icons/ear';
  import FlaskConical from '@lucide/svelte/icons/flask-conical';
  import { perception, setPerception } from '../lib/perceptionStore.svelte';
  import StorageDecisions from './StorageDecisions.svelte';
  import DeleteEverythingDialog from './DeleteEverythingDialog.svelte';
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import Cloud from '@lucide/svelte/icons/cloud';
  import CloudCheck from '@lucide/svelte/icons/cloud-check';
  import CloudUpload from '@lucide/svelte/icons/cloud-upload';
  import CloudOff from '@lucide/svelte/icons/cloud-off';
  import LogOut from '@lucide/svelte/icons/log-out';
  import GitFork from '@lucide/svelte/icons/git-fork';
  import LoaderCircle from '@lucide/svelte/icons/loader-circle';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import History from '@lucide/svelte/icons/history';
  import { AlertDialog } from 'bits-ui';
  import Unplug from '@lucide/svelte/icons/unplug';
  import WifiOff from '@lucide/svelte/icons/wifi-off';
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import FolderLock from '@lucide/svelte/icons/folder-lock';
  import HardDriveDownload from '@lucide/svelte/icons/hard-drive-download';
  import Badge from '../design/Badge.svelte';
  import { isFramed } from '../lib/framed';
  import { hasToken, loadGis } from '../lib/drive/gis';
  import { isDriveError } from '../lib/drive/errors';
  import { updateDriveState } from '../lib/drive/state';
  import { driveUi, refreshDriveUi, syncView } from '../lib/drive/store.svelte';
  import {
    clearAudioCache,
    deleteDriveData,
    deleteItem,
    dismissConflicts,
    deleteRemoteRecordings,
    fetchRemote,
    keepHere,
    moveAllToDrive,
    recordingOnlyInDrive,
    remoteItems,
    signIn,
    signOut,
    syncNow,
  } from '../lib/drive/destination';
  import { MAX_IMPORT_BYTES } from '../lib/drive/validate';
  import { encodeWav, STORE_RATE } from '../lib/pcm';
  import { registeredDestinations } from '../lib/destination';
  import { storageSettings, updateSettings } from '../lib/settingsStore.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import type { Theme } from '../design/theme';
  import { downloadExport } from '../lib/download';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { METHOD_VERSION } from '../lib/method';
  import { formatBytes } from '../lib/pcm';
  import { deleteAllVocalotlData, ownedSummary } from '../lib/reset';
  import { bumpSessions, sessionsRev } from '../lib/sessionsStore.svelte';
  import { importGoal } from '../lib/goalStore.svelte';
  import {
    deleteAllAudio,
    importSessions,
    listSessions,
    parseExportFull,
    storageStats,
    type Session,
    type StorageStats,
  } from '../lib/storage';

  let {
    theme,
    onTheme,
    onMessage,
    version,
  }: {
    theme: Theme;
    onTheme: (t: Theme) => void;
    onMessage: (m: string, kind?: 'error') => void;
    version: string;
  } = $props();

  const THEMES = [
    { id: 'auto', label: 'System', icon: Monitor },
    { id: 'light', label: 'Light', icon: Sun },
    { id: 'dark', label: 'Dark', icon: Moon },
  ];
  const themeNote = $derived(
    theme === 'auto' ? 'Same as your device' : `Always ${theme}`,
  );

  // The two switches: turning one off only stops new saving; what is already saved stays until it is deleted below.
  function setKeep(k: 'keepRecordings' | 'keepProgress', on: boolean) {
    updateSettings({ [k]: on });
    if (!on)
      onMessage(
        k === 'keepRecordings'
          ? 'Saved recordings stay until you delete them.'
          : 'Saved results stay until you delete them.',
      );
  }

  let sessions = $state<Session[]>([]);
  let stats = $state<StorageStats | null>(null);
  async function refresh() {
    try {
      sessions = await listSessions();
      stats = await storageStats();
    } catch {
      stats = null; // storage unavailable (private mode): the rows say so below
    }
  }
  onMount(refresh);
  // a change made elsewhere (an import) refreshes the numbers
  $effect(() => {
    void sessionsRev.n;
    void refresh();
  });

  const size = (n: number) => {
    if (n <= 0) return '0 MB';
    if (n >= 1024 ** 3) return `${(n / 1024 ** 3).toFixed(1)} GB`;
    return formatBytes(n);
  };
  const plural = (n: number, one: string, many = `${one}s`) =>
    `${n} ${n === 1 ? one : many}`;
  // export
  let withRecordings = $state(false);
  async function doExport() {
    const n = await downloadExport(withRecordings);
    onMessage(
      n
        ? `Exported ${plural(n, 'session')}${withRecordings && stats?.recordings ? ' with recordings' : ''}.`
        : 'There are no sessions to export yet.',
    );
  }

  // import
  let fileInput: HTMLInputElement | undefined = $state();
  async function upload(e: Event) {
    const input = e.target as HTMLInputElement;
    const f = input.files?.[0];
    if (!f) return;
    try {
      if (f.size > MAX_IMPORT_BYTES)
        throw new Error('This file is too large to import.');
      const {
        sessions: items,
        recordings,
        recordingOnly,
        goal,
      } = parseExportFull(await f.text());
      const n = await importSessions(items, recordings, recordingOnly);
      importGoal(goal);
      onMessage(
        `Imported ${n} new ${n === 1 ? 'session' : 'sessions'}${recordings.length ? ' with recordings' : ''}.`,
      );
      bumpSessions();
    } catch (err) {
      onMessage(
        err instanceof Error
          ? err.message
          : 'Import failed. Choose a Vocalotl export file.',
        'error',
      );
    }
    input.value = '';
  }

  // delete recordings only
  let recOpen = $state(false);
  const recInfo = $derived(
    stats
      ? `${plural(stats.recordings, 'recording')}, ${size(stats.recordingBytes)}`
      : '',
  );
  function askRecordings() {
    if (!stats?.recordings) {
      onMessage('There are no recordings to delete.');
      return;
    }
    recOpen = true;
  }
  async function deleteRecordings() {
    const n = await deleteAllAudio();
    for (const s of sessions) localPlayer.forget(s.id);
    localPlayer.stop();
    recOpen = false;
    onMessage(`Deleted ${plural(n, 'recording')}. Your results are kept.`);
    bumpSessions();
  }

  // delete everything: a full reset of all Vocalotl data in this browser (lib/reset.ts lists what that is)
  let allOpen = $state(false);
  let owned = $state<Awaited<ReturnType<typeof ownedSummary>> | null>(null);
  const allInfo = $derived(
    stats
      ? `${plural(stats.sessions, 'session')}, ${plural(stats.recordings, 'recording')}`
      : '',
  );
  async function askEverything() {
    owned = await ownedSummary();
    if (
      !stats?.sessions &&
      !owned.localKeys.length &&
      !owned.listening &&
      !driveUi.linked
    ) {
      onMessage('There is no data to delete.');
      return;
    }
    // the Google sign-in script is loaded now, so that signing in from the confirm click is not held up
    if (driveUi.linked && !hasToken()) void loadGis().catch(() => {});
    allOpen = true;
  }
  async function wipe() {
    const hadDrive = driveUi.linked;
    if (hadDrive) {
      // Google first: it needs the network and a token, and nothing is deleted if it cannot get them
      try {
        if (!navigator.onLine)
          throw new Error('You are offline. Nothing was deleted.');
        if (!hasToken()) await signIn();
      } catch (e) {
        allOpen = false;
        onMessage(
          isDriveError(e) && e.kind !== 'script'
            ? 'Sign in with Google to delete your cloud data too. Nothing was deleted.'
            : e instanceof Error
              ? e.message
              : 'Nothing was deleted.',
        );
        return;
      }
    }
    const n = await deleteAllVocalotlData();
    for (const s of sessions) localPlayer.forget(s.id);
    localPlayer.stop();
    clearAudioCache();
    onTheme('auto');
    allOpen = false;
    let note = '';
    if (hadDrive) {
      try {
        await deleteDriveData();
      } catch (e) {
        // keep the link, so that Delete everything can be tried again
        updateDriveState((st) => {
          st.linked = true;
        });
        note = ` ${e instanceof Error ? e.message : 'Google Drive was not emptied.'} Try again.`;
      }
    }
    await refreshDriveUi();
    onMessage(`Deleted ${plural(n, 'session')} and all recordings.${note}`);
    bumpSessions();
  }

  // --- Google Drive (design: docs/design/mockups/settings-data.html, settings-sync.html, settings-delete.html)
  const cloud = registeredDestinations().find((d) => d.kind === 'cloud');
  const framed = isFramed();
  onMount(() => {
    if (cloud) void refreshDriveUi();
  });
  $effect(() => {
    void sessionsRev.n;
    if (cloud) void refreshDriveUi();
  });
  const SYNC_ICON = { ok: CloudCheck, pending: CloudUpload, failed: CloudOff, reconnect: Unplug, offline: WifiOff };
  const driveSignedOut = $derived(driveUi.signedOut);
  const view = $derived(syncView());
  const SyncIcon = $derived(SYNC_ICON[view.key]);
  let driveBusy = $state(false);
  let showDetails = $state(false);
  // a click that needs Google: sign in first when this page holds no token; errors are said in a toast
  async function withDrive<T>(f: () => Promise<T>): Promise<T | undefined> {
    driveBusy = true;
    try {
      if (!hasToken()) await signIn();
      return await f();
    } catch (e) {
      onMessage(e instanceof Error ? e.message : 'Google Drive did not answer.', 'error');
    } finally {
      driveBusy = false;
      await refreshDriveUi();
    }
  }
  async function doSync() {
    const r = await syncNow({ interactive: true });
    if (r === 'needs-sign-in') onMessage('Sign in with Google to continue.');
  }
  async function doMove() {
    const r = await moveAllToDrive();
    onMessage(r === 'done' ? 'Moved to Google Drive.' : 'Not moved yet. Sync again when you are signed in.');
    bumpSessions();
  }
  const moveText = $derived.by(() => {
    const { sessions: s, recordings: r } = driveUi.movable;
    const parts = [r ? plural(r, 'recording') : '', s ? plural(s, 'session') : ''].filter(Boolean);
    return `Move ${parts.join(' and ')} to Google Drive`;
  });
  const showMove = $derived(
    storageSettings.destinationId === 'drive' &&
      !driveUi.moveDeclined &&
      driveUi.movable.sessions + driveUi.movable.recordings > 0,
  );

  // Saved copies: what is in Drive, newest first, with Download and Delete for each
  let viewOpen = $state(false);
  let items = $state<Awaited<ReturnType<typeof remoteItems>> | null>(null);
  let loadError = $state(false);
  let showAll = $state(false);
  const SHOWN = 6;
  async function loadItems(quiet = false) {
    loadError = false;
    if (!quiet) items = null; // Refresh and Retry show "Loading"
    const got = await withDrive(remoteItems);
    if (got === undefined) loadError = true;
    else items = got;
  }
  async function toggleView() {
    viewOpen = !viewOpen;
    if (viewOpen) {
      showAll = false;
      await loadItems();
    }
  }
  const whenOf = (id: string) => {
    const s = sessions.find((x) => x.id === id);
    return s ? Date.parse(s.createdAt) : 0;
  };
  const sorted = $derived(
    items ? [...items].sort((a, b) => whenOf(b.id) - whenOf(a.id)) : [],
  );
  const shown = $derived(showAll ? sorted : sorted.slice(0, SHOWN));
  const totalBytes = $derived(sorted.reduce((n, x) => n + x.bytes, 0));
  const dayText = (id: string) => {
    const s = sessions.find((x) => x.id === id);
    return s
      ? new Date(s.createdAt).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
      : id.slice(0, 8);
  };
  const saveBlob = (blob: Blob, name: string) => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  async function downloadItem(kind: 'progress' | 'recording', id: string) {
    const bytes = await withDrive(() => fetchRemote(kind, id));
    if (!bytes) return;
    if (kind === 'progress')
      saveBlob(new Blob([bytes as BlobPart], { type: 'application/json' }), `vocalotl-session-${id}.json`);
    else {
      const pcm = new Int16Array(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
      const rate = sessions.find((x) => x.id === id)?.audio?.rate ?? STORE_RATE;
      saveBlob(new Blob([encodeWav(pcm, rate) as BlobPart], { type: 'audio/wav' }), `vocalotl-recording-${id}.wav`);
    }
  }
  // Delete in the list removes the Drive copy only, and always asks: "Stays on this device." (a recording that exists only
  // in Drive says it is the only copy).
  let driveDelOpen = $state(false);
  let driveDel = $state<{ kind: 'progress' | 'recording'; id: string; only: boolean } | null>(null);
  async function deleteOne(kind: 'progress' | 'recording', id: string) {
    driveDel = { kind, id, only: kind === 'recording' && (await recordingOnlyInDrive(id)) };
    driveDelOpen = true;
  }
  async function doDeleteOne(kind: 'progress' | 'recording', id: string) {
    const ok = await withDrive(async () => {
      await deleteItem(kind, id);
      return true;
    });
    if (!ok) return;
    localPlayer.forget(id);
    bumpSessions();
    await loadItems(true);
    onMessage(kind === 'recording' ? 'Deleted the recording from Drive.' : 'Deleted from Drive.');
  }
  // keep the list current after a change elsewhere (a sync, a delete of recordings)
  $effect(() => {
    void sessionsRev.n;
    untrack(() => {
      if (viewOpen && items !== null) void loadItems(true);
    });
  });

  // Conflict notice: the items named, dismissed with "Got it"
  const conflictNames = $derived(
    driveUi.conflictIds
      .map((id) => sessions.find((x) => x.id === id))
      .filter((x): x is Session => !!x)
      .map((x) => `Session ${new Date(x.createdAt).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}`),
  );

  // Sign out: a dialog only when items are waiting
  let outOpen = $state(false);
  function askSignOut() {
    if (driveUi.pending > 0) outOpen = true;
    else void doSignOut();
  }
  const waitingText = $derived.by(() => {
    const { sessions: s, recordings: r } = driveUi.pendingParts;
    return [s ? plural(s, 'session') : '', r ? plural(r, 'recording') : ''].filter(Boolean).join(', ');
  });
  async function syncFromDialog() {
    outOpen = false;
    await doSync();
  }

  // Delete: recordings in Drive; Sign out
  let cloudRecOpen = $state(false);
  async function deleteCloudRecordings() {
    cloudRecOpen = false;
    const n = await withDrive(deleteRemoteRecordings);
    if (n === undefined) return;
    for (const s of sessions) localPlayer.forget(s.id);
    clearAudioCache();
    onMessage(`Deleted ${plural(n, 'recording')} from Google Drive. Your results are kept.`);
    bumpSessions();
    if (viewOpen) await loadItems(true);
  }
  async function doSignOut() {
    outOpen = false;
    await signOut();
    clearAudioCache();
    viewOpen = false;
    onMessage('Signed out. Drive copies stay.');
  }
</script>

<div class="set" data-testid="settings">
  <header class="pagehead"><h1>Settings</h1></header>

  <section class="card group" aria-labelledby="g-appearance">
    <h2 id="g-appearance">Appearance</h2>
    <div class="srow">
      <span class="ic"><SunMoon size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Theme</b><span>{themeNote}</span>
      </div>
      <Segmented
        label="Theme"
        options={THEMES}
        bind:value={() => theme, (v) => onTheme(v as Theme)}
      />
    </div>
  </section>

  <h2 class="sr-only">Your data</h2>
  <StorageDecisions
    compact
    bind:keepRecordings={() => storageSettings.keepRecordings,
    (v) => setKeep('keepRecordings', v)}
    bind:keepProgress={() => storageSettings.keepProgress,
    (v) => setKeep('keepProgress', v)}
    bind:destinationId={() => storageSettings.destinationId,
    (v) => updateSettings({ destinationId: v })}
    destinations={registeredDestinations()}
    idPrefix="set"
  />


  {#if cloud && driveUi.linked}
    <section class="card group" aria-labelledby="g-drive" data-testid="drive-group">
      <h2 id="g-drive">{cloud.displayName}</h2>
      <div class="srow">
        <span class="ic"><Cloud size={20} aria-hidden="true" /></span>
        <div class="t"></div>
        <div class="btns">
          <Badge kind="ok">Signed in</Badge>
          <Button variant="secondary" icon={LogOut} onclick={askSignOut} data-testid="sign-out">Sign out</Button>
        </div>
      </div>
      {#if driveUi.conflicts > 0}
        <div class="notice" role="status" data-testid="drive-conflict">
          <span class="nic"><GitFork size={20} aria-hidden="true" /></span>
          <div class="t">
            <b>{driveUi.conflicts} changed on two devices</b>
            <span>
              Drive copy kept{#if conflictNames.length}: {conflictNames.join(', ')}{/if}
            </span>
          </div>
          <Button variant="ghost" onclick={() => void dismissConflicts()} data-testid="conflict-ok">Got it</Button>
        </div>
      {/if}
      <div class="srow" data-testid="sync-row" data-sync={view.key}>
        <span class="ic"><SyncIcon size={20} aria-hidden="true" /></span>
        <div class="t">
          <b role="status" data-testid="sync-title">{view.title}</b>
          <span data-testid="sync-detail">{view.detail}</span>
        </div>
        <div class="btns">
          {#if view.key === 'reconnect'}
            <Button
              variant="primary"
              icon={Cloud}
              disabled={framed || driveBusy || driveUi.busy}
              onclick={doSync}
              data-testid="sync-signin">Sign in with Google</Button
            >
          {:else}
            <Button
              variant={view.key === 'ok' || view.key === 'offline' ? 'secondary' : 'primary'}
              icon={RefreshCw}
              disabled={driveBusy || driveUi.busy}
              onclick={doSync}
              data-testid="sync-now"
              >{driveUi.busy ? 'Syncing' : view.key === 'failed' ? 'Retry' : 'Sync now'}</Button
            >
          {/if}
          {#if view.key === 'failed'}
            <Button
              variant="secondary"
              icon={Info}
              onclick={() => (showDetails = !showDetails)}
              aria-expanded={showDetails}
              data-testid="sync-details">Details</Button
            >
          {/if}
        </div>
      </div>
      {#if view.key === 'failed' && showDetails}
        <div class="srow detail" data-testid="sync-detail-more">
          <span class="ic"></span>
          <div class="t">
            <span>{driveUi.error?.message} Nothing lost: it uploads at the next sync.</span>
          </div>
        </div>
      {/if}
      {#if showMove}
        <div class="srow" data-testid="move-row">
          <span class="ic"><HardDriveDownload size={20} aria-hidden="true" /></span>
          <div class="t"><b>{moveText}</b></div>
          <div class="btns">
            <Button variant="primary" disabled={driveBusy || driveUi.busy} onclick={doMove} data-testid="move">Move</Button>
            <Button variant="secondary" onclick={() => void keepHere()} data-testid="keep-here">Keep here</Button>
          </div>
        </div>
      {/if}
      <div class="srow">
        <span class="ic"><FolderLock size={20} aria-hidden="true" /></span>
        <div class="t"><b>Saved copies</b></div>
        <Button variant="secondary" aria-expanded={viewOpen} disabled={driveBusy && !viewOpen} onclick={toggleView} data-testid="drive-view">{viewOpen ? 'Hide' : 'View'}</Button>
      </div>
      {#if viewOpen}
        <div class="lhead" data-testid="drive-list-head">
          <b>
            {#if items}{items.length} · {size(totalBytes)}{:else}Saved in Drive{/if}
          </b>
          <Button variant="ghost" icon={RefreshCw} disabled={driveBusy} onclick={() => loadItems()} data-testid="drive-refresh">Refresh</Button>
        </div>
        <ul class="items" aria-label="Saved in Google Drive" data-testid="drive-items">
          {#if loadError}
            <li class="srow" data-testid="drive-error">
              <span class="ic"><CloudOff size={20} aria-hidden="true" /></span>
              <div class="t"><b>Could not load</b></div>
              <Button variant="primary" icon={RefreshCw} onclick={() => loadItems()} data-testid="drive-retry">Retry</Button>
            </li>
          {:else if items === null}
            <li class="srow" data-testid="drive-loading" aria-busy="true">
              <span class="ic"><LoaderCircle size={20} aria-hidden="true" /></span>
              <div class="t"><b>Loading</b></div>
            </li>
          {:else if items.length === 0}
            <li class="srow" data-testid="drive-empty">
              <span class="ic"><Cloud size={20} aria-hidden="true" /></span>
              <div class="t"><b>Nothing saved</b></div>
            </li>
          {:else}
            {#each shown as it (it.kind + it.id)}
              <li class="srow" data-testid="drive-item" data-kind={it.kind}>
                <span class="ic">
                  {#if it.kind === 'recording'}<AudioLines size={20} aria-hidden="true" />{:else}<History size={20} aria-hidden="true" />{/if}
                </span>
                <div class="t">
                  <b>{it.kind === 'recording' ? 'Recording' : 'Session'} · {dayText(it.id)}</b>
                  <span>{size(it.bytes)}</span>
                </div>
                <div class="btns">
                  <Button variant="secondary" icon={Download} aria-label="Download {it.kind === 'recording' ? 'recording' : 'session'}, {dayText(it.id)}" disabled={driveBusy} onclick={() => downloadItem(it.kind, it.id)}>Download</Button>
                  <Button variant="danger-outline" icon={Trash2} aria-label="Delete {it.kind === 'recording' ? 'recording' : 'session'}, {dayText(it.id)}" disabled={driveBusy || framed} onclick={() => deleteOne(it.kind, it.id)}>Delete</Button>
                </div>
              </li>
            {/each}
            {#if !showAll && sorted.length > SHOWN}
              <li class="srow more">
                <Button variant="ghost" onclick={() => (showAll = true)} data-testid="drive-more">Show {sorted.length - SHOWN} more</Button>
              </li>
            {/if}
          {/if}
        </ul>
      {/if}
    </section>
  {:else if cloud && driveSignedOut}
    <section class="card group" aria-labelledby="g-drive" data-testid="drive-signedout">
      <h2 id="g-drive">{cloud.displayName}</h2>
      <div class="srow">
        <span class="ic"><Unplug size={20} aria-hidden="true" /></span>
        <div class="t">
          <b>Signed out</b>
          {#if driveUi.pending > 0}<span data-testid="signedout-waiting">{waitingText} waiting on this device</span>{/if}
        </div>
        <Button variant="primary" icon={Cloud} disabled={framed || driveBusy} onclick={() => void doSync()} data-testid="signedout-signin">Sign in with Google</Button>
      </div>
    </section>
  {/if}

  <section class="card group" id="del" aria-labelledby="g-delete">
    <h2 id="g-delete">Delete</h2>
    <div class="srow">
      <span class="ic"><HardDrive size={20} aria-hidden="true" /></span>
      <div class="t" data-testid="storage">
        <b>Recordings on this device</b>
        <span data-testid="storage-summary">
          {#if stats}
            {plural(stats.recordings, 'recording')},
            {size(stats.recordingBytes)}
          {:else}
            This browser does not allow saving.
          {/if}
        </span>
      </div>
      <Button
        variant="danger-outline"
        aria-label="Delete recordings on this device"
        onclick={askRecordings}
        data-testid="delete-recordings"
        >Delete</Button
      >
    </div>
    {#if cloud}
      <div class="srow" class:dis={!driveUi.linked}>
        <span class="ic"><Cloud size={20} aria-hidden="true" /></span>
        <div class="t"><b>Recordings in {cloud.displayName}</b></div>
        <Button
          variant="danger-outline"
          aria-label="Delete recordings in {cloud.displayName}"
          disabled={!driveUi.linked || framed || driveBusy}
          onclick={() => (cloudRecOpen = true)}
          data-testid="delete-cloud-recordings">Delete</Button
        >
      </div>
    {/if}
    <div class="srow danger-row">
      <span class="ic"><Trash2 size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Everything</b>
      </div>
      <Button
        variant="danger"
        disabled={framed}
        onclick={askEverything}
        data-testid="delete-everything"
        >Delete everything</Button
      >
    </div>
  </section>

  <section class="card group" aria-labelledby="g-export">
    <h2 id="g-export">Export and import</h2>
    <div class="srow">
      <span class="ic"><Download size={20} aria-hidden="true" /></span>
      <div class="t"><b>Export</b></div>
      <div class="ctl">
        <Switch bind:checked={withRecordings} label="Include recordings" />
        <Button icon={Download} onclick={doExport} data-testid="export"
          >Export</Button
        >
      </div>
    </div>
    <div class="srow">
      <span class="ic"><FileUp size={20} aria-hidden="true" /></span>
      <div class="t"><b>Import</b></div>
      <Button
        icon={Upload}
        onclick={() => fileInput?.click()}
        data-testid="import"
        >Import</Button
      >
    </div>
  </section>

  <section class="card group" aria-labelledby="g-perception" data-testid="perception-settings">
    <h2 id="g-perception">Perception estimate</h2>
    <div class="srow">
      <span class="ic"><Ear size={20} aria-hidden="true" /></span>
      <div class="t">
        <b id="perc-sw">Show how a recording may sound</b
        ><span id="perc-sd">{perception.setting === 'on' ? 'On' : perception.setting === 'off' ? 'Hidden' : 'Not chosen yet'}</span>
      </div>
      <Switch
        labelledby="perc-sw"
        aria-describedby="perc-sd"
        data-testid="perception-switch"
        bind:checked={() => perception.setting === 'on', (v) => setPerception(v ? 'on' : 'off')}
      />
    </div>
    <div class="srow">
      <span class="ic"><FlaskConical size={20} aria-hidden="true" /></span>
      <div class="t"><b>Cues and evidence</b></div>
      <a class="btn secondary" href="#/perception" data-testid="perception-settings-link">Read</a>
    </div>
  </section>

  <section class="card group" aria-labelledby="g-method">
    <h2 id="g-method">Measurement</h2>
    <div class="srow">
      <span class="ic"><Gauge size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Measurement method {METHOD_VERSION}</b>
      </div>
    </div>
  </section>

  <section class="card group" aria-labelledby="g-about">
    <h2 id="g-about">About</h2>
    <div class="srow">
      <span class="ic"><Info size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Early version {version}</b
        ><span
          >Measures pitch and resonance. Practice, voice demos and a guess at
          how others hear you are not available yet.</span
        >
      </div>
    </div>
    <div class="srow">
      <span class="ic"><Users size={20} aria-hidden="true" /></span>
      <details class="t cred">
        <summary><b>Credits</b><span class="chev"><ChevronDown size={18} aria-hidden="true" /></span></summary>
        <div class="credits">
          <span class="muted">Vocalotl software</span>
          <span>MIT licence, © 2026 Vocalotl contributors</span>
          <span class="muted">Comparison voices</span>
          <span
            >LibriSpeech (CC&nbsp;BY&nbsp;4.0), VCTK (CC&nbsp;BY&nbsp;4.0)</span
          >
          <span class="muted">Icons</span>
          <span>Lucide (ISC)</span>
          <span class="muted">Display font</span>
          <span>Outfit (SIL&nbsp;OFL&nbsp;1.1)</span>
          <span class="muted">Licence texts</span>
          <span
            ><a
              href="./THIRD-PARTY-NOTICES.txt"
              target="_blank"
              rel="noreferrer"
              >Third-party notices<span class="sr-only">
                (opens in a new tab)</span
              ></a
            ></span
          >
        </div>
        <span class="xs"
          >Comparison voices: LibriSpeech (Panayotov et al., 2015) and VCTK
          (Yamagishi et al., University of Edinburgh). Female and Male are the
          labels those collections give. A person may describe themselves
          differently.</span
        >
      </details>
      <span class="links">
        <a
          class="src"
          href="https://github.com/vocalotl/vocalotl"
          target="_blank"
          rel="noreferrer"
          >Source<ArrowUpRight size={14} aria-hidden="true" /><span
            class="sr-only"
          >
            (opens in a new tab)</span
          ></a
        >
        <a class="src" href="./privacy.html" data-testid="privacy-link"
          >Privacy</a
        >
      </span>
    </div>
  </section>
</div>

<input
  bind:this={fileInput}
  type="file"
  accept="application/json,.json"
  class="sr-only"
  tabindex="-1"
  aria-label="Import sessions file"
  onchange={upload}
  data-testid="import-input"
/>

<ConfirmDialog
  bind:open={recOpen}
  title="Delete recordings?"
  body="{recInfo} will be deleted from this device. Your results are kept."
  confirm="Delete"
  cancel="Cancel"
  onconfirm={deleteRecordings}
  testid="confirm-delete"
/>
<DeleteEverythingDialog
  bind:open={allOpen}
  summary={allInfo}
  cloudName={driveUi.linked && cloud ? cloud.displayName : ''}
  onconfirm={wipe}
/>
<ConfirmDialog
  bind:open={driveDelOpen}
  title="Delete from Drive?"
  body={driveDel?.only ? 'Only copy. Gone for good.' : 'Stays on this device.'}
  confirm="Delete"
  cancel="Cancel"
  onconfirm={() => {
    driveDelOpen = false;
    if (driveDel) void doDeleteOne(driveDel.kind, driveDel.id);
  }}
  testid="confirm-delete-drive-item"
/>
<AlertDialog.Root bind:open={outOpen}>
  <AlertDialog.Portal>
    <AlertDialog.Overlay class="overlay" />
    <AlertDialog.Content class="dialog" data-testid="confirm-sign-out">
      <AlertDialog.Title class="dialog-title">Sign out?</AlertDialog.Title>
      <AlertDialog.Description class="waiting">
        <CloudUpload size={20} aria-hidden="true" />
        <span data-testid="waiting-list">{waitingText} waiting</span>
      </AlertDialog.Description>
      <p class="muted so-note">Stays on this device.</p>
      <div class="so-actions">
        <Button variant="primary" icon={RefreshCw} disabled={!driveUi.online || driveUi.busy} onclick={syncFromDialog} data-testid="so-sync">Sync now</Button>
        <Button variant="secondary" icon={LogOut} onclick={doSignOut} data-testid="so-out">Sign out</Button>
        <AlertDialog.Cancel>
          {#snippet child({ props })}
            <Button variant="ghost" {...props}>Cancel</Button>
          {/snippet}
        </AlertDialog.Cancel>
      </div>
    </AlertDialog.Content>
  </AlertDialog.Portal>
</AlertDialog.Root>
<ConfirmDialog
  bind:open={cloudRecOpen}
  title="Delete recordings in Google Drive?"
  body="They will be deleted from Google Drive. Your results are kept."
  confirm="Delete"
  cancel="Cancel"
  onconfirm={deleteCloudRecordings}
  testid="confirm-delete-cloud"
/>

<style>
  .set {
    max-width: 760px;
    width: 100%;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .pagehead h1 {
    margin: 0;
    font-size: var(--fs-2xl);
  }
  .group {
    padding: 0;
    overflow: hidden;
  }
  .group:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .group h2 {
    margin: 0;
    padding: var(--sp-4) var(--sp-5) var(--sp-2);
    font-size: var(--fs-sm);
    font-family: var(--font-sans);
    font-weight: var(--fw-semibold);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--text-muted);
  }
  .srow {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
    padding: var(--sp-3) var(--sp-5);
    min-height: 64px;
  }
  .srow + .srow {
    border-top: 1px solid var(--border);
  }
  .btns {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
    justify-content: flex-end;
  }
  .dis {
    opacity: 0.6;
  }
  .notice {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    margin: var(--sp-2) var(--sp-4);
    padding: var(--sp-3) var(--sp-4);
    border-left: 4px solid var(--accent);
    border-radius: var(--r-md);
    background: var(--accent-soft);
  }
  .nic {
    display: grid;
    color: var(--accent-link, var(--accent));
  }
  .lhead {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--sp-3);
    padding: var(--sp-2) var(--sp-5);
    background: var(--surface-2);
    border-top: 1px solid var(--border);
    font-variant-numeric: tabular-nums;
  }
  .more {
    justify-content: center;
    min-height: 0;
  }
  :global(.waiting) {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    font-weight: var(--fw-semibold);
  }
  .so-note {
    margin: 0;
  }
  .so-actions {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    margin-top: var(--sp-3);
  }
  .so-actions > :global(.btn) {
    width: 100%;
  }
  .items {
    list-style: none;
    margin: 0;
    padding: 0;
    border-top: 1px solid var(--border);
  }
  .detail {
    min-height: 0;
  }
  .ic {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    border-radius: var(--r-sm);
    background: var(--surface-2);
    color: var(--text-muted);
    flex: none;
  }
  .danger-row .ic {
    background: var(--danger-soft);
    color: var(--danger);
  }
  .t {
    flex: 1;
    min-width: 0;
  }
  .t b,
  .t > span {
    display: block;
  }
  .t > span {
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .t > .xs {
    font-size: var(--fs-xs);
    margin-top: var(--sp-1);
  }
  .ctl {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
    flex-wrap: wrap;
    justify-content: flex-end;
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .cred summary {
    cursor: pointer;
    list-style: none;
    min-height: var(--touch);
    display: flex;
    align-items: center;
  }
  .cred summary::-webkit-details-marker {
    display: none;
  }
  .cred .chev {
    display: inline-flex;
    margin-left: var(--sp-2);
    color: var(--text-muted);
    transition: transform var(--dur-base) var(--ease-standard);
  }
  .cred[open] .chev {
    transform: rotate(180deg);
  }
  .cred[open] summary {
    margin-bottom: var(--sp-2);
  }
  .credits {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: var(--sp-1) var(--sp-4);
    margin-top: var(--sp-1);
    font-size: var(--fs-sm);
  }
  .credits span:nth-child(2n) {
    color: var(--text);
  }
  .src {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    min-height: var(--touch);
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
    text-decoration: none;
  }
  .src:hover {
    text-decoration: underline;
  }
  .links {
    display: inline-flex;
    gap: var(--sp-4);
  }
  @media (max-width: 639px) {
    .srow {
      flex-wrap: wrap;
      align-items: flex-start;
      padding: var(--sp-3) var(--sp-4);
    }
    .t {
      min-width: calc(100% - 52px);
    }
    .srow > :global(.btn),
    .srow > .btns,
    .srow > :global(.seg),
    .srow > :global(.badge),
    .srow > .ctl,
    .links {
      margin-left: 52px;
    }
    .ctl {
      justify-content: flex-start;
    }
    .credits {
      grid-template-columns: 1fr;
      row-gap: 0;
    }
    .credits span:nth-child(2n) {
      margin-bottom: var(--sp-2);
    }
  }
</style>
