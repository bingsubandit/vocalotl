<script lang="ts">
  import type { AnalysisResult } from '../lib/analysis';
  import {
    describePitch,
    describeQuality,
    describeScale,
  } from '../lib/describe';
  import {
    placeholder,
    predictor,
    type PredictionResult,
  } from '../lib/prediction';
  import type { Reference } from '../lib/reference';
  import Tabs from '../design/Tabs.svelte';
  import Dialog from '../design/Dialog.svelte';
  import Findings from './Findings.svelte';
  import VoiceMap from './VoiceMap.svelte';

  let {
    result,
    reference,
  }: { result: AnalysisResult; reference: Reference | null } = $props();
  let tab = $state('numbers');
  const mapUser = $derived({
    f0: result.cues.f0MedianHz,
    scale: result.cues.scale,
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
      The recording checks found {problems}
      {problems === 1 ? 'problem' : 'problems'}. The numbers below carry that
      warning; see "Recording checks".
    </p>
  {/if}
  <Tabs {tabs} bind:value={tab}>
    {#snippet children(id)}
      {#if id === 'numbers'}
        <div class="stack">
          <div class="card" data-testid="pitch">
            <h3>Pitch</h3>
            <p class="num big">{pitch.headline}</p>
            <p>{pitch.meaning}</p>
            <p class="small muted">{pitch.sure}</p>
          </div>
          <div class="card" data-testid="resonance">
            <h3>Resonance</h3>
            <p class="num big">{scale.headline}</p>
            <p>{scale.meaning}</p>
            <p class="small muted">{scale.sure}</p>
          </div>
          <div class="card" data-testid="prediction">
            <h3>{placeholder.label}</h3>
            <p>
              {
                prediction?.status === 'unavailable'
                  ? prediction.message
                  : prediction
                    ? prediction.explanation
                    : '...'
              }
            </p>
          </div>
          <p class="small muted">{describeQuality(result.passage)}</p>
          <Dialog
            title="How these numbers are measured"
            trigger="How are these measured?"
          >
            <p>
              The app finds every vowel in your reading by matching it to the
              known text. For each vowel it measures the first three resonances
              (formants) and compares them with the reference vowel norms; the
              resonance scale is the typical ratio, pooled over all vowels, with
              a 95% range from resampling the vowels.
            </p>
            <p>
              Pitch is tracked over the recording; the median is the middle
              value of the voiced moments. All of this runs in your browser; the
              recording is not uploaded.
            </p>
          </Dialog>
        </div>
      {:else if id === 'map'}
        <VoiceMap
          reference={
            reference ?? {
              n: 0,
              f0: [],
              scale: [],
              lo: [],
              hi: [],
              label: [],
            }
          }
          user={mapUser}
        />
      {:else}
        <Findings flags={result.flags} />
      {/if}
    {/snippet}
  </Tabs>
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
