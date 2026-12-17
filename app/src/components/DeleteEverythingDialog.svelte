<script lang="ts">
  // "Delete everything?" (design: docs/design/mockups/settings-delete.html): what will go, then a typed confirmation.
  import { AlertDialog } from 'bits-ui';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import Cloud from '@lucide/svelte/icons/cloud';
  import Button from '../design/Button.svelte';
  import IconBadge from '../design/IconBadge.svelte';

  let {
    open = $bindable(false),
    summary,
    cloudName = '',
    onconfirm,
  }: {
    open?: boolean;
    /** What is on this device, e.g. "7 sessions, 3 recordings". */
    summary: string;
    /** The cloud destination this browser is signed in to; its saved data is deleted too. Empty: none. */
    cloudName?: string;
    onconfirm: () => void;
  } = $props();
  let typed = $state('');
  $effect(() => {
    if (open) typed = '';
  });
  const ok = $derived(typed.trim() === 'DELETE');
</script>

<AlertDialog.Root bind:open>
  <AlertDialog.Portal>
    <AlertDialog.Overlay class="overlay" />
    <AlertDialog.Content class="dialog" data-testid="confirm-wipe">
      <div class="dh">
        <span class="danger-badge"
          ><IconBadge icon={Trash2} name="trash-2" size={44}
        /></span>
        <AlertDialog.Title class="dialog-title"
          >Delete everything?</AlertDialog.Title
        >
      </div>
      <AlertDialog.Description class="small muted">
        This cannot be undone.
      </AlertDialog.Description>
      <ul class="facts">
        <li>
          <span class="fi"><HardDrive size={20} aria-hidden="true" /></span>
          <b>This device: {summary}</b>
        </li>
        {#if cloudName}
          <li>
            <span class="fi"><Cloud size={20} aria-hidden="true" /></span>
            <b>{cloudName}</b>
          </li>
        {/if}
      </ul>
      <div class="field">
        <label for="confirm-type">Type DELETE to confirm</label>
        <input
          id="confirm-type"
          bind:value={typed}
          autocomplete="off"
          autocapitalize="off"
          spellcheck="false"
          data-testid="confirm-wipe-type"
        />
      </div>
      <div class="foot">
        <AlertDialog.Cancel>
          {#snippet child({ props })}
            <Button variant="secondary" {...props}>Cancel</Button>
          {/snippet}
        </AlertDialog.Cancel>
        <AlertDialog.Action>
          {#snippet child({ props })}
            <Button
              variant="danger"
              icon={Trash2}
              {...props}
              disabled={!ok}
              onclick={onconfirm}
              data-testid="confirm-wipe-yes"
              >Delete everything</Button
            >
          {/snippet}
        </AlertDialog.Action>
      </div>
    </AlertDialog.Content>
  </AlertDialog.Portal>
</AlertDialog.Root>

<style>
  .dh {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
  }
  .dh :global(.dialog-title) {
    margin: 0;
  }
  .danger-badge :global(.badge) {
    background: var(--danger-soft);
    color: var(--danger);
  }
  .facts {
    list-style: none;
    margin: var(--sp-3) 0 var(--sp-4);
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
  .field {
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
  }
  .field label {
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .field input {
    height: var(--touch);
    border: 1.5px solid var(--border-strong);
    border-radius: var(--r-sm);
    background: var(--surface);
    color: var(--text);
    padding: 0 var(--sp-3);
    font-family: var(--font-mono);
    font-size: var(--fs-md, 1rem);
  }
  .foot {
    display: flex;
    gap: var(--sp-3);
    justify-content: flex-end;
    padding-top: var(--sp-4);
  }
</style>
