<script lang="ts">
  // Focus-mode sound check (design: docs/design/mockups/soundcheck.html). Three stages: intro, the 9 s take (quiet,
  // "aaah", quiet, with the live level) and the result (the same four check chips, now with their verdicts, plus the
  // problems and their fixes). The take is judged by the audio checks on the whole recording, so the live chips say
  // "checking" and only the level has a live verdict.
  import Check from '@lucide/svelte/icons/check';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import MicOff from '@lucide/svelte/icons/mic-off';
  import Clock from '@lucide/svelte/icons/clock';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import Ear from '@lucide/svelte/icons/ear';
  import Play from '@lucide/svelte/icons/play';
  import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import Button from '../design/Button.svelte';
  import Switch from '../design/Switch.svelte';
  import IconBadge from '../design/IconBadge.svelte';
  import LevelMeter from '../design/LevelMeter.svelte';
  import Findings from './Findings.svelte';
  import { media } from '../lib/media.svelte';
  import type { CheckReport } from '../lib/dsp';
  import type { Flag } from '../lib/quality';
  import {
    CHECK_S,
    ZONE_LABEL,
    checkPhase,
    phaseFrac,
    phaseLeft,
    type Zone,
  } from '../lib/level';

  let {
    stage,
    elapsed = 0,
    pos = 0,
    zone = null,
    flags = [],
    blocked = false,
    report = null,
    saveSession = $bindable(true),
    locked = false,
    onstart,
    onagain,
    oncontinue,
  }: {
    stage: 'intro' | 'checking' | 'result';
    elapsed?: number;
    pos?: number;
    zone?: Zone | null;
    flags?: Flag[];
    blocked?: boolean;
    report?: CheckReport | null;
    /** This session is stored as the settings say (on), or nothing of it is written (off). */
    saveSession?: boolean;
    /** Both Keep recordings and Keep progress are off: there is nothing to save. */
    locked?: boolean;
    onstart: () => void;
    onagain: () => void;
    oncontinue: () => void;
  } = $props();

  const phase = $derived(checkPhase(elapsed));
  const HEAD = ['Stay quiet', 'Say “aaah”', 'Stay quiet again'];
  const left = $derived(phaseLeft(elapsed));
  const sub = $derived(
    [
      'Stay as quiet as you can',
      'Keep saying “aaah” at a steady volume',
      'Nearly done',
    ][phase] + `, ${left} more second${left === 1 ? '' : 's'}`,
  );
  // Quiet phases are meant to be quiet: the level is judged only while the vowel is held.
  const judged = $derived(phase === 1);
  const PHASES = [
    { name: 'Quiet', icon: Check },
    { name: '“aaah”', icon: AudioLines },
    { name: 'Quiet', icon: MicOff },
  ];

  type Verdict = 'ok' | 'bad' | 'skipped' | 'pending';
  interface Chip {
    key: string;
    verdict: Verdict;
    text: string;
  }
  function verdict(ids: string[]): Verdict {
    const fs = (report?.findings ?? []).filter((f) => ids.includes(f.id));
    if (fs.some((f) => f.status === 'suspect')) return 'bad';
    if (fs.length && fs.every((f) => f.status === 'inconclusive'))
      return 'skipped';
    return fs.length ? 'ok' : 'skipped';
  }
  const TEXT: Record<string, [string, string, string, string]> = {
    level: ['Volume good', 'Volume too quiet', 'Volume not checked', 'Volume'],
    clipping: [
      'Not too loud',
      'Too loud, sound is cut off',
      'Loudness not checked',
      'Loudness',
    ],
    noise: [
      'Background noise low',
      'Too much background noise',
      'Background noise not checked',
      'Background noise',
    ],
    mic: [
      'Microphone fine',
      'Microphone problem',
      'Microphone not checked',
      'Microphone',
    ],
  };
  const GROUPS: Record<string, string[]> = {
    level: ['level'],
    clipping: ['clipping'],
    noise: ['noise', 'hum'],
    mic: ['gate', 'agc-release', 'nr-hangover', 'bandlimit', 'voice-isolation'],
  };
  const chips = $derived<Chip[]>(
    Object.keys(GROUPS).map((key) => {
      let v: Verdict = stage === 'result' ? verdict(GROUPS[key]) : 'pending';
      if (
        stage === 'result' &&
        key === 'mic' &&
        flags.some((f) => f.id === 'settings-ignored')
      )
        v = 'bad';
      const t = TEXT[key];
      return {
        key,
        verdict: v,
        text:
          v === 'ok'
            ? t[0]
            : v === 'bad'
              ? t[1]
              : v === 'skipped'
                ? t[2]
                : t[3] + ': checking',
      };
    }),
  );
</script>

{#snippet chiplist()}
  <ul class="live" aria-label="Recording checks" data-testid="check-chips">
    {#each chips as c (c.key)}
      <li class="chk {c.verdict}">
        {#if c.verdict === 'ok'}
          <CircleCheck size={16} aria-hidden="true" />
        {:else if c.verdict === 'bad'}
          <TriangleAlert size={16} aria-hidden="true" />
        {:else}
          <Clock size={16} aria-hidden="true" />
        {/if}
        {c.text}
      </li>
    {/each}
  </ul>
{/snippet}

<div class="sc">
  <section class="card sessctl" aria-label="Session storage">
    <div class="t">
      <b id="sc-save">Save this session</b>
      {#if locked}
        <span id="sc-why"
          >Turn on Keep recordings or Keep progress in Settings.</span
        >
      {/if}
    </div>
    <Switch
      checked={locked ? false : saveSession}
      onCheckedChange={(v: boolean) => (saveSession = v)}
      labelledby="sc-save"
      disabled={locked}
      aria-describedby={locked ? 'sc-why' : undefined}
      data-testid="save-session"
    />
  </section>
  {#if stage === 'intro'}
    <div class="hero">
      <IconBadge icon={Ear} name="ear" size={media.compact ? 88 : 112} />
      <h1 tabindex="-1" data-autofocus>Sound check</h1>
      <p class="sub">
        The check takes 9 seconds. Stay quiet, then say “aaah”, then stay quiet
        again.
      </p>
    </div>
    <div class="phases" aria-hidden="true">
      {#each PHASES as p, i (i)}
        <div class="ph">
          <p.icon size={18} /><span>{p.name}</span>
        </div>
      {/each}
    </div>
    <div class="cta">
      <Button
        variant="primary"
        size="lg"
        icon={Play}
        onclick={onstart}
        data-testid="run-check"
        >Start the sound check</Button
      >
    </div>
  {:else if stage === 'checking'}
    <div class="hero">
      <IconBadge icon={Ear} name="ear" size={media.compact ? 88 : 112} pulse />
      <h1 tabindex="-1" data-autofocus data-testid="phase">{HEAD[phase]}</h1>
      <p class="sub" data-testid="phase-sub">{sub}</p>
    </div>
    <p class="sr-only" role="status">{HEAD[phase]}</p>
    <div
      class="phases"
      role="progressbar"
      aria-label="Sound check"
      aria-valuemin="0"
      aria-valuemax={CHECK_S}
      aria-valuenow={Math.round(elapsed)}
      aria-valuetext="{Math.round(elapsed)} of {CHECK_S} seconds"
    >
      {#each PHASES as p, i (i)}
        <div class="ph" class:done={i < phase} class:now={i === phase}>
          {#if i === phase}
            <span class="fill" style:width="{phaseFrac(elapsed) * 100}%"></span>
          {/if}
          {#if i < phase}
            <Check size={18} aria-hidden="true" />
          {:else}
            <p.icon size={18} aria-hidden="true" />
          {/if}
          <span>{p.name}</span>
        </div>
      {/each}
    </div>
    <section class="card meter" aria-label="Input level">
      <div class="mrow">
        <b>Level</b>
        {#if judged && zone}
          <span class="zone-badge {zone}">
            {#if zone === 'good'}
              <Check size={12} aria-hidden="true" />
            {/if}
            {ZONE_LABEL[zone]}
          </span>
        {:else}
          <span class="zone-badge">Waiting for sound</span>
        {/if}
      </div>
      <LevelMeter level={pos} zone={zone ?? 'good'} />
      <div class="scale">
        <span>Too quiet</span><span class="good">Good</span
        ><span>Too loud</span>
      </div>
    </section>
    {@render chiplist()}
  {:else}
    <div class="hero">
      <IconBadge
        icon={blocked ? TriangleAlert : CircleCheck}
        name="result"
        size={96}
      />
      <h1 tabindex="-1" data-autofocus>Sound check result</h1>
    </div>
    {@render chiplist()}
    <Findings {flags} />
    <div class="cta">
      <Button
        icon={RotateCcw}
        variant={blocked ? 'primary' : 'secondary'}
        onclick={onagain}
        >Check again</Button
      >
      <Button
        icon={ArrowRight}
        variant={blocked ? 'secondary' : 'primary'}
        onclick={oncontinue}
        data-testid="continue"
      >
        {blocked ? 'Continue anyway' : 'Continue to the passage'}
      </Button>
    </div>
    {#if blocked}
      <p class="small muted center">
        These warnings will be saved with your result.
      </p>
    {/if}
  {/if}
</div>

<style>
  .sessctl {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
    padding: var(--sp-3) var(--sp-4);
  }
  .sessctl:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .sessctl .t {
    flex: 1;
    min-width: 200px;
  }
  .sessctl .t b {
    display: block;
  }
  .sessctl .t span {
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .sc {
    display: flex;
    flex-direction: column;
    gap: var(--sp-6);
  }
  .hero {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--sp-2);
  }
  .hero :global(.badge) {
    margin-bottom: var(--sp-4);
  }
  h1 {
    margin: 0;
    font-family: var(--font-display);
    font-size: var(--fs-4xl);
    font-weight: var(--fw-semibold);
    line-height: 1.1;
  }
  h1:focus {
    outline: none;
  }
  .sub {
    margin: 0;
    color: var(--text-muted);
    font-weight: var(--fw-medium);
    font-size: var(--fs-md, 1rem);
  }
  .phases {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 4px;
  }
  .ph {
    position: relative;
    overflow: hidden;
    height: 64px;
    border-radius: var(--r-md);
    background: var(--surface-2);
    color: var(--text-muted);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    font-weight: var(--fw-semibold);
  }
  .ph > :global(*) {
    position: relative;
  }
  .ph.done {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .ph.now {
    color: var(--text);
    outline: 2px solid var(--accent);
  }
  .fill {
    position: absolute !important;
    inset: 0 auto 0 0;
    background: var(--accent-soft);
    transition: width var(--dur-instant) var(--ease-linear);
  }
  .meter {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }
  .meter:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .mrow {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: var(--fs-sm);
    min-height: 24px;
  }
  .zone-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 24px;
    padding: 0 var(--sp-2);
    border-radius: var(--r-full);
    background: var(--surface-2);
    color: var(--text-muted);
    font-size: var(--fs-xs);
    font-weight: var(--fw-semibold);
  }
  .zone-badge.good {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .zone-badge.loud,
  .zone-badge.bit-loud {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .scale {
    display: grid;
    grid-template-columns: 52% 1fr auto;
    column-gap: var(--sp-2);
    font-size: var(--fs-xs);
    color: var(--text-muted);
    white-space: nowrap;
  }
  .scale .good {
    color: var(--ok);
    font-weight: var(--fw-semibold);
  }
  .live {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: var(--sp-2);
  }
  .chk {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 40px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    background: var(--surface-2);
    color: var(--text-muted);
    font-size: var(--fs-xs);
    font-weight: var(--fw-semibold);
  }
  .chk :global(svg) {
    flex: none;
  }
  .chk.ok {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .chk.bad {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .cta {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-3);
    justify-content: center;
  }
  .center {
    text-align: center;
  }
  @media (max-width: 639px) {
    h1 {
      font-size: var(--fs-3xl);
    }
    .ph {
      height: 52px;
      font-size: var(--fs-sm);
    }
    .live {
      grid-template-columns: 1fr 1fr;
    }
    .sc {
      gap: var(--sp-5);
    }
  }
  @media (max-width: 1023px) and (min-width: 640px) {
    .live {
      grid-template-columns: 1fr 1fr;
    }
  }
</style>
