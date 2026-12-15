<script lang="ts">
  // "Before you record" (design: docs/design/mockups/first-use.html): shown once, before the first sound check. What the
  // app does with your voice, then the three storage decisions. The Back and stepper live in the focus header.
  import ShieldCheck from '@lucide/svelte/icons/shield-check';
  import Mic from '@lucide/svelte/icons/mic';
  import Button from '../design/Button.svelte';
  import StorageDecisions from './StorageDecisions.svelte';
  import { registeredDestinations } from '../lib/destination';
  import { storageSettings } from '../lib/settingsStore.svelte';

  let {
    oncontinue,
    destinations = registeredDestinations(),
  }: {
    oncontinue: () => void;
    destinations?: ReturnType<typeof registeredDestinations>;
  } = $props();
</script>

<div class="fu">
  <h1 data-autofocus tabindex="-1">Before you record</h1>
  <ul class="facts" aria-label="What happens to your recording">
    <li>
      <span class="fi"><ShieldCheck size={22} aria-hidden="true" /></span>
      <b>Analysis happens on this device.</b>
    </li>
    <li>
      <span class="fi"><Mic size={22} aria-hidden="true" /></span>
      <b>The microphone is used only while you record.</b>
    </li>
  </ul>
  <StorageDecisions
    bind:keepRecordings={storageSettings.keepRecordings}
    bind:keepProgress={storageSettings.keepProgress}
    bind:destinationId={storageSettings.destinationId}
    {destinations}
    idPrefix="fu"
  />
  <p class="small muted">
    Change these later in <a href="#/settings">Settings</a>.
  </p>
</div>

<div class="dock">
  <div class="in">
    <Button
      variant="primary"
      size="lg"
      onclick={oncontinue}
      data-testid="first-use-continue"
      >Continue</Button
    >
  </div>
</div>

<style>
  .fu {
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .fu h1 {
    font-size: var(--fs-3xl);
    margin: 0;
    outline: none;
  }
  @media (max-width: 639px) {
    .fu h1 {
      font-size: var(--fs-2xl);
    }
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
    padding: var(--sp-4) var(--sp-6);
  }
  .in :global(.btn) {
    flex: 1;
    max-width: 420px;
    margin: 0 auto;
  }
</style>
