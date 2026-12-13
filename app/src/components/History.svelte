<script lang="ts">
  import { AlertDialog, DropdownMenu } from 'bits-ui';
  import { deleteAudio, deleteSession, type Session } from '../lib/storage';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { formatBytes } from '../lib/pcm';
  import Button from '../design/Button.svelte';
  import Trash from '@lucide/svelte/icons/trash';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Ellipsis from '@lucide/svelte/icons/ellipsis';
  import FileIcon from '@lucide/svelte/icons/file';
  import MicIcon from '@lucide/svelte/icons/mic';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import IconBadge from '../design/IconBadge.svelte';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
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

  // A delete always asks first, in one shared dialog.
  let pending = $state<{ kind: 'session' | 'recording'; s: Session } | null>(
    null,
  );
  let confirmOpen = $state(false);
  function ask(kind: 'session' | 'recording', s: Session) {
    pending = { kind, s };
    confirmOpen = true;
  }
  async function confirm() {
    const p = pending;
    if (!p) return;
    localPlayer.forget(p.s.id);
    if (p.kind === 'session') await deleteSession(p.s.id);
    else await deleteAudio(p.s.id);
    confirmOpen = false;
    onchange();
  }
  const day = (s: Session) =>
    new Date(s.createdAt).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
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
      <IconBadge icon={ChartSpline} name="chart-spline" size={88} />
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
      <li class="item" class:sel={s.id === selected} data-testid="session-row">
        <button
          type="button"
          class="open"
          data-testid="open-session"
          onclick={() => onopen(s)}
        >
          <span class="date">{when(s)}</span>
          <span class="chips">
            <span class="chip num"
              >{
                Number.isFinite(s.result.cues.f0MedianHz)
                  ? s.result.cues.f0MedianHz.toFixed(0) + ' Hz'
                  : 'No pitch'
              }</span
            >
            <span class="chip num"
              >Resonance {s.result.cues.scale.toFixed(2)}</span
            >
          </span>
          <span class="icons">
            <span
              class="ic"
              title={s.source === 'file' ? 'From a file' : 'Microphone'}
            >
              {#if s.source === 'file'}
                <FileIcon size={16} aria-hidden="true" />
              {:else}
                <MicIcon size={16} aria-hidden="true" />
              {/if}
              <span class="sr-only"
                >{s.source === 'file' ? 'From a file' : 'Microphone'}</span
              >
            </span>
            {#if s.audio}
              <span
                class="ic"
                title="Recording kept"
                data-testid="has-recording"
              >
                <AudioLines size={16} aria-hidden="true" />
                <span class="sr-only">Recording kept</span>
              </span>
            {/if}
          </span>
          <ChevronRight size={18} aria-hidden="true" class="go" />
        </button>
        <DropdownMenu.Root>
          <DropdownMenu.Trigger
            class="more"
            aria-label="More actions for {when(s)}"
            data-testid="row-menu"
          >
            <Ellipsis size={20} aria-hidden="true" />
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content class="menu" align="end" sideOffset={4}>
              {#if s.audio}
                <DropdownMenu.Item
                  class="menu-item"
                  data-testid="delete-recording"
                  onSelect={() => ask('recording', s)}
                >
                  <Trash2 size={18} aria-hidden="true" />
                  Delete recording
                  <span class="small muted num" data-testid="rec-size"
                    >{formatBytes(s.audio.bytes)}</span
                  >
                </DropdownMenu.Item>
              {/if}
              <DropdownMenu.Item
                class="menu-item"
                data-testid="delete-session"
                onSelect={() => ask('session', s)}
              >
                <Trash size={18} aria-hidden="true" />
                Delete session
              </DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu.Root>
      </li>
    {/each}
  </ul>
  <AlertDialog.Root bind:open={confirmOpen}>
    <AlertDialog.Portal>
      <AlertDialog.Overlay class="overlay" />
      <AlertDialog.Content class="dialog" data-testid="confirm-row-delete">
        <AlertDialog.Title class="dialog-title">
          {
            pending?.kind === 'session'
              ? 'Delete this session?'
              : 'Delete this recording?'
          }
        </AlertDialog.Title>
        <AlertDialog.Description class="muted">
          {#if pending?.kind === 'session'}
            {pending ? day(pending.s) : ''}: its numbers{
            pending?.s.audio ? ' and its recording' : ''} are removed from this
            browser. It cannot be undone.
          {:else}
            The recording of {pending ? day(pending.s) : ''} is removed from
            this browser. Its numbers stay, but it can no longer be recomputed
            when the measuring method changes. It cannot be undone.
          {/if}
        </AlertDialog.Description>
        <div class="row confirm">
          <AlertDialog.Action
            class="btn danger"
            onclick={confirm}
            data-testid="confirm-row-yes"
          >
            <Trash size={18} aria-hidden="true" />{
              pending?.kind === 'session'
                ? 'Delete session'
                : 'Delete recording'
            }
          </AlertDialog.Action>
          <AlertDialog.Cancel class="btn ghost">Keep it</AlertDialog.Cancel>
        </div>
      </AlertDialog.Content>
    </AlertDialog.Portal>
  </AlertDialog.Root>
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
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-2);
  }
  .item {
    display: flex;
    align-items: center;
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-lg);
    transition:
      border-color var(--dur-1) var(--ease),
      background-color var(--dur-1) var(--ease);
  }
  .item:hover {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .item.sel {
    border-color: var(--accent);
  }
  .open {
    flex: 1;
    min-width: 0;
    min-height: var(--touch);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-3);
    padding: var(--space-2) var(--space-3);
    border: 0;
    border-radius: var(--radius-lg);
    background: none;
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .open:focus-visible,
  :global(.more:focus-visible) {
    outline: 3px solid var(--focus);
    outline-offset: -3px;
  }
  .date {
    font-weight: 600;
    min-width: 11rem;
  }
  .chips {
    display: flex;
    gap: var(--space-2);
  }
  .chip {
    padding: 2px var(--space-2);
    border-radius: 999px;
    background: var(--surface-2);
    font-size: var(--text-sm);
  }
  .icons {
    display: flex;
    gap: var(--space-2);
    color: var(--text-muted);
    margin-left: auto;
  }
  .ic {
    display: inline-flex;
  }
  :global(.go) {
    color: var(--text-muted);
  }
  :global(.more) {
    flex: none;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: var(--touch);
    height: var(--touch);
    margin-right: var(--space-1);
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--text-muted);
    cursor: pointer;
    transition: background-color var(--dur-1) var(--ease);
  }
  :global(.more:hover) {
    background: var(--surface-2);
    color: var(--text);
  }
  .confirm {
    margin-top: var(--space-4);
  }
</style>
