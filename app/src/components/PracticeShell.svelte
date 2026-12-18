<script lang="ts">
  // Focus-mode frame of the practice screens (live pitch, drills): a header with close, title or steps and the microphone
  // picker; a centred column; a dock with the controls at the bottom. Design: docs/design/mockups/practice-live.html.
  import { onMount, type Snippet } from 'svelte';
  import FocusHeader from '../design/FocusHeader.svelte';
  import type { MicInfo } from '../lib/micpref';
  import { media } from '../lib/media.svelte';
  let {
    title,
    steps = [],
    current = 0,
    onclose,
    mic = '',
    mics = [],
    micId,
    micLocked = false,
    onmic,
    onmics,
    children,
    dock,
  }: {
    title?: string;
    steps?: string[];
    current?: number;
    onclose: () => void;
    mic?: string;
    mics?: MicInfo[];
    micId?: string;
    micLocked?: boolean;
    onmic?: (id: string) => void;
    onmics?: () => void;
    children: Snippet;
    dock?: Snippet;
  } = $props();
  let main: HTMLElement | undefined = $state();
  onMount(() => main?.focus());
</script>

<FocusHeader {steps} {current} {title} {onclose} closeLabel={undefined} mic={mic || 'Microphone'} {mics} {micId} {micLocked} {onmic} {onmics} />
<main class="stack pmain" class:compact={media.compact} id="main" tabindex="-1" bind:this={main}>
  {@render children()}
</main>
{#if dock}
  <section class="dock" aria-label="Controls">
    <div class="in">{@render dock()}</div>
  </section>
{/if}

<style>
  .pmain {
    width: 100%;
    max-width: 880px;
    margin: 0 auto;
    padding: var(--sp-8) var(--sp-6) 160px;
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .pmain > :global(*) {
    margin-top: 0;
  }
  .pmain.compact {
    padding: var(--sp-5) var(--sp-4) 150px;
  }
  .pmain:focus {
    outline: none;
  }
  .dock {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: var(--z-nav);
    background: var(--surface);
    border-top: 1px solid var(--border);
    box-shadow: var(--elev-3);
  }
  .in {
    max-width: 880px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: var(--sp-5);
    padding: var(--sp-4) var(--sp-6);
  }
  @media (max-width: 639px) {
    .in {
      gap: var(--sp-3);
      padding: var(--sp-3) var(--sp-4);
    }
  }
</style>
