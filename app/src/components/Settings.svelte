<script lang="ts">
  // Settings (design v3 step 7, `docs/design/mockups/settings.html`): appearance, your data (what is stored, export,
  // import, delete), the measurement method, about and credits. Every destructive action asks first and says what
  // happened in a toast.
  import { onMount } from 'svelte';
  import SunMoon from '@lucide/svelte/icons/sun-moon';
  import Monitor from '@lucide/svelte/icons/monitor';
  import Sun from '@lucide/svelte/icons/sun';
  import Moon from '@lucide/svelte/icons/moon';
  import Lock from '@lucide/svelte/icons/lock';
  import Download from '@lucide/svelte/icons/download';
  import Upload from '@lucide/svelte/icons/upload';
  import FileUp from '@lucide/svelte/icons/file-up';
  import MicOff from '@lucide/svelte/icons/mic-off';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Eraser from '@lucide/svelte/icons/eraser';
  import Gauge from '@lucide/svelte/icons/gauge';
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import Info from '@lucide/svelte/icons/info';
  import Users from '@lucide/svelte/icons/users';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import Button from '../design/Button.svelte';
  import Badge from '../design/Badge.svelte';
  import Segmented from '../design/Segmented.svelte';
  import Switch from '../design/Switch.svelte';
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
  const total = $derived(stats ? stats.sessionBytes + stats.recordingBytes : 0);
  // the bar is the share of what the browser lets this site keep; without that number, the split of what is stored
  const track = $derived(stats?.quota ? stats.quota : total);
  const pct = (n: number) =>
    n > 0 && track > 0 ? Math.max(1.5, (n / track) * 100) : 0;

  // export
  let withRecordings = $state(true);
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
      const { sessions: items, recordings } = parseExportFull(await f.text());
      const n = await importSessions(items, recordings);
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
    onMessage(
      `Deleted ${plural(n, 'recording')}. Your sessions and their numbers are kept.`,
    );
    bumpSessions();
  }

  // delete everything: a full reset of all Vocalotl data in this browser (lib/reset.ts lists what that is)
  let allOpen = $state(false);
  let owned = $state<Awaited<ReturnType<typeof ownedSummary>> | null>(null);
  const allInfo = $derived(
    stats
      ? `${plural(stats.sessions, 'session')} and ${plural(stats.recordings, 'recording')} (${size(total)})`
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

  <section class="card group" aria-labelledby="g-data">
    <h2 id="g-data">Your data</h2>
    <div class="srow">
      <span class="ic"><Lock size={20} aria-hidden="true" /></span>
      <div class="t" data-testid="storage">
        <b>Saved only in this browser</b>
        {#if stats}
          <span data-testid="storage-summary">
            {plural(stats.sessions, 'session')} ·
            {plural(stats.recordings, 'recording')} · {size(total)}
          </span>
          <div class="stor" aria-hidden="true">
            <i style:width="{pct(stats.sessionBytes)}%" class="s"></i
            ><i style:width="{pct(stats.recordingBytes)}%" class="r"></i>
          </div>
          <ul class="legend xs">
            <li><i class="sw s"></i>Sessions {size(stats.sessionBytes)}</li>
            <li><i class="sw r"></i>Recordings {size(stats.recordingBytes)}</li>
          </ul>
          {#if stats.usage !== undefined && stats.quota}
            <span class="xs" data-testid="storage-browser"
              >This site uses {size(stats.usage)} of the
              {size(stats.quota)} your browser allows.{

                stats.persisted === false
                  ? ' Your browser may delete it if the device runs out of space. Export your data to keep a copy.'
                  : ''
              }</span
            >
          {/if}
        {:else}
          <span>This browser does not allow saving.</span>
        {/if}
      </div>
    </div>
    <div class="srow">
      <span class="ic"><Download size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Export</b
        ><span
          >Save your data as a file, to keep it or move it to another
          device</span
        >
      </div>
      <div class="ctl">
        <Switch bind:checked={withRecordings} label="With recordings" />
        <Button icon={Download} onclick={doExport} data-testid="export"
          >Export</Button
        >
      </div>
    </div>
    <div class="srow">
      <span class="ic"><FileUp size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Import</b><span>Add sessions from an exported file</span>
      </div>
      <Button
        icon={Upload}
        onclick={() => fileInput?.click()}
        data-testid="import"
        >Import</Button
      >
    </div>
    <div class="srow danger-row">
      <span class="ic"><MicOff size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Delete all recordings</b
        ><span>Your results and charts are kept</span>
      </div>
      <Button
        variant="danger-outline"
        icon={Trash2}
        aria-label="Delete all recordings…"
        onclick={askRecordings}
        data-testid="delete-recordings"
        >Delete recordings…</Button
      >
    </div>
    <div class="srow danger-row">
      <span class="ic"><Eraser size={20} aria-hidden="true" /></span>
      <div class="t">
        <b>Delete everything</b
        ><span
          >Deletes all Vocalotl data in this browser: sessions, recordings,
          targets, listening ratings, theme and microphone choice</span
        >
      </div>
      <Button
        variant="danger-outline"
        icon={Trash2}
        aria-label="Delete everything…"
        onclick={askEverything}
        data-testid="delete-everything"
        >Delete everything…</Button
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
      <a
        class="src"
        href="https://github.com/bingsubandit/vocalotl"
        target="_blank"
        rel="noreferrer"
        >Source<ArrowUpRight size={14} aria-hidden="true" /><span
          class="sr-only"
        >
          (opens in a new tab)</span
        ></a
      >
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
  title="Delete all recordings?"
  body="This deletes {recInfo} from this browser. Your sessions and their numbers are kept. They cannot be measured again when the app is updated. You cannot undo this."
  confirm="Delete recordings"
  cancel="Keep recordings"
  onconfirm={deleteRecordings}
  testid="confirm-delete"
/>
<ConfirmDialog
  bind:open={allOpen}
  title="Delete everything?"
  body="This deletes {allInfo} from this browser: your results, charts and recordings, plus your targets, listening ratings, theme and microphone choice. Data from other sites is kept. Files you exported are kept. Export first if you want a copy. You cannot undo this."
  confirm="Delete everything"
  cancel="Keep my data"
  onconfirm={wipe}
  testid="confirm-wipe"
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
  .stor {
    height: 10px;
    border-radius: var(--r-full);
    background: var(--surface-2);
    display: flex;
    overflow: hidden;
    margin-top: var(--sp-2);
  }
  .stor i {
    display: block;
    height: 100%;
  }
  .s {
    background: var(--accent-data);
  }
  .r {
    background: var(--accent-data);
    opacity: 0.45;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-1) var(--sp-4);
    margin: var(--sp-1) 0 0;
    padding: 0;
    list-style: none;
    color: var(--text-muted);
    line-height: 1.4;
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .sw {
    width: 8px;
    height: 8px;
    border-radius: 2px;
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
    .src {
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
