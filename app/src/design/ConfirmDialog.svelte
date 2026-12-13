<script lang="ts">
  // Confirmation dialog: names the action on both buttons ("Delete session" / "Keep session"), never OK / Cancel.
  import { AlertDialog } from 'bits-ui';
  import Button from './Button.svelte';
  let {
    open = $bindable(false),
    title,
    body,
    confirm,
    cancel,
    danger = true,
    onconfirm,
    testid,
  }: {
    open?: boolean;
    title: string;
    body: string;
    confirm: string;
    cancel: string;
    danger?: boolean;
    onconfirm: () => void;
    testid?: string;
  } = $props();
</script>

<AlertDialog.Root bind:open>
  <AlertDialog.Portal>
    <AlertDialog.Overlay class="overlay" />
    <AlertDialog.Content class="dialog" data-testid={testid}>
      <AlertDialog.Title class="dialog-title">{title}</AlertDialog.Title>
      <AlertDialog.Description class="muted">{body}</AlertDialog.Description>
      <div class="actions">
        <AlertDialog.Cancel>
          {#snippet child({ props })}
            <Button variant="ghost" {...props}>{cancel}</Button>
          {/snippet}
        </AlertDialog.Cancel>
        <AlertDialog.Action>
          {#snippet child({ props })}
            <Button
              variant={danger ? 'danger' : 'primary'}
              {...props}
              onclick={onconfirm}
              data-testid={testid ? `${testid}-yes` : undefined}
              >{confirm}</Button
            >
          {/snippet}
        </AlertDialog.Action>
      </div>
    </AlertDialog.Content>
  </AlertDialog.Portal>
</AlertDialog.Root>

<style>
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: var(--sp-3);
    margin-top: var(--sp-5);
  }
</style>
