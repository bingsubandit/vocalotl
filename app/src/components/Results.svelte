<script lang="ts">
  import type { AnalysisResult } from '../lib/analysis';
  import {
    describePitch,
    describeQuality,
    describeScale,
  } from '../lib/describe';
  import { predictor, type PredictionResult } from '../lib/prediction';
  import type { Reference } from '../lib/reference';
  import Tabs from '../design/Tabs.svelte';
  import Dialog from '../design/Dialog.svelte';
  import Findings from './Findings.svelte';
  import VoiceMap from './VoiceMap.svelte';

  let {
    result,
    reference,
  }: { result: AnalysisResult; reference: Reference | null } = $props();
  const EMPTY: Reference = {
    n: 0,
    f0: [],
    scale: [],
    lo: [],
    hi: [],
    label: [],
    corpus: [],
  };
  let tab = $state('numbers');
  const mapUser = $derived({
    f0: result.cues.f0MedianHz,
    scale: result.cues.scale,
    f0Ci: result.cues.f0MedianCi,
    ci: result.cues.scaleCi,
  });
  const pitch = $derived(describePitch(result.cues));
  const scale = $derived(describeScale(result.cues, reference));
  const problems = $derived(
    result.flags.filter((f) => f.level === 'problem').length,
  );
  let prediction = $state<PredictionResult | null>(null);
  $effect(() => {
    void predictor.predict(result.cues).then((p) => (prediction = p));
  });
  const tabs = $derived([
    { id: 'numbers', label: 'Your numbers' },
    { id: 'map', label: 'Map' },
    {
      id: 'checks',
      label: problems ? `Recording checks (${problems})` : 'Recording checks',
    },
  ]);
</script>

<section class="stack" aria-labelledby="res-h">
  <h2 id="res-h">Your results</h2>
  {#if problems}
    <p class="notice" role="status">
      {problems}
      {problems === 1 ? 'problem' : 'problems'} in the recording: see "Recording
      checks".
    </p>
  {/if}
  <Tabs {tabs} bind:value={tab}>
    {#snippet children(id)}
      {#if id === 'numbers'}
        <div class="stack">
          <div class="card" data-testid="pitch">
            <h3>Pitch</h3>
            <p class="num big">{pitch.headline}</p>
            <p class="muted">{pitch.line}</p>
          </div>
          <div class="card" data-testid="resonance">
            <h3>Resonance</h3>
            <p class="num big">{scale.headline}</p>
            <p class="muted">{scale.line}</p>
          </div>
          <div class="card" data-testid="prediction">
            <h3>Prediction</h3>
            <p class="muted">
              {
                prediction?.status === 'unavailable'
                  ? prediction.message
                  : prediction
                    ? prediction.explanation
                    : '...'
              }
            </p>
          </div>
        </div>
      {:else if id === 'map'}
        <VoiceMap reference={reference ?? EMPTY} user={mapUser} />
      {:else}
        <Findings flags={result.flags} />
      {/if}
    {/snippet}
  </Tabs>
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
  .big {
    font-size: var(--text-xl);
    margin: 0 0 var(--space-2);
  }
  h3 {
    margin-top: 0;
  }
</style>
