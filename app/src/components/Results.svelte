<script lang="ts">
  import type { AnalysisResult } from '../lib/analysis';
  import {
    describePitch,
    describeQuality,
    describeScale,
  } from '../lib/describe';
  import { groupBands } from '../lib/bands';
  import { predictor, type PredictionResult } from '../lib/prediction';
  import type { Reference } from '../lib/reference';
  import Dialog from '../design/Dialog.svelte';
  import ChecksChip from './ChecksChip.svelte';
  import NearList from './NearList.svelte';
  import MetricCard from './MetricCard.svelte';
  import VoiceMap from './VoiceMap.svelte';
  import Waveform from './Waveform.svelte';
  import AudioWaveform from '@lucide/svelte/icons/audio-waveform';
  import Gauge from '@lucide/svelte/icons/gauge';
  import Maximize2 from '@lucide/svelte/icons/maximize-2';

  let {
    result,
    reference,
    sessionId,
  }: {
    result: AnalysisResult;
    reference: Reference | null;
    /** The stored session being shown; its recording, if kept, appears as a waveform. */
    sessionId?: string;
  } = $props();
  const EMPTY: Reference = {
    n: 0,
    f0: [],
    scale: [],
    lo: [],
    hi: [],
    label: [],
    corpus: [],
  };
  const mapUser = $derived({
    f0: result.cues.f0MedianHz,
    scale: result.cues.scale,
    f0Ci: result.cues.f0MedianCi,
    ci: result.cues.scaleCi,
  });
  const pitch = $derived(describePitch(result.cues));
  const scale = $derived(describeScale(result.cues, reference));
  let prediction = $state<PredictionResult | null>(null);
  $effect(() => {
    void predictor.predict(result.cues).then((p) => (prediction = p));
  });
</script>

<section class="stack" aria-labelledby="res-h">
  <div class="head">
    <h2 id="res-h">Your results</h2>
    <ChecksChip flags={result.flags} />
  </div>
  {#if sessionId}
    <Waveform id={sessionId} />
  {/if}
  <div class="cols">
    <div class="stack">
      <MetricCard
        testid="pitch"
        title="Pitch"
        icon={AudioWaveform}
        value={result.cues.f0MedianHz}
        ci={result.cues.f0MedianCi ?? null}
        unit="Hz"
        log
        line={pitch.line}
        missing={
          Number.isFinite(result.cues.f0MedianHz) ? undefined : pitch.headline
        }
        female={groupBands(reference, 'F', 'f0')}
        male={groupBands(reference, 'M', 'f0')}
      />
      <MetricCard
        testid="resonance"
        title="Resonance"
        icon={Gauge}
        value={result.cues.scale}
        ci={result.cues.scaleCi}
        digits={2}
        line={scale.line}
        female={groupBands(reference, 'F', 'scale')}
        male={groupBands(reference, 'M', 'scale')}
      />
    </div>
    <div class="card mapcard">
      <div class="maphead">
        <h3>Where you are on the map</h3>
        <a class="btn ghost" href="#/map"
          ><Maximize2 size={16} aria-hidden="true" />Open the map</a
        >
      </div>
      <!-- TODO(step 2): pass variant="preview" once VoiceMap has it, and drop the .near rule below. -->
      <div class="mapwrap">
        <VoiceMap reference={reference ?? EMPTY} user={mapUser} />
      </div>
    </div>
  </div>
  {#if reference}
    <NearList
      {reference}
      f0={result.cues.f0MedianHz}
      scale={result.cues.scale}
    />
  {/if}
  <p class="pred muted small" data-testid="prediction">
    <strong>Prediction:</strong>
    {
      prediction?.status === 'unavailable'
        ? prediction.message
        : prediction
          ? prediction.explanation
          : '...'
    }
  </p>
  <Dialog
    title="How these numbers are measured"
    trigger="How are these measured?"
  >
    <p>
      The app matches your reading to the known text to find every vowel,
      measures its first three resonances (formants) and compares them with the
      reference vowel norms. The resonance scale is the typical ratio over all
      vowels. Pitch is tracked over the recording. All of this runs in your
      browser; nothing is uploaded.
    </p>
    <p>{pitch.detail}</p>
    <p>{scale.detail}</p>
    <p>{describeQuality(result.passage)}</p>
    <p>
      The reference speakers are {reference?.n ?? 0} voices from open corpora
      (LibriSpeech, VCTK), shown by the label in the corpus metadata, which may
      not match how each person describes themselves.
    </p>
    <p>
      Voice clips: LibriSpeech (Panayotov et al., 2015) and VCTK (Yamagishi et
      al., University of Edinburgh), both
      <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
      Clips are loudness-normalised and re-encoded.
    </p>
  </Dialog>
</section>

<style>
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
  }
  .head h2 {
    margin: var(--space-3) 0;
  }
  .cols {
    display: grid;
    gap: var(--space-4);
    align-items: start;
  }
  @media (min-width: 900px) {
    .cols {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
    }
  }
  h3 {
    margin-top: 0;
  }
  .maphead {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
  }
  .maphead h3 {
    margin: 0;
    font-size: var(--text-md);
  }
  /* The map component still carries its own "Voices near you" list; this page has the only one. */
  .mapwrap :global(section.near) {
    display: none;
  }
  .pred {
    margin: 0;
  }
</style>
