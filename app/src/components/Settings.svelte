<script lang="ts">
  // Settings (design v3 step 7, `docs/design/mockups/settings.html`): appearance, your data (what is stored, export,
  // import, delete), the measurement method, about and credits. Every destructive action asks first and says what
  // happened in a toast.
  import { onMount } from 'svelte';
  import SunMoon from '@lucide/svelte/icons/sun-moon';
  import Monitor from '@lucide/svelte/icons/monitor';
  import Sun from '@lucide/svelte/icons/sun';
  import Moon from '@lucide/svelte/icons/moon';
  import Download from '@lucide/svelte/icons/download';
  import Upload from '@lucide/svelte/icons/upload';
  import FileUp from '@lucide/svelte/icons/file-up';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Gauge from '@lucide/svelte/icons/gauge';
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import Info from '@lucide/svelte/icons/info';
  import Users from '@lucide/svelte/icons/users';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import Button from '../design/Button.svelte';
  import Badge from '../design/Badge.svelte';
  import Segmented from '../design/Segmented.svelte';
  import Switch from '../design/Switch.svelte';
  import StorageDecisions from './StorageDecisions.svelte';
  import DeleteEverythingDialog from './DeleteEverythingDialog.svelte';
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import { registeredDestinations } from '../lib/destination';
  import { storageSettings, updateSettings } from '../lib/settingsStore.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import type { Theme } from '../design/theme';
  import { analyze } from '../lib/client';
  import { downloadExport } from '../lib/download';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { METHOD_VERSION } from '../lib/method';
  import { formatBytes } from '../lib/pcm';
  import { outdated, recomputeAll } from '../lib/recompute';
  import { deleteAllVocalotlData, ownedSummary } from '../lib/reset';
  import { bumpSessions, sessionsRev } from '../lib/sessionsStore.svelte';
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
    onMessage: (m: string) => void;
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
  // a change made elsewhere (an import, a recompute) refreshes the numbers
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
      const {
        sessions: items,
        recordings,
        recordingOnly,
      } = parseExportFull(await f.text());
      const n = await importSessions(items, recordings, recordingOnly);
      onMessage(
        `Imported ${n} new ${n === 1 ? 'session' : 'sessions'}${recordings.length ? ' with recordings' : ''}.`,
      );
      bumpSessions();
    } catch (err) {
      onMessage(
        err instanceof Error
          ? err.message
          : 'Import failed. Choose a Vocalotl export file.',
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
    if (!stats?.sessions && !owned.localKeys.length && !owned.listening) {
      onMessage('There is no data to delete.');
      return;
    }
    allOpen = true;
  }
  async function wipe() {
    const n = await deleteAllVocalotlData();
    for (const s of sessions) localPlayer.forget(s.id);
    localPlayer.stop();
    onTheme('auto');
    allOpen = false;
    onMessage(`Deleted ${plural(n, 'session')} and all recordings.`);
    bumpSessions();
  }

  // measurement method
  const old = $derived(outdated(sessions));
  let busy = $state(false);
  let done = $state(0);
  async function recompute() {
    busy = true;
    done = 0;
    const r = await recomputeAll(
      $state.snapshot(sessions) as Session[],
      analyze,
      {
        onProgress: (d) => (done = d),
      },
    );
    busy = false;
    onMessage(
      `Measured ${plural(r.done, 'session')} again.` +
        (r.failed ? ` ${r.failed} could not be measured again.` : '') +
        (r.skipped
          ? ` ${r.skipped} without a recording keep their old numbers.`
          : ''),
    );
    bumpSessions();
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
    bind:keepRecordings={() => storageSettings.keepRecordings,
    (v) => setKeep('keepRecordings', v)}
    bind:keepProgress={() => storageSettings.keepProgress,
    (v) => setKeep('keepProgress', v)}
    bind:destinationId={() => storageSettings.destinationId,
    (v) => updateSettings({ destinationId: v })}
    destinations={registeredDestinations()}
    idPrefix="set"
  />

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
    <div class="srow danger-row">
      <span class="ic"><Trash2 size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Everything</b><span>Your data on this device.</span>
      </div>
      <Button
        variant="danger"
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

  <section class="card group" aria-labelledby="g-method">
    <h2 id="g-method">Measurement</h2>
    <div class="srow">
      <span class="ic"><Gauge size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Measurement method {METHOD_VERSION}</b
        ><span
          >Pitch: the middle value of your voice while you read. Resonance: how
          your vowels resonate, compared with typical values from the comparison
          voices.</span
        >
      </div>
      {#if old.recomputable.length || old.stuck.length}
        <div class="ctl" data-testid="method-outdated">
          <Badge kind="warn"
            >{plural(old.recomputable.length + old.stuck.length, 'session')} on
            an older version</Badge
          >
          {#if old.recomputable.length}
            <Button
              icon={RefreshCw}
              disabled={busy}
              onclick={recompute}
              data-testid="settings-recompute"
              >{
                busy
                  ? `Measuring ${done} of ${old.recomputable.length}`
                  : 'Measure again'
              }</Button
            >
          {/if}
        </div>
      {:else}
        <Badge kind="ok"
          ><span data-testid="method-ok">All up to date</span></Badge
        >
      {/if}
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
      <div class="t">
        <b>Credits</b>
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
      </div>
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
  onconfirm={wipe}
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
