<script lang="ts">
  import { Dialog } from 'bits-ui';
  import X from '@lucide/svelte/icons/x';
  let { open = $bindable(false), version }: { open: boolean; version: string } =
    $props();
</script>

<Dialog.Root bind:open>
  <Dialog.Portal>
    <Dialog.Overlay class="overlay" />
    <Dialog.Content class="dialog">
      <Dialog.Title class="dialog-title">About vocalotl</Dialog.Title>
      <div class="stack">
        <p>
          Version {version}. Early version: it measures your pitch and resonance
          and shows where they sit among reference voices; there is no
          prediction yet. Recordings and sessions stay in your browser.
        </p>
        <p>
          Reference voices: LibriSpeech (Panayotov et al., 2015) and VCTK
          (Yamagishi et al., University of Edinburgh), both
          <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
          Female and Male are the labels in those corpora's metadata, which may
          not match how each person describes themselves.
        </p>
        <p>
          Icons: Lucide (ISC licence). Headings: Outfit (SIL Open Font Licence
          1.1).
        </p>
      </div>
      <Dialog.Close class="btn primary dialog-close">
        <X size={18} aria-hidden="true" />
        Close
      </Dialog.Close>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>
