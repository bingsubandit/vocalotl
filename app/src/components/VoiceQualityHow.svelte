<script lang="ts">
  // "How this is measured" for weight and breathiness (docs/design/mockups/assets/claims.js, VQ.how). The direction wording
  // lives only here (owner, 2026-12-17): the headlines say only higher, lower or within noise.
  import Collapsible from '../design/Collapsible.svelte';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import { VQ_BAND_DB, VQ_F0_RANGE_ST } from '../lib/voicequality';
  let { open = $bindable(false) }: { open?: boolean } = $props();
</script>

<div data-testid="vq-how">
  <Collapsible title="How this is measured" icon={CircleHelp} bind:open>
    <p>
      Weight is the difference between the two lowest harmonics of your voice
      (H1–H2). Breathiness is how clearly the voice stands out from the noise in
      it (the cepstral peak, CPPS). Both are measured on steady vowel sounds.
    </p>
    <p>
      We compare each recording with the average of your first 3 recordings on
      the same microphone, at a similar pitch (within {VQ_F0_RANGE_ST.toFixed(1)}
      semitones). The value is the change from that average, in dB. Until you
      have 3, the plain reading is shown.
    </p>
    <p>
      The shaded band shows how much two recordings of the same voice can differ
      by chance: about {VQ_BAND_DB.weight.toFixed(1)} dB for weight and {VQ_BAND_DB.breath.toFixed(1)}
      dB for breathiness in our tests. The sizes are provisional. A change
      inside the band is within noise. At some pitches the weight measurement
      itself can also be off by several dB.
    </p>
    <p>
      A higher weight number usually goes with a lighter, airier sound, and a
      higher breathiness number usually goes with a clearer sound. One weight
      number cannot tell a light voice from a breathy one, so read it together
      with the breathiness number.
    </p>
    <p>
      These measures change from one recording to the next. They are never
      compared with other voices, say nothing about your health, and do not
      feed the gender estimate, the verdicts or Home.
    </p>
  </Collapsible>
</div>
