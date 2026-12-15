<script lang="ts">
  // Focus mode (sound check, reading): navigation is hidden; this bar carries a close button and the stepper
  // (Sound check, Read, Result). `current` is the 0-based step in progress.
  import X from '@lucide/svelte/icons/x';
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import Button from './Button.svelte';
  import Check from '@lucide/svelte/icons/check';
  import IconButton from './IconButton.svelte';
  import MicPicker from './MicPicker.svelte';
  import type { MicInfo } from '../lib/micpref';
  let {
    steps,
    current,
    onclose,
    closeLabel,
    mic,
    mics = [],
    micId,
    micLocked = false,
    onmic,
    onmics,
  }: {
    steps: string[];
    current: number;
    onclose: () => void;
    /** Set: the leading control is a text button with an arrow ("Back") instead of the close icon. */
    closeLabel?: string;
    /** Name of the microphone in use, shown top right as a picker. */
    mic?: string;
    mics?: MicInfo[];
    micId?: string;
    /** True while a take runs: the microphone cannot change. */
    micLocked?: boolean;
    onmic?: (id: string) => void;
    /** The menu opened: refresh the list of inputs. */
    onmics?: () => void;
  } = $props();
</script>

<header class="fhead">
  {#if closeLabel}
    <Button
      variant="ghost"
      icon={ArrowLeft}
      onclick={onclose}
      data-testid="focus-close"
      >{closeLabel}</Button
    >
  {:else}
    <IconButton
      icon={X}
      label="Close"
      onclick={onclose}
      data-testid="focus-close"
    />
  {/if}
  <ol class="stepper" aria-label="Steps">
    {#each steps as s, i (s)}
      {#if i > 0}
        <li class="ln" aria-hidden="true"></li>
      {/if}
      <li
        class="st"
        class:done={i < current}
        class:cur={i === current}
        aria-current={i === current ? 'step' : undefined}
      >
        <span class="n">
          {#if i < current}
            <Check size={14} aria-hidden="true" />
          {:else}
            {i + 1}
          {/if}
        </span>
        <span class="lbl"
          >{s}
          {#if i < current}
            <span class="sr-only"> (done)</span>
          {/if}
        </span>
      </li>
    {/each}
  </ol>
  <span class="end">
    {#if mic && onmic}
      <MicPicker
        label={mic}
        {mics}
        current={micId}
        disabled={micLocked}
        onpick={onmic}
        onopen={onmics}
      />
    {/if}
  </span>
</header>

<style>
  .fhead {
    position: sticky;
    top: 0;
    z-index: var(--z-nav);
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: var(--sp-3);
    height: 64px;
    padding: 0 var(--sp-6);
    background: color-mix(in srgb, var(--bg) 90%, transparent);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
  }
  .fhead > :global(.iconbtn),
  .fhead > :global(.btn) {
    justify-self: start;
  }
  .end {
    justify-self: end;
    min-width: 0;
    max-width: 100%;
  }
  .stepper {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: var(--sp-2);
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
    color: var(--text-muted);
  }
  .st {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .n {
    display: grid;
    place-items: center;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    border: 1.5px solid var(--border-strong);
    font-size: var(--fs-xs);
    font-weight: var(--fw-bold);
  }
  .done .n {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--on-accent);
  }
  .cur {
    color: var(--text);
  }
  .cur .n {
    border-color: var(--accent);
    color: var(--accent-link, var(--accent));
    box-shadow: 0 0 0 3px var(--accent-soft);
  }
  .ln {
    width: 28px;
    height: 2px;
    background: var(--border);
  }
  @media (max-width: 639px) {
    .fhead {
      padding: 0 var(--sp-2) 0 var(--sp-2);
    }
    .fhead {
      grid-template-columns: auto 1fr minmax(0, 9.5rem);
      gap: var(--sp-2);
    }
    .lbl {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
  }
</style>
