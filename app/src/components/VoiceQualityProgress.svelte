<script lang="ts">
  // Weight and breathiness on Progress (docs/design/mockups/progress.html?q=...): change from the person's own baseline,
  // one chart per measure, the first 3 recordings shaded as the baseline, the noise band, outside-band points filled.
  // Display only: no verdict, no rule, no comparison with other voices (lib/voicequality.ts).
  import type { Session } from '../lib/storage';
  import {
    BASELINE_N,
    chartCaption,
    spanFor,
    voiceQuality,
    type VqKind,
    type VqMeasure,
  } from '../lib/voicequality';
  import Badge from '../design/Badge.svelte';
  import VoiceQualityHow from './VoiceQualityHow.svelte';
  import Activity from '@lucide/svelte/icons/activity';
  import FlaskConical from '@lucide/svelte/icons/flask-conical';
  import Hourglass from '@lucide/svelte/icons/hourglass';
  import Info from '@lucide/svelte/icons/info';
  import Scale from '@lucide/svelte/icons/scale';
  import Wind from '@lucide/svelte/icons/wind';

  let { oldest }: { oldest: Session[] } = $props();

  const vq = $derived(voiceQuality(oldest));
  const CHARTS: {
    kind: VqKind;
    name: string;
    tech: string;
    icon: typeof Scale;
  }[] = [
    { kind: 'weight', name: 'Weight', tech: 'H1–H2 difference', icon: Scale },
    { kind: 'breath', name: 'Breathiness', tech: 'cepstral peak (CPPS)', icon: Wind },
  ];
  // Recordings counted for the "you have n" text: the most on one setup, either measure.
  const have = $derived(
    Math.max(0, ...[vq.weight, vq.breath].flatMap((m) => m.points.map((p) => p.nOnSetup))),
  );
  const ready = $derived(!!vq.weight.baseline || !!vq.breath.baseline);
  let howOpen = $state(false);

  const day = (t: number) =>
    new Date(t).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
  const mark = (x: number) => (x < 0 ? '\u2212' : x > 0 ? '+' : '');

  // Drawing: points are evenly spaced by recording, oldest left.
  const L = 44;
  const R = 12;
  const T = 14;
  const W = 720;
  function chart(m: VqMeasure) {
    const shown = m.points.filter(
      (p) => p.state === 'compared' || p.state === 'device',
    );
    const dev = shown.some((p) => p.state === 'device');
    const H = 190 + (dev ? 16 : 0);
    const B = 30 + (dev ? 16 : 0);
    const span = spanFor(
      m.bandDb,
      shown.map((p) => p.change ?? 0),
    );
    const n = shown.length;
    const step = (W - L - R) / Math.max(n, 1);
    const x = (i: number) => L + step * (i + 0.5);
    const y = (v: number) =>
      T + (H - T - B) * (1 - (Math.max(-span, Math.min(span, v)) + span) / (2 * span));
    const every = Math.max(1, Math.ceil(n / 7));
    const nb = shown.filter((p) => p.inBaseline).length;
    const hidden = m.points.filter(
      (p) => p.state === 'quiet' || p.state === 'f0',
    ).length;
    return { shown, dev, H, B, span, n, step, x, y, every, nb, hidden };
  }
  const aria = (m: VqMeasure, name: string, c: ReturnType<typeof chart>) =>
    `${name} change from baseline over ${c.n} recordings, with the noise band of plus or minus ${m.bandDb.toFixed(1)} decibels. ${chartCaption(m)}`;
</script>

{#if ready}
  <div class="vqp" data-testid="vq-progress">
    <div class="vqphead">
      <h2>Weight and breathiness</h2>
      <Badge icon={FlaskConical}>Experimental</Badge>
      <span class="sub">Change from your first {BASELINE_N} recordings on this microphone</span>
    </div>
    {#each CHARTS as ch (ch.kind)}
      {@const m = vq[ch.kind]}
      {@const c = chart(m)}
      <section class="card" aria-labelledby="vqp-{ch.kind}" data-testid="vq-chart-{ch.kind}">
        <div class="card-head">
          <span class="ico"><ch.icon size={16} aria-hidden="true" /></span>
          <h3 id="vqp-{ch.kind}">{ch.name}</h3>
          <span class="xs muted">{ch.tech}, change from your baseline</span>
        </div>
        {#if !m.baseline}
          <div class="vqgrey">
            <Hourglass size={18} aria-hidden="true" />
            <div><b>Not enough measured recordings yet.</b><br />This measure needs {BASELINE_N} recordings on one microphone.</div>
          </div>
        {:else}
          <svg
            class="vqsvg"
            width="100%"
            viewBox="0 0 {W} {c.H}"
            role="img"
            aria-label={aria(m, ch.name, c)}
          >
            <rect
              x={L}
              y={c.y(m.bandDb)}
              width={W - L - R}
              height={c.y(-m.bandDb) - c.y(m.bandDb)}
              fill="var(--surface-2)"
              stroke="var(--border-strong)"
              stroke-dasharray="4 3"
            />
            {#if c.nb}
              <rect
                x={c.x(0) - c.step / 2}
                y={T}
                width={c.step * c.nb}
                height={c.H - T - c.B}
                fill="var(--accent-soft)"
                fill-opacity=".5"
              />
              <text x={c.x(0) - c.step / 2 + (c.step * c.nb) / 2} y={T + 11} text-anchor="middle">Baseline</text>
            {/if}
            <line x1={L} x2={W - R} y1={c.y(0)} y2={c.y(0)} stroke="var(--text-muted)" stroke-width="1.5" />
            {#each [-c.span, 0, c.span] as t (t)}
              <text x={L - 6} y={c.y(t) + 4} text-anchor="end">{mark(t)}{Math.abs(t)}</text>
            {/each}
            <text x={L - 6} y={c.H - c.B + 22} text-anchor="end">dB</text>
            {#each c.shown as p, i (p.id)}
              {#if p.state === 'device'}
                <rect
                  x={c.x(i) - 6}
                  y={c.H - c.B + 4}
                  width="12"
                  height="12"
                  fill="var(--surface)"
                  stroke="var(--text-muted)"
                  stroke-width="2"
                  stroke-dasharray="3 2"
                />
              {:else}
                <circle
                  cx={c.x(i)}
                  cy={c.y(p.change as number)}
                  r="6"
                  fill={p.out ? 'var(--accent-data)' : 'var(--surface)'}
                  stroke={p.out ? 'var(--surface)' : 'var(--text-muted)'}
                  stroke-width="2"
                />
              {/if}
              {#if i % c.every === 0}
                <text x={c.x(i)} y={c.H - 6} text-anchor="middle">{day(p.t)}</text>
              {/if}
            {/each}
          </svg>
          <div class="vqnum" data-testid="vq-caption-{ch.kind}">
            {chartCaption(m)}{#if c.hidden}
              {' '}{c.hidden} {c.hidden === 1 ? 'recording is' : 'recordings are'} not shown
              because {c.hidden === 1 ? 'it was' : 'they were'} not measured or the pitch was out of your usual range.{/if}
          </div>
        {/if}
      </section>
    {/each}
    <div class="legend">
      <span><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="var(--surface)" stroke="var(--text-muted)" stroke-width="2" /></svg>Within noise</span>
      <span><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="var(--accent-data)" /></svg>Outside the band</span>
      <span><svg width="22" height="14" aria-hidden="true"><rect x="1" y="2" width="20" height="10" fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="3 2" /></svg>Noise band</span>
      {#if vq.weight.points.concat(vq.breath.points).some((p) => p.state === 'device')}
        <span><svg width="16" height="16" aria-hidden="true"><rect x="2" y="2" width="12" height="12" fill="var(--surface)" stroke="var(--text-muted)" stroke-width="2" stroke-dasharray="3 2" /></svg>Different microphone, not compared</span>
      {/if}
    </div>
    <div class="vqfoot">
      <Info size={14} aria-hidden="true" />
      <span
        >Measures like these change from one recording to the next. Only a
        difference outside the dashed band means something. They are never
        compared with other voices, and they say nothing about your health.
        <button type="button" class="linkbtn" onclick={() => (howOpen = true)}
          >How this is measured</button
        ></span
      >
    </div>
    <VoiceQualityHow bind:open={howOpen} />
  </div>
{:else}
  <section class="card" aria-labelledby="vqp-h" data-testid="vq-progress-nobase">
    <div class="card-head">
      <span class="ico"><Activity size={18} aria-hidden="true" /></span>
      <h2 id="vqp-h">Weight and breathiness</h2>
      <Badge icon={FlaskConical}>Experimental</Badge>
    </div>
    <div class="vqgrey">
      <Hourglass size={18} aria-hidden="true" />
      <div>
        <b>Needs {BASELINE_N} recordings on one microphone.</b><br />You have {have}.
        After the third, we show how later recordings differ from your first
        three. They are never compared with other voices.
      </div>
    </div>
  </section>
{/if}

<style>
  .vqp {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  .vqphead {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
    margin-top: var(--sp-4);
  }
  .vqphead h2 {
    margin: 0;
    font-size: var(--fs-xl);
  }
  .sub {
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-3);
    flex-wrap: wrap;
  }
  .card-head h2,
  .card-head h3 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .card-head .xs {
    margin-left: auto;
  }
  .ico {
    display: grid;
    color: var(--text-muted);
  }
  .vqnum {
    font-size: var(--fs-sm);
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }
  .vqsvg text {
    font-family: var(--font-sans);
    font-size: 11px;
    fill: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }
  .vqgrey {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
    padding: var(--sp-3) var(--sp-4);
    background: var(--surface-2);
    border-radius: var(--r-md);
    font-size: var(--fs-sm);
  }
  .vqgrey :global(svg) {
    color: var(--text-muted);
    flex: none;
    margin-top: 2px;
  }
  .legend {
    display: flex;
    gap: var(--sp-4);
    flex-wrap: wrap;
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .legend span {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .vqfoot {
    display: flex;
    gap: var(--sp-2);
    align-items: flex-start;
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .vqfoot :global(svg) {
    flex: none;
    margin-top: 1px;
  }
  .linkbtn {
    background: none;
    border: 0;
    padding: 0;
    font: inherit;
    color: var(--accent-link, var(--accent));
    text-decoration: underline;
    cursor: pointer;
  }
</style>
