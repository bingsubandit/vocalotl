<script lang="ts">
  // "How this is measured" for weight and breathiness (docs/design/mockups/assets/claims.js, VQ.how). The direction wording
  // lives only here (owner, 2026-12-17): the headlines say only higher, lower or within noise.
  import Collapsible from '../design/Collapsible.svelte';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import VoiceQualityHowBody from './VoiceQualityHowBody.svelte';
  let { open = $bindable(false) }: { open?: boolean } = $props();
</script>

<div data-testid="vq-how">
  <Collapsible title="How this is measured" icon={CircleHelp} bind:open>
    <VoiceQualityHowBody />
  </Collapsible>
</div>
