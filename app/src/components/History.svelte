<script lang="ts">
  import {
    deleteSession,
    exportJson,
    importSessions,
    listSessions,
    parseExport,
    type Session,
  } from '../lib/storage';
  import Button from '../design/Button.svelte';
  import { onMount } from 'svelte';

  let { onopen }: { onopen: (s: Session) => void } = $props();
  let sessions = $state<Session[]>([]);
  let message = $state('');
  async function refresh() {
    sessions = await listSessions();
  }
  onMount(refresh);
  function download() {
    const blob = new Blob([exportJson(sessions)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `vocalotl-sessions-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }
  async function upload(e: Event) {
    const f = (e.target as HTMLInputElement).files?.[0];
    if (!f) return;
    try {
      const n = await importSessions(parseExport(await f.text()));
      message = `Imported ${n} new ${n === 1 ? 'session' : 'sessions'}.`;
      await refresh();
    } catch (err) {
      message = err instanceof Error ? err.message : 'Import failed.';
    }
  }
  async function remove(id: string) {
    await deleteSession(id);
    await refresh();
  }
</script>

<section class="stack" aria-labelledby="hist-h">
  <h2 id="hist-h">Your sessions</h2>
  <p class="muted">
    Sessions are stored only in this browser. Export a file to keep a copy or
    move to another device.
  </p>
  {#if sessions.length === 0}
    <p data-testid="no-sessions">No sessions yet.</p>
  {/if}
  <ul class="list" data-testid="sessions">
    {#each sessions as s (s.id)}
      <li class="card row">
        <span>
          <strong>{new Date(s.createdAt).toLocaleString()}</strong><br />
          <span class="small muted">
            Pitch
            {
              Number.isFinite(s.result.cues.f0MedianHz)
                ? s.result.cues.f0MedianHz.toFixed(0) + ' Hz'
                : 'not measured'

            }, resonance {s.result.cues.scale.toFixed(2)} ({
            s.result.cues.scaleCi[0].toFixed(2)} to
            {s.result.cues.scaleCi[1].toFixed(2)}),
            {s.source === 'file' ? 'from a file' : 'microphone'}
          </span>
        </span>
        <Button onclick={() => onopen(s)}>Open</Button>
        <Button variant="danger" onclick={() => remove(s.id)}>Delete</Button>
      </li>
    {/each}
  </ul>
  <div class="row">
    <Button onclick={download} disabled={sessions.length === 0}
      >Export sessions (JSON file)</Button
    >
    <label class="btn secondary filelabel">
      Import sessions
      <input
        type="file"
        accept="application/json,.json"
        onchange={upload}
        class="sr-only"
        data-testid="import-input"
      />
    </label>
  </div>
  {#if message}
    <p role="status">{message}</p>
  {/if}
</section>

<style>
  .list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: var(--space-3);
  }
  .list .row {
    justify-content: space-between;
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
