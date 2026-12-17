<script lang="ts">
  // The "Weight and breathiness" card of a session (docs/design/mockups/session.html?q=...): the person's own change from
  // their baseline on the same setup, never compared with other voices. Display only (see lib/voicequality.ts).
  import type { Session } from '../lib/storage';
  import {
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
  const ROWS: { kind: VqKind; name: string; tech: string }[] = [
    { kind: 'weight', name: 'Weight', tech: 'H1–H2 difference' },
    { kind: 'breath', name: 'Breathiness', tech: 'cepstral peak (CPPS)' },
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
  <p class="small muted lead">
    Compared with your own earlier recordings on this microphone. Not compared
    with other voices.
  </p>
  {#each ROWS as r (r.kind)}
    {@const m = vq[r.kind]}
    {@const p = at(m)}
    {@const id = `vq-${r.kind}`}
    {@const verdict = verdictOf(p)}
    <div class="vqrow" data-testid={id} data-state={p.state}>
      <div class="vqhead">
        <span class="nm" id={id}>{r.name}</span>
        <span class="vqnum">{r.tech}</span>
        {#if verdict}
          <span class="vd" class:out={verdict !== 'within'} data-testid="{id}-verdict">
            {#if verdict === 'higher'}<MoveUpRight size={16} aria-hidden="true" />Higher than your baseline
            {:else if verdict === 'lower'}<MoveDownRight size={16} aria-hidden="true" />Lower than your baseline
            {:else}<Equal size={16} aria-hidden="true" />Within noise{/if}
          </span>
        {/if}
      </div>
      {#if p.state === 'quiet'}
        <div class="vqgrey">
          <AudioLines size={18} aria-hidden="true" />
          <div>
            <b>Not measured in this recording.</b><br />There was not enough
            clear, steady speech to measure it.
          </div>
        </div>
      {:else if p.state === 'device'}
        <div class="vqgrey">
          <Mic size={18} aria-hidden="true" />
          <div>
            <b>Not compared: different microphone or setup.</b><br />Your
            baseline was recorded on another microphone, so a difference here
            could come from the microphone.
          </div>
        </div>
      {:else if p.state === 'f0'}
        <div class="vqgrey">
          <AudioLines size={18} aria-hidden="true" />
          <div>
            <b>Not compared: pitch out of your usual range.</b><br />This
            measure changes with pitch, so it is only compared when your pitch
            is close to your baseline recordings.
          </div>
        </div>
      {:else if p.state === 'nobase'}
        <div class="plain num"><b>{v1(p.value as number)} dB</b></div>
        <div class="vqnum" data-testid="{id}-limit">
          {limitText(r.kind, p.f0Hz)}
        </div>
        <div class="vqgrey">
          <Hourglass size={18} aria-hidden="true" />
          <div>
            <b>Not enough earlier recordings yet.</b><br />We compare with your
            first 3 recordings on this microphone. You have {p.nOnSetup}.
          </div>
        </div>
      {:else if p.inBaseline}
        <div class="plain num"><b>{v1(p.value as number)} dB</b></div>
        <div class="vqnum">
          One of the first 3 recordings on this microphone. Their average, {v1(m.baseline!.mean)}
          dB, is your baseline.
        </div>
      {:else}
        {@const span = spanFor(m.bandDb, [p.change as number])}
        {@const d = p.change as number}
        <div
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
            <span>−{span} dB</span><span class="mid">your baseline</span><span>+{span} dB</span>
          </div>
        </div>
        <div class="vqnum">
          {signedDb(d)} dB from your baseline (reading {v1(p.value as number)} dB,
          baseline {v1(m.baseline!.mean)} dB). Differences under {v1(m.bandDb)} dB are
          within noise.
        </div>
      {/if}
    </div>
  {/each}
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
  .lead {
    margin: calc(var(--sp-2) * -1) 0 0;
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
    align-items: baseline;
    gap: var(--sp-3);
    flex-wrap: wrap;
  }
  .nm {
    font-weight: var(--fw-semibold);
  }
  .vd {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    font-weight: var(--fw-semibold);
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .vd.out {
    color: var(--accent-link, var(--accent));
  }
  .plain {
    font-size: var(--fs-lg);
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
  @media (max-width: 639px) {
    .vd {
      margin-left: 0;
      flex-basis: 100%;
    }
  }
</style>
