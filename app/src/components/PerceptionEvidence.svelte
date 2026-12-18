<script lang="ts">
  // The evidence tables for the perception estimate, inside the app (no outbound links). Tables, not prose
  // (docs/design/mockups/perception-evidence.html, with the owner's "fewer words" rule of 2026-12-18).
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import FlaskConical from '@lucide/svelte/icons/flask-conical';
  import Lock from '@lucide/svelte/icons/lock';
  import Badge from '../design/Badge.svelte';
  import EvTable from './EvTable.svelte';
  import { BAND_TITLE } from '../lib/perception';
  import {
    BAND_RANGE,
    EARS_BANDS,
    EARS_SUMMARY,
    LISTENERS,
    RERUNS,
    SAA_GROUPS,
    SAA_PITCH,
    TEST1_BANDS,
    TEST1_GROUPS,
    TEST1_STEPS,
    pct1,
  } from '../lib/perceptionEvidence';
  import { loadM3Model } from '../lib/m3';

  let version = $state('');
  void loadM3Model().then(
    (m) => (version = `Model version ${m.version} · ${m.provenance.frozen_json_sha256.slice(0, 8)}`),
    () => undefined,
  );
</script>

<div class="page">
  <a class="back" href="#/perception"><ArrowLeft size={16} aria-hidden="true" />Back</a>
  <div class="ph">
    <h1>Evidence</h1>
    <Badge kind="accent" icon={FlaskConical}>Still being tested</Badge>
  </div>
  <p class="sub">{version}</p>

  <section class="card" aria-labelledby="e1">
    <h2 id="e1">1,254 held-out voices</h2>
    <EvTable
      id="e1"
      head={['Band', 'Score', 'Voices', 'Mean score', 'Labelled female']}
      rows={TEST1_BANDS.map((b, i) => [BAND_TITLE[i], BAND_RANGE[i], b.n, b.mean, pct1(b.f, b.n)])}
      bars={TEST1_BANDS.map((b) => b.f / b.n)}
    />
    <h3 id="e1b">Score against outcome, ten steps</h3>
    <EvTable
      id="e1b"
      head={['Step', 'Voices', 'Mean score', 'Labelled female']}
      rows={TEST1_STEPS.map((r) => [`${r[0]} of 10`, r[1], r[2], r[3]])}
      bars={TEST1_STEPS.map((r) => Number(r[3]))}
    />
    <h3 id="e1c">By dataset</h3>
    <EvTable
      id="e1c"
      head={['Group', 'Voices', 'AUC', 'Calibration error', 'Less certain']}
      rows={TEST1_GROUPS.map((r) => [...r])}
    />
    <p class="src">test1_locked_fold.txt</p>
  </section>

  <section class="card" aria-labelledby="e2">
    <h2 id="e2">EARS: 103 speakers, another setting</h2>
    <EvTable id="e2" head={['Measure', 'Result']} rows={EARS_SUMMARY.map((r) => [...r])} />
    <h3 id="e2a">By band</h3>
    <EvTable
      id="e2a"
      head={['Band', 'Voices', 'Labelled female']}
      rows={EARS_BANDS.map((b, i) => [BAND_TITLE[i], b[0], `${b[1]} of ${b[0]}`])}
      bars={EARS_BANDS.map((b) => b[1] / b[0])}
    />
    <p class="src">test2_ears.txt</p>
  </section>

  <section class="card" aria-labelledby="e3">
    <h2 id="e3">Speech Accent Archive: 2,971 speakers</h2>
    <EvTable id="e3" head={['Group', 'Voices', 'AUC', 'Calibration error']} rows={SAA_GROUPS.map((r) => [...r])} />
    <h3 id="e3a">Weakest at 145 to 165 Hz</h3>
    <EvTable
      id="e3a"
      head={['Median pitch', 'Voices', 'Labelled female', 'AUC', 'Calibration error']}
      rows={SAA_PITCH.map((r) => [...r])}
    />
    <p class="src">test3_saa.txt</p>
  </section>

  <section class="card" aria-labelledby="e4">
    <h2 id="e4">Agreement with listeners: 299 rated voices</h2>
    <EvTable id="e4" head={['Group', 'Voices', 'Agreement', '95 % range']} rows={LISTENERS.map((r) => [...r])} />
    <p class="src">test1_locked_fold.txt, LibriTTS-P</p>
  </section>

  <section class="card" aria-labelledby="e5">
    <h2 id="e5">Re-runs of listening studies: 20 voices</h2>
    <EvTable id="e5" head={['Change', 'Score moved', 'Control']} rows={RERUNS.map((r) => [...r])} />
    <p class="src">test4_perception.txt · direction only</p>
  </section>

  <section class="card" aria-labelledby="e6">
    <h2 id="e6">Not published or not done</h2>
    <ul class="nd">
      <li><Lock size={16} aria-hidden="true" />Trans and non-binary speakers (PTMV): run once, totals not published</li>
      <li><FlaskConical size={16} aria-hidden="true" />Voice-quality measures: tested, not used</li>
      <li><FlaskConical size={16} aria-hidden="true" />New-listener study: not done</li>
    </ul>
  </section>
</div>

<style>
  .page {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
    max-width: 900px;
    width: 100%;
    margin: 0 auto;
  }
  .back {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: var(--touch);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    text-decoration: none;
  }
  .ph {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
  }
  h1 {
    margin: 0;
    font-size: var(--fs-2xl);
  }
  .sub {
    margin: calc(var(--sp-3) * -1) 0 0;
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
  .card h2 {
    margin: 0 0 var(--sp-3);
    font-size: var(--fs-md);
    font-family: var(--font-display);
  }
  .card h3 {
    margin: var(--sp-5) 0 var(--sp-2);
    font-size: var(--fs-sm);
    font-family: var(--font-sans);
    color: var(--text-muted);
  }
  .src {
    margin: var(--sp-3) 0 0;
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .nd {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    font-size: var(--fs-sm);
  }
  .nd li {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
  }
  .nd :global(svg) {
    flex: none;
    margin-top: 2px;
    color: var(--text-muted);
  }
</style>
