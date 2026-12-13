<script lang="ts">
  // The microphone in use, top right of focus mode; a menu to choose another input (earbuds, a phone, an external mic).
  // Disabled while a take is running. Labels come from the browser after the microphone permission.
  import { DropdownMenu } from 'bits-ui';
  import Mic from '@lucide/svelte/icons/mic';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import type { MicInfo } from '../lib/micpref';
  let {
    label,
    mics,
    current,
    disabled = false,
    onpick,
    onopen,
  }: {
    label: string;
    mics: MicInfo[];
    current: string | undefined;
    disabled?: boolean;
    onpick: (id: string) => void;
    onopen?: () => void;
  } = $props();
</script>

<DropdownMenu.Root onOpenChange={(o) => o && onopen?.()}>
  <DropdownMenu.Trigger
    class="micpick"
    {disabled}
    title={disabled ? 'Finish the take to change microphone' : label}
    data-testid="mic-picker"
  >
    <Mic size={14} aria-hidden="true" />
    <span class="name"
      ><span class="sr-only">Microphone: </span>{label || 'Microphone'}</span
    >
    <ChevronDown size={12} aria-hidden="true" />
  </DropdownMenu.Trigger>
  <DropdownMenu.Portal>
    <DropdownMenu.Content class="menu" align="end" sideOffset={8}>
      <DropdownMenu.Group>
        <DropdownMenu.GroupHeading class="menu-head"
          >Microphone</DropdownMenu.GroupHeading
        >
        <DropdownMenu.RadioGroup value={current ?? ''} onValueChange={onpick}>
          {#each mics as m (m.id)}
            <DropdownMenu.RadioItem
              value={m.id}
              class="menu-item"
              data-testid="mic-option"
            >
              {m.label}
            </DropdownMenu.RadioItem>
          {/each}
        </DropdownMenu.RadioGroup>
      </DropdownMenu.Group>
    </DropdownMenu.Content>
  </DropdownMenu.Portal>
</DropdownMenu.Root>

<style>
  :global(.micpick) {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    max-width: 100%;
    height: 28px;
    padding: 0 var(--sp-3);
    border: 0;
    border-radius: var(--r-full);
    background: var(--surface-2);
    color: var(--text-muted);
    font: inherit;
    font-size: var(--fs-xs);
    font-weight: var(--fw-medium);
    cursor: pointer;
    transition: background-color var(--dur-instant) var(--ease-standard);
  }
  :global(.micpick:hover:not(:disabled)) {
    background: var(--surface-3);
  }
  :global(.micpick:disabled) {
    cursor: default;
    opacity: 0.7;
  }
  :global(.micpick svg) {
    flex: none;
  }
  .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
</style>
