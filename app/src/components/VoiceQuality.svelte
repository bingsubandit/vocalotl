<script lang="ts">
  // The "Weight and breathiness" card of a session (docs/design/mockups/session.html?q=...): the person's own change from
  // their baseline on the same setup, never compared with other voices. Display only (see lib/voicequality.ts).
  import type { Session } from '../lib/storage';
  import {
    BASELINE_N,
    limitText,
    signedDb,
    spanFor,
    verdictOf,
    voiceQuality,
    type VqKind,
    type VqMeasure,
    type VqPoint,
  } from '../lib/voicequality';
  import Badge from '../design/Badge.svelte';
  import VoiceQualityHow from './VoiceQualityHow.svelte';
  import Activity from '@lucide/svelte/icons/activity';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Equal from '@lucide/svelte/icons/equal';
  import FlaskConical from '@lucide/svelte/icons/flask-conical';
  import Hourglass from '@lucide/svelte/icons/hourglass';
  import Info from '@lucide/svelte/icons/info';
  import Mic from '@lucide/svelte/icons/mic';
  import MoveDownRight from '@lucide/svelte/icons/move-down-right';
  import MoveUpRight from '@lucide/svelte/icons/move-up-right';

  let {
    session,
    sessions,
  }: {
    session: Session;
    /** Every saved session, newest first. */
    sessions: Session[];
  } = $props();

  const oldest = $derived.by(() => {
    const l = [...sessions].reverse();
    return l.some((s) => s.id === session.id) ? l : [...l, session];
  });
  const vq = $derived(voiceQuality(oldest));
  const ROWS: { kind: VqKind; name: string }[] = [
    { kind: 'weight', name: 'Weight' },
    { kind: 'breath', name: 'Breathiness' },
  ];
  const at = (m: VqMeasure) =>
    m.points.find((p) => p.id === session.id) as VqPoint;

  let howOpen = $state(false);
  const pct = (x: number, span: number) =>
    50 + Math.max(-1, Math.min(1, x / span)) * 50;
  const v1 = (x: number) => x.toFixed(1);
</script>

<section class="card vq" aria-labelledby="hv" data-testid="vq-card">
  <div class="card-head">
    <span class="ico"><Activity size={18} aria-hidden="true" /></span>
    <h2 id="hv">Weight and breathiness</h2>
    <span class="spacer"></span>
    <Badge icon={FlaskConical}>Experimental</Badge>
  </div>
  {#each ROWS as r (r.kind)}
    {@const m = vq[r.kind]}
    {@const p = at(m)}
    {@const id = `vq-${r.kind}`}
    {@const verdict = verdictOf(p)}
    <div class="vqrow" data-testid={id} data-state={p.state}>
      <div class="vqhead">
        <span class="nm" id={id}>{r.name}</span>
        {#if verdict}
          <span class="chip" class:out={verdict !== 'within'} data-testid="{id}-verdict">
            {#if verdict === 'higher'}<MoveUpRight size={16} aria-hidden="true" />Higher
            {:else if verdict === 'lower'}<MoveDownRight size={16} aria-hidden="true" />Lower
            {:else}<Equal size={16} aria-hidden="true" />Within noise{/if}
          </span>
        {:else if p.state === 'quiet'}
          <span class="chip"><AudioLines size={16} aria-hidden="true" />Not measured</span>
        {:else if p.state === 'device'}
          <span class="chip"><Mic size={16} aria-hidden="true" />Other mic</span>
        {:else if p.state === 'f0'}
          <span class="chip"><AudioLines size={16} aria-hidden="true" />Pitch out of range</span>
        {:else if p.state === 'nobase'}
          <span class="chip"><Hourglass size={16} aria-hidden="true" />No baseline {p.nOnSetup}/{BASELINE_N}</span>
        {:else}
          <span class="chip"><Equal size={16} aria-hidden="true" />Baseline</span>
        {/if}
      </div>
      {#if p.state === 'compared' && !p.inBaseline}
        {@const span = spanFor(m.bandDb, [p.change as number])}
        {@const d = p.change as number}
        <div class="meas">
          <span class="val num">{signedDb(d)} dB</span>
          <div
            class="trk"
            role="img"
            aria-label="{r.name}: {signedDb(d)} decibels from your baseline, {p.out
              ? (d > 0 ? 'higher' : 'lower') + ', outside'
              : 'within'} the noise band of plus or minus {v1(m.bandDb)} decibels"
          >
            <div class="vqtrack" aria-hidden="true">
              <div class="rail"></div>
              <div
                class="band"
                style="left:{pct(-m.bandDb, span)}%;width:{pct(m.bandDb, span) - pct(-m.bandDb, span)}%"
              ></div>
              <div class="zero"></div>
              <div class="dot" class:in={!p.out} style="left:{pct(d, span)}%"></div>
            </div>
            <div class="vqaxis" aria-hidden="true">
              <span>−{span}</span><span class="mid">0</span><span>+{span}</span>
            </div>
          </div>
        </div>
      {:else if p.state === 'nobase' || p.inBaseline}
        <div class="meas">
          <span class="val num">{v1(p.value as number)} dB</span>
          {#if p.state === 'nobase'}
            <span class="vqnum" data-testid="{id}-limit">{limitText(r.kind, p.f0Hz)}</span>
          {/if}
        </div>
      {/if}
    </div>
  {/each}
  <button type="button" class="linkbtn how" onclick={() => (howOpen = true)}>
    <Info size={14} aria-hidden="true" />How this is measured
  </button>
</section>
<VoiceQualityHow bind:open={howOpen} />

<style>
  .vq {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: 0;
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .ico {
    display: grid;
    color: var(--text-muted);
  }
  .spacer {
    flex: 1;
  }
  .vqrow {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    padding-top: var(--sp-4);
    border-top: 1px solid var(--border);
  }
  .vqhead {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
  }
  .nm {
    font-weight: var(--fw-semibold);
  }
  .chip {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    font-weight: var(--fw-semibold);
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .chip.out {
    color: var(--accent-link, var(--accent));
  }
  .meas {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
  }
  .val {
    font-size: var(--fs-lg);
    font-weight: var(--fw-semibold);
    min-width: 6.5rem;
  }
  .trk {
    flex: 1;
    min-width: 0;
  }
  .vqnum {
    font-size: var(--fs-sm);
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }
  .vqtrack {
    position: relative;
    height: 36px;
    margin: var(--sp-1) 0;
  }
  .rail {
    position: absolute;
    left: 0;
    right: 0;
    top: 17px;
    height: 2px;
    background: var(--border-strong);
  }
  .band {
    position: absolute;
    top: 6px;
    height: 24px;
    background: var(--surface-2);
    border: 1px dashed var(--border-strong);
    border-radius: var(--r-sm);
  }
  .zero {
    position: absolute;
    left: 50%;
    top: 2px;
    bottom: 2px;
    width: 2px;
    background: var(--text-muted);
    transform: translateX(-1px);
  }
  .dot {
    position: absolute;
    top: 10px;
    width: 16px;
    height: 16px;
    margin-left: -8px;
    border-radius: 50%;
    background: var(--accent-data);
    border: 2px solid var(--surface);
  }
  .dot.in {
    background: var(--surface);
    border: 2px solid var(--text-muted);
  }
  .vqaxis {
    display: flex;
    justify-content: space-between;
    font-size: var(--fs-xs);
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
    position: relative;
  }
  .vqaxis .mid {
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
  }
  .linkbtn {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    align-self: flex-start;
    background: none;
    border: 0;
    padding: 0;
    font: inherit;
    font-size: var(--fs-sm);
    color: var(--accent-link, var(--accent));
    text-decoration: underline;
    cursor: pointer;
  }
  @media (max-width: 639px) {
    .val {
      min-width: 5.5rem;
    }
    .meas:has(.vqnum) {
      flex-wrap: wrap;
      gap: var(--sp-1) var(--sp-4);
    }
  }
</style>
