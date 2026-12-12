<script lang="ts">
  import { deleteAudio, deleteSession, type Session } from '../lib/storage';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { formatBytes } from '../lib/pcm';
  import Button from '../design/Button.svelte';
  import FolderOpen from '@lucide/svelte/icons/folder-open';
  import Trash from '@lucide/svelte/icons/trash';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import MicIcon from '@lucide/svelte/icons/mic';
  import Axolotl from '../design/Axolotl.svelte';
  import Sparkline from './Sparkline.svelte';

  const NO_POINTS: never[] = [];
  let {
    sessions,
    onopen,
    onchange,
    selected = null,
  }: {
    /** Newest first. */
    sessions: Session[];
    onopen: (s: Session) => void;
    /** Called after a delete so the page reloads its list. */
    onchange: () => void;
    selected?: string | null;
  } = $props();

  async function remove(id: string) {
    localPlayer.forget(id);
    await deleteSession(id);
    onchange();
  }
  async function removeAudio(id: string) {
    localPlayer.forget(id);
    await deleteAudio(id);
    onchange();
  }
  const when = (s: Session) =>
    new Date(s.createdAt).toLocaleString(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
</script>

<section class="stack" aria-labelledby="hist-h">
  <h2 id="hist-h">Your sessions</h2>
  <p class="muted">
    Sessions and their recordings are stored only in this browser. Export or
    import a file from the settings menu (the gear) to keep a copy or move to
    another device.
  </p>
  {#if sessions.length === 0}
    <div class="card empty" data-testid="no-sessions">
      <Axolotl pose="sleeping" size={140} />
      <div class="ghostchart" aria-hidden="true">
        <Sparkline points={NO_POINTS} label="" />
      </div>
      <p class="lead">Nothing to chart yet.</p>
      <p class="muted">
        Record on two different days to see a trend. Each session is listed
        here.
      </p>
      <Button
        variant="primary"
        icon={MicIcon}
        href="#/"
        data-testid="empty-record"
        >Record</Button
      >
    </div>
  {/if}
  <ul class="list" data-testid="sessions">
    {#each sessions as s (s.id)}
      <li
        class="card row item"
        class:sel={s.id === selected}
        data-testid="session-row"
      >
        <span>
          <strong>{when(s)}</strong><br />
          <span class="small muted">
            Pitch
            {
              Number.isFinite(s.result.cues.f0MedianHz)
                ? s.result.cues.f0MedianHz.toFixed(0) + ' Hz'
                : 'not measured'

            }, resonance {s.result.cues.scale.toFixed(2)} ({
            s.result.cues.scaleCi[0].toFixed(2)} to
            {s.result.cues.scaleCi[1].toFixed(2)}),
            {s.source === 'file' ? 'from a file' : 'microphone'}.
            <span data-testid="rec-size">
              {
                s.audio
                  ? `Recording kept, ${formatBytes(s.audio.bytes)}.`
                  : 'No recording kept.'
              }</span
            >
          </span>
        </span>
        <span class="row">
          <Button icon={FolderOpen} onclick={() => onopen(s)}>Open</Button>
          {#if s.audio}
            <Button
              icon={Trash2}
              variant="ghost"
              onclick={() => removeAudio(s.id)}
              data-testid="delete-recording"
              aria-label="Delete recording of {when(s)}"
              >Delete recording</Button
            >
          {/if}
          <Button
            icon={Trash}
            variant="danger"
            onclick={() => remove(s.id)}
            aria-label="Delete session of {when(s)}"
            >Delete session</Button
          >
        </span>
      </li>
    {/each}
  </ul>
</section>

<style>
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--space-2);
    padding: var(--space-5);
  }
  .empty p {
    margin: 0;
  }
  .lead {
    font-family: var(--font-display);
    font-size: var(--text-lg);
    font-weight: 650;
  }
  .ghostchart {
    width: 100%;
    max-width: 18rem;
    opacity: 0.8;
  }
  .list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: var(--space-3);
  }
  .list .row {
    justify-content: space-between;
  }
  .item.sel {
    border-color: var(--accent);
  }
</style>
