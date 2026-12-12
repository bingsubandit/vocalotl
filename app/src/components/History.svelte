<script lang="ts">
  import { deleteSession, listSessions, type Session } from '../lib/storage';
  import { sessionsRev } from '../lib/sessionsStore.svelte';
  import Button from '../design/Button.svelte';
  import FolderOpen from '@lucide/svelte/icons/folder-open';
  import Trash from '@lucide/svelte/icons/trash';

  let { onopen }: { onopen: (s: Session) => void } = $props();
  let sessions = $state<Session[]>([]);
  async function refresh() {
    sessions = await listSessions();
  }
  // loads on mount and again whenever an import (settings menu) changes the store
  $effect(() => {
    void sessionsRev.n;
    void refresh();
  });
  async function remove(id: string) {
    await deleteSession(id);
    await refresh();
  }
</script>

<section class="stack" aria-labelledby="hist-h">
  <h2 id="hist-h">Your sessions</h2>
  <p class="muted">
    Sessions are stored only in this browser. Export or import a file from the
    settings menu (the gear) to keep a copy or move to another device.
  </p>
  {#if sessions.length === 0}
    <p data-testid="no-sessions">
      No sessions yet. Record on Home and each session is listed here.
    </p>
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
        <span class="row">
          <Button icon={FolderOpen} onclick={() => onopen(s)}>Open</Button>
          <Button icon={Trash} variant="danger" onclick={() => remove(s.id)}
            >Delete</Button
          >
        </span>
      </li>
    {/each}
  </ul>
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
</style>
