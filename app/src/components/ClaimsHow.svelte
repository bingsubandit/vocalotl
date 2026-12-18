<script lang="ts">
  // "How we decide": the rule and the registered rates, in one disclosure (owner round 2: the rates only here). Numbers are
  // from docs/research/pitch-sdc-locked-results.md and docs/design/progress-drive-vq-review-1.md.
  import Collapsible from '../design/Collapsible.svelte';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import { SDC_F0_REL, SDC_SCALE_REL } from '../lib/change';

  let { open = $bindable(false) }: { open?: boolean } = $props();
  const st = (12 * Math.log2(1 + SDC_F0_REL)).toFixed(1);
  const res = (SDC_SCALE_REL * 100).toFixed(1);
  // how often a real change of this size shows as clear in our tests
  const RATES = [
    { label: 'Pitch 2 st', pct: 14 },
    { label: 'Pitch 3 st', pct: 27 },
    { label: 'Resonance 3%', pct: 8 },
    { label: 'Resonance 5%', pct: 20 },
  ];
</script>

<div data-testid="claims-how">
  <Collapsible title="How we decide" icon={CircleHelp} bind:open>
    <p class="rule">
      <b>Clear</b> = more than measurement error: pitch <b>{st} st</b>,
      resonance <b>{res}%</b>
    </p>
    <p class="cap">A real change shows as clear</p>
    <ul class="rates">
      {#each RATES as r (r.label)}
        <li>
          <span>{r.label}</span>
          <span class="bar" aria-hidden="true"><i style:width="{r.pct}%"></i></span>
          <b>{r.pct}%</b>
        </li>
      {/each}
    </ul>
    <p class="cap">Same microphone only. False alarms: about 1 in 25.</p>
  </Collapsible>
</div>

<style>
  p {
    margin: 0;
  }
  .rule {
    font-variant-numeric: tabular-nums;
  }
  .cap {
    color: var(--text-muted);
    font-size: var(--fs-sm);
    margin-top: var(--sp-2);
  }
  .rates {
    list-style: none;
    margin: var(--sp-2) 0 0;
    padding: 0;
    display: grid;
    gap: var(--sp-2);
    max-width: 420px;
    font-size: var(--fs-sm);
    font-variant-numeric: tabular-nums;
  }
  .rates li {
    display: grid;
    grid-template-columns: 8.5em 1fr 3em;
    align-items: center;
    gap: var(--sp-3);
  }
  .rates b {
    text-align: right;
  }
  .bar {
    height: 8px;
    border-radius: var(--r-full);
    background: var(--surface-2);
    overflow: hidden;
  }
  .bar i {
    display: block;
    height: 100%;
    background: var(--accent-data);
    border-radius: var(--r-full);
  }
</style>
