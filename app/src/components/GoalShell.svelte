<script lang="ts">
  // Focus-mode frame of the goal screens: header (close or back, steps or a title), a centred column, a dock with the one
  // main action. Mockups: docs/design/mockups/goal-start.html, goal-edit.html.
  import { onMount, type Snippet } from 'svelte';
  import FocusHeader from '../design/FocusHeader.svelte';
  import { media } from '../lib/media.svelte';
  let {
    steps = [],
    current = 0,
    title,
    onclose,
    closeLabel,
    wide = false,
    children,
    dock,
  }: {
    steps?: string[];
    current?: number;
    title?: string;
    onclose: () => void;
    closeLabel?: string;
    wide?: boolean;
    children: Snippet;
    dock: Snippet;
  } = $props();
  let main: HTMLElement | undefined = $state();
  onMount(() => main?.focus());
</script>

<FocusHeader {steps} {current} {title} {onclose} {closeLabel} />
<main class="stack gmain" class:wide class:compact={media.compact} id="main" tabindex="-1" bind:this={main}>
  {@render children()}
</main>
<section class="dock" aria-label="Actions">
  <div class="in">{@render dock()}</div>
</section>

<style>
  .gmain {
    width: 100%;
    max-width: 880px;
    margin: 0 auto;
    padding: var(--sp-8) var(--sp-6) 160px;
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .gmain.wide {
    max-width: 1160px;
  }
  .gmain > :global(*) {
    margin-top: 0;
  }
  .gmain.compact {
    padding: var(--sp-5) var(--sp-4) 150px;
  }
  .gmain:focus {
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
    max-width: 760px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    gap: var(--sp-5);
    padding: var(--sp-4) var(--sp-6);
  }
  .in > :global(.btn) {
    flex: 1;
    max-width: 420px;
    margin: 0 auto;
  }
  @media (max-width: 639px) {
    .in {
      gap: var(--sp-3);
      padding: var(--sp-3) var(--sp-4);
    }
  }
</style>
