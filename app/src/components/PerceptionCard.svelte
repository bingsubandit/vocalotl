<script lang="ts">
  // M3c: "how this recording may sound" on a result (docs/design/mockups/perception-result.html, round 2, with the owner's
  // "fewer words, more visual cues" rule of 2026-12-18). Optional and hideable for good. The estimate never feeds goals,
  // progress, Home or the measures; nothing here is sent anywhere (the model file is a static file of this app).
  import { DropdownMenu } from 'bits-ui';
  import Ear from '@lucide/svelte/icons/ear';
  import Ellipsis from '@lucide/svelte/icons/ellipsis';
  import Eye from '@lucide/svelte/icons/eye';
  import EyeOff from '@lucide/svelte/icons/eye-off';
  import FlaskConical from '@lucide/svelte/icons/flask-conical';
  import ListChecks from '@lucide/svelte/icons/list-checks';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import Hourglass from '@lucide/svelte/icons/hourglass';
  import AudioWaveform from '@lucide/svelte/icons/audio-waveform';
  import Minus from '@lucide/svelte/icons/minus';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import Mic from '@lucide/svelte/icons/mic';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import Badge from '../design/Badge.svelte';
  import Button from '../design/Button.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import PullBar from './PullBar.svelte';
  import { CUE_ICON } from './perceptionIcons';
  import { loadM3Model, type M3Model } from '../lib/m3';
  import {
    BAND_SHORT,
    effectWords,
    perceptionView,
    type CueView,
    type PerceptionView,
  } from '../lib/perception';
  import { perception, setPerception } from '../lib/perceptionStore.svelte';
  import { checkTiles } from '../lib/sessionview';
  import type { Session } from '../lib/storage';

  let { session, onnew }: { session: Session; onnew: () => void } = $props();

  let model = $state<M3Model | null>(null);
  let failed = $state(false);
  $effect(() => {
    if (perception.setting !== 'on' || model) return;
    loadM3Model().then(
      (m) => (model = m),
      () => (failed = true),
    );
  });
  const v = $derived<PerceptionView | null>(
    model && perception.setting === 'on'
      ? perceptionView(model, session.result.cues)
      : null,
  );
  const tiles = $derived(checkTiles(session.result));
  const tile = (id: string) => tiles.find((t) => t.id === id);

  let confirmOpen = $state(false);
  const whyHref = $derived(`#/perception?session=${encodeURIComponent(session.id)}`);
</script>

{#snippet head()}
  <div class="head">
    <span class="ico"><Ear size={18} aria-hidden="true" /></span>
    <h2 id="ph">Heard as</h2>
    <Badge kind="accent" icon={FlaskConical}>Experimental</Badge>
    <span class="spacer"></span>
    <DropdownMenu.Root>
      <DropdownMenu.Trigger
        class="iconbtn"
        aria-label="Perception estimate options"
        data-testid="perception-menu"
      >
        <Ellipsis size={20} aria-hidden="true" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content class="menu pmenu" align="end" sideOffset={6}>
          <DropdownMenu.Item
            class="menu-item"
            onSelect={() => (location.hash = whyHref)}
            data-testid="perception-menu-why"
          >
            <CircleHelp size={16} aria-hidden="true" />How it was made
          </DropdownMenu.Item>
          <DropdownMenu.Item
            class="menu-item"
            onSelect={() => (confirmOpen = true)}
            data-testid="perception-menu-hide"
          >
            <EyeOff size={16} aria-hidden="true" />Hide for good…
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  </div>
{/snippet}

{#snippet cuerow(c: CueView)}
  {@const Icon = CUE_ICON[c.meta.icon]}
  <li class="cuerow" data-testid="perception-cue">
    <span class="nm"
      ><span class="cic"><Icon size={18} aria-hidden="true" /></span>
      <span><b>{c.meta.name}</b><span class="val num">{c.text}</span></span></span
    >
    <PullBar dir={c.effect.dir} mag={c.effect.mag} />
    <span class="arrow" aria-hidden="true">
      {#if c.effect.mag === 0}<Minus size={16} />{:else if c.effect.dir > 0}<ArrowRight size={16} />{:else}<ArrowLeft size={16} />{/if}
    </span>
  </li>
{/snippet}

{#if perception.setting === 'ask' && !perception.snoozed}
  <section class="card perc" aria-labelledby="ph" data-testid="perception-invite">
    <div class="invite">
      <span class="bigico"><Ear size={32} aria-hidden="true" /></span>
      <div class="inv">
        <h2 id="ph">See how you may sound?</h2>
        <p class="muted">Optional model estimate. Off any time.</p>
        <div class="acts">
          <Button variant="secondary" icon={Eye} onclick={() => setPerception('on')} data-testid="perception-show"
            >Show</Button
          >
          <Button variant="ghost" onclick={() => (perception.snoozed = true)} data-testid="perception-later"
            >Not now</Button
          >
          <Button variant="ghost" icon={EyeOff} onclick={() => setPerception('off')} data-testid="perception-never"
            >Never</Button
          >
        </div>
      </div>
    </div>
  </section>
{:else if perception.setting === 'on'}
  <section class="card perc" aria-labelledby="ph" data-testid="perception-card">
    {@render head()}
    {#if failed}
      <p class="muted">The estimate could not be loaded.</p>
    {:else if !v}
      <p class="muted" role="status">…</p>
    {:else if v.kind === 'estimate'}
      <div class="answer" role="status" data-testid="perception-answer" data-band={v.band + 1}>{v.title}</div>
      <div>
        <ol class="steps" aria-label="Band {v.band + 1} of 5: {v.title}">
          {#each BAND_SHORT as s, i (s)}
            <li aria-current={i === v.band ? 'true' : undefined}>
              <span class="blk"></span><span class="sl">{s}</span>
            </li>
          {/each}
        </ol>
        <div class="ends" aria-hidden="true"><span>← masculine</span><span>feminine →</span></div>
      </div>
      <ul class="cuelist" aria-label="Cues that moved it most">
        {#each v.top as c (c.meta.id)}{@render cuerow(c)}{/each}
      </ul>
      {#if v.missing.length}
        <p class="miss" data-testid="perception-missing">
          <Minus size={16} aria-hidden="true" />{v.missing.map((c) => c.meta.name).join(', ')}: not measured
        </p>
      {/if}
      <div class="foot">
        <a class="btn secondary" href={whyHref} data-testid="perception-why"
          ><ListChecks size={18} aria-hidden="true" />Cues and evidence</a
        >
        <span class="xs muted">A model’s estimate. People may hear it differently.</span>
      </div>
    {:else if v.kind === 'less'}
      <div class="lessrow">
        <span class="bigico warn"><CircleHelp size={26} aria-hidden="true" /></span>
        <div class="answer" role="status" data-testid="perception-answer">Less certain</div>
      </div>
      {#if v.unusual.length}
        <ul class="cuelist" aria-label="Unusual cues">
          {#each v.unusual as u (u.name)}
            <li class="cuerow two"><span class="nm"><b>{u.name}</b><span class="val num">{u.text}</span></span><span class="tag">{u.tag}</span></li>
          {/each}
        </ul>
      {/if}
      <div class="foot">
        <a class="btn secondary" href={whyHref} data-testid="perception-why"
          ><ListChecks size={18} aria-hidden="true" />Cues and evidence</a
        >
        <span class="xs muted">Unusual for the reference voices. No estimate.</span>
      </div>
    {:else}
      {@const short = v.kind === 'short'}
      <div class="lessrow">
        <span class="bigico warn">
          {#if short}<Hourglass size={26} aria-hidden="true" />{:else}<AudioWaveform size={26} aria-hidden="true" />{/if}
        </span>
        <div class="answer" role="status" data-testid="perception-answer">
          {short ? 'Too little speech' : 'Too noisy'}
        </div>
      </div>
      <ul class="chk" aria-label="What was checked">
        {#each [{ ok: v.voicedS >= 2, label: 'Voiced speech', value: `${(v.voicedS || 0).toFixed(1)} s` }, { ok: tile('level')?.status !== 'warn', label: 'Volume', value: tile('level')?.status === 'warn' ? (tile('level')?.value ?? '') : 'Fine' }, { ok: tile('noise')?.status !== 'warn', label: 'Noise', value: tile('noise')?.status === 'warn' ? (tile('noise')?.value ?? '') : 'Fine' }, { ok: tile('band')?.status !== 'warn', label: 'High sounds', value: tile('band')?.status === 'warn' ? (tile('band')?.value ?? '') : 'Fine' }] as r (r.label)}
          <li class:bad={!r.ok}>
            {#if r.ok}<CircleCheck size={18} aria-hidden="true" />{:else}<TriangleAlert size={18} aria-hidden="true" />{/if}
            <span>{r.label}</span><span class="s">{r.value}</span>
          </li>
        {/each}
      </ul>
      <div class="foot">
        <Button variant="secondary" icon={Mic} onclick={onnew} data-testid="perception-new">New recording</Button>
        <span class="xs muted">{short ? 'Read the whole passage.' : 'Try a quieter room.'}</span>
      </div>
    {/if}
  </section>
{/if}

<ConfirmDialog
  bind:open={confirmOpen}
  title="Hide the estimate?"
  body="It goes from every result. Turn it back on in Settings."
  confirm="Hide for good"
  cancel="Keep showing"
  danger={false}
  onconfirm={() => setPerception('off')}
  testid="perception-hide-dialog"
/>

<style>
  .perc {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  .head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .head h2,
  .inv h2 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .inv h2 {
    font-size: var(--fs-lg);
  }
  .ico {
    display: grid;
    color: var(--text-muted);
  }
  .spacer {
    flex: 1;
  }
  :global(.iconbtn) {
    display: grid;
    place-items: center;
    width: var(--touch);
    height: var(--touch);
    margin: -6px -8px -6px 0;
    border: 0;
    border-radius: var(--r-md);
    background: transparent;
    color: var(--text);
    cursor: pointer;
  }
  :global(.iconbtn:hover) {
    background: var(--surface-2);
  }
  :global(.pmenu) {
    min-width: 220px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--r-md);
    box-shadow: var(--elev-3);
    padding: var(--sp-1);
    z-index: calc(var(--z-sheet) + 2);
  }
  :global(.pmenu .menu-item) {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    min-height: var(--touch);
    padding: 0 var(--sp-3);
    border-radius: var(--r-sm);
    cursor: pointer;
    font-weight: var(--fw-medium);
  }
  :global(.pmenu .menu-item[data-highlighted]) {
    background: var(--surface-2);
  }
  .answer {
    font-family: var(--font-display);
    font-size: var(--fs-2xl);
    font-weight: var(--fw-semibold);
    line-height: var(--lh-snug);
    letter-spacing: var(--tracking-display);
  }
  .lessrow {
    display: flex;
    align-items: center;
    gap: var(--sp-4);
  }
  .bigico {
    display: grid;
    place-items: center;
    flex: none;
    width: 56px;
    height: 56px;
    border-radius: 50%;
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .bigico.warn {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .invite {
    display: flex;
    gap: var(--sp-4);
    align-items: flex-start;
  }
  .inv {
    flex: 1;
    min-width: 0;
  }
  .inv p {
    margin: var(--sp-1) 0 0;
  }
  .acts {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
    margin-top: var(--sp-3);
  }
  .steps {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: var(--sp-1);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .steps li {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--sp-2);
    text-align: center;
    font-size: var(--fs-xs);
    line-height: 1.25;
    color: var(--text-muted);
    font-weight: var(--fw-medium);
  }
  .blk {
    display: block;
    width: 100%;
    height: 14px;
    border-radius: var(--r-sm);
    background: var(--surface-2);
    border: 1px solid var(--border-strong);
  }
  .steps li:first-child .blk {
    border-radius: var(--r-full) var(--r-sm) var(--r-sm) var(--r-full);
  }
  .steps li:last-child .blk {
    border-radius: var(--r-sm) var(--r-full) var(--r-full) var(--r-sm);
  }
  .steps li[aria-current='true'] {
    color: var(--text);
    font-weight: var(--fw-bold);
  }
  .steps li[aria-current='true'] .blk {
    background: var(--accent);
    border-color: var(--accent);
    height: 22px;
    margin-top: -4px;
  }
  @media (max-width: 479px) {
    .sl {
      display: none;
    }
    .steps li[aria-current='true'] .sl {
      display: block;
    }
  }
  .ends {
    display: flex;
    justify-content: space-between;
    margin-top: var(--sp-1);
    font-size: var(--fs-xs);
    color: var(--text-muted);
    font-weight: var(--fw-semibold);
  }
  .cuelist {
    display: flex;
    flex-direction: column;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .cuerow {
    display: grid;
    grid-template-columns: minmax(130px, 200px) minmax(72px, 1fr) 24px;
    gap: var(--sp-4);
    align-items: center;
    padding: var(--sp-3) 0;
  }
  .cuerow.two {
    grid-template-columns: minmax(130px, 1fr) auto;
  }
  .cuerow + .cuerow {
    border-top: 1px solid var(--border);
  }
  .nm {
    display: flex;
    gap: var(--sp-3);
    align-items: center;
    min-width: 0;
  }
  .nm b {
    display: block;
    line-height: 1.25;
  }
  .val {
    display: block;
    color: var(--text-muted);
    font-size: var(--fs-sm);
    font-weight: var(--fw-regular, 400);
  }
  .cic {
    flex: none;
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    border-radius: var(--r-sm);
    background: var(--surface-2);
    color: var(--text-muted);
  }
  .arrow {
    color: var(--text-muted);
    display: grid;
  }
  .tag {
    font-size: var(--fs-sm);
    color: var(--text-muted);
    font-weight: var(--fw-medium);
  }
  .miss {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin: 0;
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .foot {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
  }
  .chk {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .chk li {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-2) var(--sp-3);
    border-radius: var(--r-md);
    background: var(--surface-2);
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
  }
  .chk li :global(svg:first-child) {
    color: var(--ok);
  }
  .chk li.bad {
    background: var(--warn-soft);
  }
  .chk li.bad :global(svg:first-child) {
    color: var(--warn);
  }
  .s {
    margin-left: auto;
    color: var(--text-muted);
    font-weight: var(--fw-regular, 400);
    text-align: right;
  }
  .xs {
    font-size: var(--fs-xs);
  }
  @media (max-width: 639px) {
    .answer {
      font-size: var(--fs-xl);
    }
    .invite {
      flex-direction: column;
    }
    .cuerow {
      grid-template-columns: minmax(0, 1fr) minmax(72px, 110px) 20px;
      gap: var(--sp-3);
    }
  }
</style>
