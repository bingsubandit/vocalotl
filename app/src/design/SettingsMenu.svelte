<script lang="ts">
  import { DropdownMenu } from 'bits-ui';
  import Download from '@lucide/svelte/icons/download';
  import Info from '@lucide/svelte/icons/info';
  import Monitor from '@lucide/svelte/icons/monitor';
  import Moon from '@lucide/svelte/icons/moon';
  import Settings from '@lucide/svelte/icons/settings';
  import Sun from '@lucide/svelte/icons/sun';
  import Upload from '@lucide/svelte/icons/upload';
  import type { Theme } from './theme';
  import {
    exportJson,
    importSessions,
    listSessions,
    parseExport,
  } from '../lib/storage';
  import { bumpSessions } from '../lib/sessionsStore.svelte';

  let {
    theme,
    onTheme,
    onAbout,
    onMessage,
  }: {
    theme: Theme;
    onTheme: (t: Theme) => void;
    onAbout: () => void;
    onMessage: (m: string) => void;
  } = $props();
  let fileInput: HTMLInputElement | undefined = $state();

  async function download() {
    const sessions = await listSessions();
    if (!sessions.length) {
      onMessage('There are no sessions to export yet.');
      return;
    }
    const blob = new Blob([exportJson(sessions)], { type: 'application/json' });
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
      const n = await importSessions(parseExport(await f.text()));
      onMessage(`Imported ${n} new ${n === 1 ? 'session' : 'sessions'}.`);
      bumpSessions();
    } catch (err) {
      onMessage(err instanceof Error ? err.message : 'Import failed.');
    }
    input.value = '';
  }
  const THEMES: { id: Theme; label: string; icon: typeof Sun }[] = [
    { id: 'auto', label: 'Automatic', icon: Monitor },
    { id: 'light', label: 'Light', icon: Sun },
    { id: 'dark', label: 'Dark', icon: Moon },
  ];
</script>

<DropdownMenu.Root>
  <DropdownMenu.Trigger class="gear" aria-label="Settings">
    <Settings size={22} aria-hidden="true" />
  </DropdownMenu.Trigger>
  <DropdownMenu.Portal>
    <DropdownMenu.Content class="menu" align="end" sideOffset={8}>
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
      <DropdownMenu.Item class="menu-item" onSelect={download}>
        <Download size={18} aria-hidden="true" />
        Export sessions
      </DropdownMenu.Item>
      <DropdownMenu.Item class="menu-item" onSelect={() => fileInput?.click()}>
        <Upload size={18} aria-hidden="true" />
        Import sessions
      </DropdownMenu.Item>
      <DropdownMenu.Separator class="menu-sep" />
      <DropdownMenu.Item class="menu-item" onSelect={onAbout}>
        <Info size={18} aria-hidden="true" />
        About
      </DropdownMenu.Item>
    </DropdownMenu.Content>
  </DropdownMenu.Portal>
</DropdownMenu.Root>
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
  :global(.gear) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: var(--touch);
    min-height: var(--touch);
    border: 0;
    border-radius: var(--radius-md);
    background: none;
    color: var(--text-muted);
    cursor: pointer;
    transition:
      background-color var(--dur-1) var(--ease),
      color var(--dur-1) var(--ease),
      transform var(--dur-2) var(--ease);
  }
  :global(.gear:hover) {
    background: var(--accent-soft);
    color: var(--text);
  }
  :global(.gear:hover svg) {
    transform: rotate(45deg);
  }
  :global(.gear svg) {
    transition: transform var(--dur-3) var(--ease);
  }
  :global(.gear:active) {
    transform: scale(0.94);
  }
  :global(.menu) {
    z-index: 20;
    min-width: 13rem;
    padding: var(--space-2);
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-lg);
    box-shadow: var(--elev-2);
    animation: menu-in var(--dur-2) var(--ease);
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
    background: var(--border-soft);
  }
</style>
