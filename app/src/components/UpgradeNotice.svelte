<script lang="ts">
  // One-time notice for people who had data before the storage settings existed (design:
  // docs/design/mockups/upgrade-notice.html). Nothing is moved or deleted: only new recordings are affected.
  import { Dialog } from 'bits-ui';
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import Check from '@lucide/svelte/icons/check';
  import Hourglass from '@lucide/svelte/icons/hourglass';
  import Button from '../design/Button.svelte';
  import IconBadge from '../design/IconBadge.svelte';

  let {
    sessions,
    recordings,
    onkeep,
    onclose,
  }: {
    sessions: number;
    recordings: number;
    onkeep: () => void;
    onclose: () => void;
  } = $props();
  const n = (k: number, one: string, many: string) =>
    `${k} ${k === 1 ? one : many}`;
  const saved = $derived(
    recordings > 0
      ? `Your ${n(sessions, 'session', 'sessions')} and ${n(recordings, 'recording', 'recordings')} are`
      : `Your ${n(sessions, 'session', 'sessions')} ${sessions === 1 ? 'is' : 'are'}`,
  );
</script>

<Dialog.Root
  open
  onOpenChange={(o) => {
    if (!o) onclose();
  }}
>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="dialog upgrade" data-testid="upgrade-notice">
      <div class="dh">
        <IconBadge icon={HardDrive} name="hard-drive" size={44} />
        <Dialog.Title class="dialog-title">
          Recordings are no longer kept by default
        </Dialog.Title>
      </div>
      <Dialog.Description class="sr-only">
        What changes for your saved sessions and recordings.
      </Dialog.Description>
      <ul class="facts">
        <li>
          <span class="fi"><Check size={20} aria-hidden="true" /></span>
          <b>{saved} still saved.</b>
        </li>
        <li>
          <span class="fi"><Hourglass size={20} aria-hidden="true" /></span>
          <b>New recordings need Keep recordings turned on.</b>
        </li>
      </ul>
      <div class="foot">
        <Button
          variant="secondary"
          onclick={onclose}
          data-testid="upgrade-later"
          >Not now</Button
        >
        <Button
          variant="primary"
          icon={HardDrive}
          onclick={onkeep}
          data-testid="upgrade-keep"
          >Keep recordings</Button
        >
      </div>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.dialog.upgrade) {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
    width: min(92vw, 560px);
  }
  .dh {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
  }
  .dh :global(.dialog-title) {
    margin: 0;
  }
  .facts {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
  }
  .facts li {
    display: flex;
    gap: var(--sp-3);
    align-items: center;
  }
  .fi {
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: var(--r-md);
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
    flex: none;
  }
  .foot {
    display: flex;
    gap: var(--sp-3);
    justify-content: flex-end;
    padding-top: var(--sp-2);
  }
  @media (max-width: 639px) {
    :global(.dialog.upgrade) {
      top: auto;
      bottom: 0;
      left: 0;
      transform: none;
      width: 100%;
      border-radius: var(--r-xl) var(--r-xl) 0 0;
    }
    .foot {
      flex-direction: column-reverse;
    }
    .foot :global(.btn) {
      width: 100%;
    }
  }
</style>
