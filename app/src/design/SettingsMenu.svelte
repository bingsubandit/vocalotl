<script lang="ts">
  import { DropdownMenu } from 'bits-ui';
  import Download from '@lucide/svelte/icons/download';
  import Info from '@lucide/svelte/icons/info';
  import Monitor from '@lucide/svelte/icons/monitor';
  import Moon from '@lucide/svelte/icons/moon';
  import Settings from '@lucide/svelte/icons/settings';
  import Sun from '@lucide/svelte/icons/sun';
  import Upload from '@lucide/svelte/icons/upload';
  import FileAudio from '@lucide/svelte/icons/file-audio';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import { AlertDialog } from 'bits-ui';
  import type { Theme } from './theme';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { formatBytes } from '../lib/pcm';
  import {
    deleteAllAudio,
    exportJson,
    importSessions,
    listAudio,
    listSessions,
    parseExportFull,
  } from '../lib/storage';
  import { bumpSessions } from '../lib/sessionsStore.svelte';

  let {
    theme,
    onTheme,
    onAbout,
    onMessage,
    variant = 'icon',
    side = 'bottom',
  }: {
    theme: Theme;
    onTheme: (t: Theme) => void;
    onAbout: () => void;
    onMessage: (m: string) => void;
    /** `icon`: the gear in the top bar. `nav`: an icon with a label, the last item of the sidebar and rail. */
    variant?: 'icon' | 'nav';
    side?: 'bottom' | 'right';
  } = $props();
  let fileInput: HTMLInputElement | undefined = $state();

  async function download(withAudio = false) {
    const sessions = await listSessions();
    if (!sessions.length) {
      onMessage('There are no sessions to export yet.');
      return;
    }
    const blob = new Blob(
      [exportJson(sessions, withAudio ? await listAudio() : undefined)],
      { type: 'application/json' },
    );
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `vocalotl-sessions-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }
  async function upload(e: Event) {
    const input = e.target as HTMLInputElement;
    const f = input.files?.[0];
    if (!f) return;
    try {
      const { sessions, recordings } = parseExportFull(await f.text());
      const n = await importSessions(sessions, recordings);
      onMessage(
        `Imported ${n} new ${n === 1 ? 'session' : 'sessions'}${recordings.length ? ' with recordings' : ''}.`,
      );
      bumpSessions();
    } catch (err) {
      onMessage(err instanceof Error ? err.message : 'Import failed.');
    }
    input.value = '';
  }
  // "Delete all recordings": asks first, says how much it frees; the sessions' numbers stay.
  let confirmOpen = $state(false);
  let info = $state('');
  async function askDelete() {
    const l = await listSessions();
    const kept = l.filter((s) => s.audio);
    if (!kept.length) {
      onMessage('No recordings are stored.');
      return;
    }
    info = `${kept.length} ${kept.length === 1 ? 'recording' : 'recordings'}, ${formatBytes(kept.reduce((a, s) => a + (s.audio?.bytes ?? 0), 0))}`;
    confirmOpen = true;
  }
  async function deleteAll() {
    const n = await deleteAllAudio();
    for (const s of await listSessions()) localPlayer.forget(s.id);
    localPlayer.stop();
    confirmOpen = false;
    onMessage(
      `Deleted ${n} ${n === 1 ? 'recording' : 'recordings'}. Your sessions and their numbers are kept.`,
    );
    bumpSessions();
  }
  const THEMES: { id: Theme; label: string; icon: typeof Sun }[] = [
    { id: 'auto', label: 'Automatic', icon: Monitor },
    { id: 'light', label: 'Light', icon: Sun },
    { id: 'dark', label: 'Dark', icon: Moon },
  ];
</script>

<DropdownMenu.Root>
  <DropdownMenu.Trigger class="gear {variant}" aria-label="Settings">
    <Settings size={22} aria-hidden="true" />
    {#if variant === 'nav'}
      <span class="gear-label" aria-hidden="true">Settings</span>
    {/if}
  </DropdownMenu.Trigger>
  <DropdownMenu.Portal>
    <DropdownMenu.Content class="menu" {side} align="end" sideOffset={8}>
      <DropdownMenu.Group>
        <DropdownMenu.GroupHeading class="menu-head"
          >Theme</DropdownMenu.GroupHeading
        >
        <DropdownMenu.RadioGroup
          value={theme}
          onValueChange={(v) => onTheme(v as Theme)}
        >
          {#each THEMES as t (t.id)}
            <DropdownMenu.RadioItem value={t.id} class="menu-item">
              <t.icon size={18} aria-hidden="true" />
              {t.label}
            </DropdownMenu.RadioItem>
          {/each}
        </DropdownMenu.RadioGroup>
      </DropdownMenu.Group>
      <DropdownMenu.Separator class="menu-sep" />
      <DropdownMenu.Item class="menu-item" onSelect={() => download(false)}>
        <Download size={18} aria-hidden="true" />
        Export sessions
      </DropdownMenu.Item>
      <DropdownMenu.Item class="menu-item" onSelect={() => download(true)}>
        <FileAudio size={18} aria-hidden="true" />
        Export with recordings
      </DropdownMenu.Item>
      <DropdownMenu.Item class="menu-item" onSelect={() => fileInput?.click()}>
        <Upload size={18} aria-hidden="true" />
        Import sessions
      </DropdownMenu.Item>
      <DropdownMenu.Item class="menu-item" onSelect={askDelete}>
        <Trash2 size={18} aria-hidden="true" />
        Delete all recordings
      </DropdownMenu.Item>
      <DropdownMenu.Separator class="menu-sep" />
      <DropdownMenu.Item class="menu-item" onSelect={onAbout}>
        <Info size={18} aria-hidden="true" />
        About
      </DropdownMenu.Item>
    </DropdownMenu.Content>
  </DropdownMenu.Portal>
</DropdownMenu.Root>
<AlertDialog.Root bind:open={confirmOpen}>
  <AlertDialog.Portal>
    <AlertDialog.Overlay class="overlay" />
    <AlertDialog.Content class="dialog" data-testid="confirm-delete">
      <AlertDialog.Title class="dialog-title"
        >Delete all recordings?</AlertDialog.Title
      >
      <AlertDialog.Description class="muted">
        This removes {info} from this browser. Your sessions and their numbers
        stay, but they can no longer be recomputed when the measuring method
        changes. It cannot be undone.
      </AlertDialog.Description>
      <div class="row confirm">
        <AlertDialog.Action
          class="btn danger"
          onclick={deleteAll}
          data-testid="confirm-delete-yes"
        >
          <Trash2 size={18} aria-hidden="true" />Delete recordings
        </AlertDialog.Action>
        <AlertDialog.Cancel class="btn ghost">Keep them</AlertDialog.Cancel>
      </div>
    </AlertDialog.Content>
  </AlertDialog.Portal>
</AlertDialog.Root>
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

<style>
  .confirm {
    margin-top: var(--space-4);
  }
  :global(.gear) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: var(--touch);
    min-height: var(--touch);
    border: 0;
    border-radius: var(--r-full);
    background: none;
    color: var(--text-muted);
    cursor: pointer;
    font: inherit;
    transition:
      background-color var(--dur-instant) var(--ease-standard),
      color var(--dur-instant) var(--ease-standard);
  }
  :global(.gear:hover) {
    background: var(--surface-2);
    color: var(--text);
  }
  :global(.gear svg) {
    transition: transform var(--dur-slow) var(--ease-standard);
  }
  :global(.gear:hover svg) {
    transform: rotate(45deg);
  }
  /* In the sidebar the trigger looks like a navigation link. */
  :global(.gear.nav) {
    justify-content: flex-start;
    gap: var(--sp-3);
    width: 100%;
    height: 44px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-md);
    font-weight: var(--fw-medium);
  }
  @media (max-width: 1023px) {
    :global(.gear.nav) {
      flex-direction: column;
      justify-content: center;
      width: 72px;
      height: auto;
      padding: var(--sp-2);
      gap: 2px;
      font-size: var(--fs-xs);
    }
  }
  :global(.menu) {
    z-index: var(--z-sheet);
    min-width: 13rem;
    padding: var(--sp-2);
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: var(--r-lg);
    box-shadow: var(--elev-3);
    animation: menu-in var(--dur-base) var(--ease-standard);
  }
  @keyframes menu-in {
    from {
      opacity: 0;
      transform: translateY(-4px);
    }
  }
  :global(.menu-head) {
    padding: var(--space-1) var(--space-3);
    font-size: var(--text-sm);
    color: var(--text-muted);
  }
  :global(.menu-item) {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    min-height: var(--touch);
    padding: 0 var(--space-3);
    border-radius: var(--radius-md);
    cursor: pointer;
    outline: none;
    transition: background-color var(--dur-1) var(--ease);
  }
  :global(.menu-item[data-highlighted]) {
    background: var(--accent-soft);
  }
  :global(.menu-item[data-state="checked"]) {
    color: var(--accent);
    font-weight: 600;
  }
  :global(.menu-item:active) {
    background: var(--surface-2);
  }
  :global(.menu-sep) {
    height: 1px;
    margin: var(--space-2) 0;
    background: var(--border);
  }
</style>
