<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  import { DropdownMenu } from 'bits-ui';
  import { deleteAudio, deleteSession, type Session } from '../lib/storage';
  import { localPlayer } from '../lib/localplayer.svelte';
  import { downloadRecording } from '../lib/download';
  import { formatBytes } from '../lib/pcm';
  import Badge from '../design/Badge.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import List from '@lucide/svelte/icons/list';
  import Download from '@lucide/svelte/icons/download';
  import MicOff from '@lucide/svelte/icons/mic-off';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Ellipsis from '@lucide/svelte/icons/ellipsis';
  import FileAudio from '@lucide/svelte/icons/file-audio';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import PassageMark from './PassageMark.svelte';
  import { passageInfo } from '../lib/passages';

  // The session list of the Progress page (design v3): one row per session, newest first. The whole row is one link to
  // that session's page (a stretched link; the `...` button sits above it). Deleting asks first, in one shared dialog.
  let {
    sessions,
    onchange,
    selected = null,
  }: {
    /** Newest first. */
    sessions: Session[];
    /** Called after a delete so the page reloads its list. */
    onchange: () => void;
    /** The session the charts are pointing at: its row is washed like a hovered one. */
    selected?: string | null;
  } = $props();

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
  const thisYear = new Date().getFullYear();
  const day = (s: Session) => {
    const d = new Date(s.createdAt);
    return d.toLocaleDateString(undefined, {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      ...(d.getFullYear() !== thisYear ? { year: 'numeric' } : {}),
    });
  };
  const href = (s: Session) => `#/session/${encodeURIComponent(s.id)}`;
  const top = () => window.scrollTo({ top: 0 }); // the list was scrolled; the page starts at its top
</script>

<section class="card sess" aria-labelledby="sl">
  <div class="card-head">
    <span class="ico"><List size={18} aria-hidden="true" /></span>
    <h2 id="sl">Sessions</h2>
  </div>
  <ul class="list" data-testid="sessions">
    {#each sessions as s, i (s.id)}
      <li
        class="li"
        class:is-hover={s.id === selected}
        data-testid="session-row"
        title="Open session"
      >
        <PassageMark id={s.passage} size={28} label={passageInfo(s.passage).name} />
        <a
          class="open"
          href={href(s)}
          onclick={top}
          data-testid="open-session"
          aria-label="Open session, {day(s)} {s.source === 'file' ? 'from a file' : 'microphone'}"
        >
          <span class="main-t sm">{day(s)}</span>
          <span class="xs muted"
            >{s.source === 'file' ? 'from a file' : 'microphone'}</span
          >
        </a>
        <span class="pillval num"
          ><span class="sr-only">Pitch </span
          >{
            Number.isFinite(s.result.cues.f0MedianHz)
              ? s.result.cues.f0MedianHz.toFixed(0) + ' Hz'
              : 'No pitch'
          }</span
        >
        <span class="pillval num"
          ><span class="sr-only">Resonance </span
          >{fmtRes(s.result.cues.scale)}</span
        >
        <span class="spacer"></span>
        {#if s.audio}
          <span
            class="muted ic"
            title="Recording saved"
            data-testid="has-recording"
          >
            <FileAudio size={16} aria-hidden="true" />
            <span class="sr-only">Recording saved</span>
          </span>
        {/if}
        {#if i === 0}
          <Badge kind="accent">Latest</Badge>
        {/if}
        <DropdownMenu.Root>
          <DropdownMenu.Trigger
            class="iconbtn more"
            aria-label="Actions for {day(s)}"
            data-testid="row-menu"
          >
            <Ellipsis size={20} aria-hidden="true" />
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content class="menu" align="end" sideOffset={4}>
              <DropdownMenu.Item
                class="menu-item"
                onSelect={() => {
                  top();
                  location.hash = href(s);
                }}
              >
                <ChevronRight size={16} aria-hidden="true" />Open session
              </DropdownMenu.Item>
              <DropdownMenu.Item
                class="menu-item"
                disabled={!s.audio}
                onSelect={() => void downloadRecording(s)}
                data-testid="download-row"
              >
                <Download size={16} aria-hidden="true" />Download recording
                (WAV)
              </DropdownMenu.Item>
              <DropdownMenu.Separator class="menu-sep" />
              {#if s.audio}
                <DropdownMenu.Item
                  class="menu-item danger"
                  data-testid="delete-recording"
                  onSelect={() => ask('recording', s)}
                >
                  <MicOff size={16} aria-hidden="true" />Delete recording only…
                  <span class="xs muted num grow-r" data-testid="rec-size"
                    >{formatBytes(s.audio.bytes)}</span
                  >
                </DropdownMenu.Item>
              {/if}
              <DropdownMenu.Item
                class="menu-item danger"
                data-testid="delete-session"
                onSelect={() => ask('session', s)}
              >
                <Trash2 size={16} aria-hidden="true" />Delete session…
              </DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu.Root>
        <span class="go"><ChevronRight size={18} aria-hidden="true" /></span>
      </li>
    {/each}
  </ul>
</section>

<ConfirmDialog
  bind:open={confirmOpen}
  title={
    pending?.kind === 'session'
      ? 'Delete this session?'
      : 'Delete this recording?'
  }
  body={
    pending?.kind === 'session'
      ? `${pending ? day(pending.s) : ''}: its numbers${pending?.s.audio ? ' and its recording' : ''} are deleted from this browser. You cannot undo this.`
      : `The recording of ${pending ? day(pending.s) : ''} is deleted from this browser. Its numbers are kept, but the session cannot be measured again when the app is updated. You cannot undo this.`
  }
  confirm={pending?.kind === 'session' ? 'Delete session' : 'Delete recording'}
  cancel={pending?.kind === 'session' ? 'Keep session' : 'Keep recording'}
  onconfirm={() => void confirm()}
  testid="confirm-row"
/>

<style>
  .sess {
    position: relative;
    padding: var(--sp-3);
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
  .card-head .ico {
    display: grid;
    color: var(--text-muted);
  }
  .card:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .sess .card-head {
    padding: var(--sp-2) var(--sp-3) 0;
  }
  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
  }
  .li {
    position: relative;
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    min-height: 60px;
    padding: var(--sp-2) var(--sp-3);
    border-radius: var(--r-md);
    transition: background var(--dur-instant);
  }
  .li:hover,
  .li.is-hover {
    background: var(--surface-2);
  }
  .li + .li {
    border-top: 1px solid var(--border);
  }
  .main-t {
    font-weight: var(--fw-semibold);
    font-variant-numeric: tabular-nums;
  }
  .sm {
    font-size: var(--fs-sm);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .open {
    display: flex;
    flex-direction: column;
    width: 96px;
    flex: none;
    color: inherit;
    text-decoration: none;
  }
  .open::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: inherit;
  }
  .open:focus-visible {
    outline: none;
  }
  .li:has(.open:focus-visible) {
    outline: 2px solid var(--focus-ring);
    outline-offset: -2px;
  }
  .pillval {
    white-space: nowrap;
    display: inline-flex;
    align-items: center;
    height: 26px;
    padding: 0 var(--sp-2);
    border-radius: var(--r-sm);
    background: var(--surface-2);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .li:hover .pillval,
  .li.is-hover .pillval {
    background: transparent;
  }
  .spacer {
    flex: 1;
  }
  .ic {
    display: inline-flex;
  }
  .go {
    display: inline-flex;
    color: var(--text-muted);
    flex: none;
  }
  .li:hover .go,
  .li.is-hover .go {
    color: var(--text);
  }
  :global(.iconbtn.more) {
    position: relative;
    z-index: 1;
    flex: none;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: var(--touch);
    height: var(--touch);
    margin: calc(var(--sp-2) * -1) 0;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--text-muted);
    cursor: pointer;
  }
  :global(.iconbtn.more:hover) {
    background: var(--surface);
    color: var(--text);
  }
  :global(.menu-item .grow-r) {
    margin-left: auto;
    padding-left: var(--sp-3);
  }
  @media (max-width: 639px) {
    .li {
      gap: var(--sp-2);
    }
    .open {
      width: 84px;
    }
    :global(.iconbtn.more),
    .li :global(.badge) {
      display: none;
    }
  }
</style>
