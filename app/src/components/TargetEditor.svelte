<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  import { Dialog } from 'bits-ui';
  import Target from '@lucide/svelte/icons/target';
  import X from '@lucide/svelte/icons/x';
  import Button from '../design/Button.svelte';
  import { parseBand, type Targets } from '../lib/progress';

  // Set or clear the target ranges (pitch in Hz, resonance as a percentage of the reference). Stored on this device by the parent.
  let { targets, onsave }: { targets: Targets; onsave: (t: Targets) => void } =
    $props();
  let open = $state(false);
  let pLo = $state('');
  let pHi = $state('');
  let sLo = $state('');
  let sHi = $state('');
  let errors = $state<string[]>([]);

  $effect(() => {
    if (!open) return;
    pLo = targets.pitch ? String(targets.pitch[0]) : '';
    pHi = targets.pitch ? String(targets.pitch[1]) : '';
    sLo = targets.scale ? String(resPct(targets.scale[0])) : '';
    sHi = targets.scale ? String(resPct(targets.scale[1])) : '';
    errors = [];
  });
  function save() {
    const p = parseBand(pLo, pHi, 'Pitch');
    const s = parseBand(sLo, sHi, 'Resonance');
    errors = [p.error, s.error].filter((e): e is string => !!e);
    if (errors.length) return;
    onsave({
      pitch: p.band,
      scale: s.band ? [s.band[0] / 100, s.band[1] / 100] : null,
    });
    open = false;
  }
  function clear() {
    onsave({ pitch: null, scale: null });
    open = false;
  }
  const has = $derived(!!targets.pitch || !!targets.scale);
</script>

<Dialog.Root bind:open>
  <Dialog.Trigger class="btn secondary" data-testid="set-target">
    <Target size={18} aria-hidden="true" />
    Targets
  </Dialog.Trigger>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="dialog">
      <Dialog.Title class="dialog-title">Your target</Dialog.Title>
      <Dialog.Description class="muted">
        The range you want to reach. It is shown as a shaded band on the charts.
        Leave both boxes empty to have no target. It is saved only on this
        device.
      </Dialog.Description>
      <form
        class="stack"
        onsubmit={(e) => {
          e.preventDefault();
          save();
        }}
      >
        <fieldset>
          <legend>Pitch (Hz)</legend>
          <label
            >From
            <input
              type="text"
              inputmode="decimal"
              bind:value={pLo}
              data-testid="t-pitch-lo"
          /></label>
          <label
            >To
            <input
              type="text"
              inputmode="decimal"
              bind:value={pHi}
              data-testid="t-pitch-hi"
          /></label>
        </fieldset>
        <fieldset>
          <legend>Resonance (%)</legend>
          <label
            >From
            <input
              type="text"
              inputmode="decimal"
              bind:value={sLo}
              data-testid="t-scale-lo"
          /></label>
          <label
            >To
            <input
              type="text"
              inputmode="decimal"
              bind:value={sHi}
              data-testid="t-scale-hi"
          /></label>
        </fieldset>
        {#if errors.length}
          <ul class="err" role="alert">
            {#each errors as e (e)}
              <li>{e}</li>
            {/each}
          </ul>
        {/if}
        <div class="row">
          <Button variant="primary" type="submit" data-testid="t-save"
            >Save target</Button
          >
          {#if has}
            <Button variant="ghost" type="button" onclick={clear}
              >Clear target</Button
            >
          {/if}
          <Dialog.Close class="btn ghost">
            <X size={18} aria-hidden="true" />Cancel
          </Dialog.Close>
        </div>
      </form>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  fieldset {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-md);
    padding: var(--space-3);
    margin: 0;
  }
  legend {
    font-weight: 600;
    padding: 0 var(--space-2);
  }
  label {
    display: grid;
    gap: var(--space-1);
    font-size: var(--text-sm);
    color: var(--text-muted);
  }
  input {
    min-height: var(--touch);
    width: 7rem;
    padding: 0 var(--space-3);
    font: inherit;
    color: var(--text);
    background: var(--surface);
    border: 2px solid var(--border-strong);
    border-radius: var(--radius-md);
  }
  input:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 2px;
  }
  .err {
    margin: 0;
    padding-left: var(--space-4);
    color: var(--warn);
  }
</style>
