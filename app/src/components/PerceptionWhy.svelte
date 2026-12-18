<script lang="ts">
  // The cues, limits and evidence behind the estimate (`#/perception`, optionally `?session=<id>` for one recording's values).
  // docs/design/mockups/perception-why.html, shortened by the owner's "fewer words, more visual cues" rule (2026-12-18):
  // each cue is its name, value, range bar with marker, Experimental tag and pull arrow; the explanation sits behind a tap.
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import Check from '@lucide/svelte/icons/check';
  import X from '@lucide/svelte/icons/x';
  import Info from '@lucide/svelte/icons/info';
  import Minus from '@lucide/svelte/icons/minus';
  import FlaskConical from '@lucide/svelte/icons/flask-conical';
  import TableIcon from '@lucide/svelte/icons/table-2';
  import EyeOff from '@lucide/svelte/icons/eye-off';
  import Badge from '../design/Badge.svelte';
  import Button from '../design/Button.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import PullBar from './PullBar.svelte';
  import RangeBar from './RangeBar.svelte';
  import { CUE_ICON } from './perceptionIcons';
  import { loadM3Model, type M3Model } from '../lib/m3';
  import {
    CUES,
    NOISE_BAND,
    PULL_WORDS,
    effectWords,
    fmtCue,
    likelyRange,
    perceptionView,
    type CueView,
  } from '../lib/perception';
  import { perception, setPerception } from '../lib/perceptionStore.svelte';
  import { perceptionSessionOf } from '../lib/router.svelte';
  import { listSessions, type Session } from '../lib/storage';

  let hash = $state(location.hash);
  $effect(() => {
    const on = () => (hash = location.hash);
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  });
  const sessionId = $derived(perceptionSessionOf(hash));
  let model = $state<M3Model | null>(null);
  let session = $state<Session | null>(null);
  let confirmOpen = $state(false);
  void loadM3Model().then((m) => (model = m));
  $effect(() => {
    const id = sessionId;
    session = null;
    if (id) void listSessions().then((l) => (session = id === sessionId ? (l.find((s) => s.id === id) ?? null) : session));
  });

  const view = $derived(model && session && perception.setting === 'on' ? perceptionView(model, session.result.cues) : null);
  const cues = $derived<CueView[]>(
    view && 'cues' in view
      ? view.cues
      : model
        ? CUES.map((meta) => {
            const range = likelyRange(model!, meta.id);
            return {
              meta,
              missing: false,
              value: NaN,
              text: '',
              range,
              rangeText: [fmtCue(meta.id, range.lo), fmtCue(meta.id, range.hi)] as [string, string],
              effect: { dir: 0 as const, mag: 0 as const },
              noise: '',
              experimental: false,
            };
          })
        : [],
  );
  const hasValues = $derived(!!view && 'cues' in view);
  const version = $derived(model ? `Model version ${model.version} · ${model.provenance.frozen_json_sha256.slice(0, 8)}` : '');
  const back = $derived(sessionId ? `#/session/${encodeURIComponent(sessionId)}` : '#/settings');
</script>

<div class="page">
  <a class="back" href={back} data-testid="perception-back"><ArrowLeft size={16} aria-hidden="true" />Back</a>
  <div class="ph">
    <h1>How it works</h1>
    <Badge kind="accent" icon={FlaskConical}>Experimental</Badge>
  </div>
  <p class="sub">{version}</p>

  <section class="card" aria-labelledby="c0">
    <h2 id="c0" class="sr-only">About this estimate</h2>
    <p class="line" data-testid="perception-limit">
      A model’s estimate of how a recording may sound to listeners. People may hear it differently. It can’t determine your gender.
    </p>
    <p class="line test"><FlaskConical size={16} aria-hidden="true" />Uses labelled reference voices. Agreement with listeners is still being tested.</p>
  </section>

  {#if view && view.kind === 'less'}
    <section class="card" aria-labelledby="cl">
      <h2 id="cl">No estimate: unusual recording</h2>
      <ul class="unusual">
        {#each view.unusual as u (u.name)}
          <li><b>{u.name}</b><span class="num">{u.text}</span><span class="muted">{u.tag}</span></li>
        {/each}
      </ul>
    </section>
  {/if}

  <section class="card" aria-labelledby="c1">
    <h2 id="c1">Seven cues</h2>
    <p class="key">
      <span><Info size={14} aria-hidden="true" />Noise band: a change between two recordings smaller than this is within noise.</span>
      <span><FlaskConical size={14} aria-hidden="true" />Experimental: did not repeat closely enough in our test. Never used for progress.</span>
    </p>
    <ul class="qcues" aria-label="Cues" data-testid="perception-cues">
      {#each cues as c (c.meta.id)}
        {@const Icon = CUE_ICON[c.meta.icon]}
        {@const exp = NOISE_BAND[c.meta.id].experimental}
        <li class="qcue" data-testid="perception-cue-{c.meta.id}">
          <div class="qh">
            <span class="ic"><Icon size={20} aria-hidden="true" /></span>
            <h3>{c.meta.name}</h3>
            {#if exp}<Badge kind="accent" icon={FlaskConical}>Experimental</Badge>{/if}
            <span class="grow"></span>
            {#if c.missing}
              <span class="miss"><Minus size={16} aria-hidden="true" />Not measured</span>
            {:else if hasValues}
              <b class="num qv">{c.text}</b>
            {/if}
          </div>
          <RangeBar range={c.range} rangeText={c.rangeText} value={c.value} text={c.text} name={c.meta.name} />
          <div class="pull">
            <span class="pa" title={PULL_WORDS[c.meta.pull]} role="img" aria-label={PULL_WORDS[c.meta.pull]}>
              {#if c.meta.pull === 1}<ArrowRight size={16} aria-hidden="true" />{:else}<Minus size={16} aria-hidden="true" />{/if}
            </span>
            <span class="xs muted">{c.meta.pull === 1 ? 'higher → feminine' : 'no steady direction'}</span>
            {#if hasValues && !c.missing}
              <span class="grow"></span>
              <span class="eff"><PullBar dir={c.effect.dir} mag={c.effect.mag} /></span>
            {/if}
          </div>
          <details class="more">
            <summary>Details<ChevronDown size={16} aria-hidden="true" /></summary>
            <dl>
              <div><dt>What</dt><dd>{c.meta.what}</dd></div>
              <div><dt>Noise band</dt><dd>{NOISE_BAND[c.meta.id].text}</dd></div>
              <div><dt>Likely range</dt><dd>{c.rangeText[0]} to {c.rangeText[1]}</dd></div>
              <div><dt>Pull</dt><dd>{PULL_WORDS[c.meta.pull]}</dd></div>
              {#if hasValues}
                <div><dt>Here</dt><dd>{c.missing ? c.meta.missing : effectWords(c.effect)}</dd></div>
              {/if}
            </dl>
          </details>
        </li>
      {/each}
    </ul>
    <p class="xs muted foot">Likely range: middle 90 % of the model’s reference voices. Dark mark: this recording.</p>
  </section>

  <section class="card" aria-labelledby="c2">
    <h2 id="c2">Limits</h2>
    <div class="limits">
      <ul class="yes" aria-label="Works best with">
        <li><Check size={16} aria-hidden="true" />English, read aloud</li>
        <li><Check size={16} aria-hidden="true" />2 s or more of voice</li>
        <li><Check size={16} aria-hidden="true" />Quiet room, mic a hand away</li>
      </ul>
      <ul class="no" aria-label="Cannot">
        <li><X size={16} aria-hidden="true" />Tell anyone’s gender</li>
        <li><X size={16} aria-hidden="true" />Say how one listener hears you</li>
        <li><X size={16} aria-hidden="true" />Make a middle result a sound of its own</li>
        <li><X size={16} aria-hidden="true" />Compare different microphones</li>
        <li><X size={16} aria-hidden="true" />Cover children, singing, whispering, other languages</li>
      </ul>
    </div>
    <p class="xs muted foot">Never changes goals or progress.</p>
  </section>

  <section class="card row" aria-label="Evidence and settings">
    <Button variant="secondary" icon={TableIcon} onclick={() => (location.hash = '#/perception/evidence')} data-testid="perception-evidence-link"
      >Evidence tables</Button
    >
    <span class="grow"></span>
    {#if perception.setting === 'on'}
      <Button variant="secondary" icon={EyeOff} onclick={() => (confirmOpen = true)} data-testid="perception-hide">Hide for good…</Button>
    {/if}
  </section>
</div>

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
  .page {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
    max-width: 860px;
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
  .line {
    margin: 0;
    max-width: var(--measure);
  }
  .test {
    display: flex;
    gap: var(--sp-2);
    align-items: center;
    margin-top: var(--sp-2);
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
  .key {
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
    margin: 0 0 var(--sp-4);
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .key span {
    display: flex;
    gap: var(--sp-2);
    align-items: center;
  }
  .qcues {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
  }
  .qcue {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    padding: var(--sp-4) 0;
    border-top: 1px solid var(--border);
  }
  .qcue:first-child {
    border-top: 0;
    padding-top: 0;
  }
  .qh {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    flex-wrap: wrap;
  }
  .qh h3 {
    margin: 0;
    font-size: var(--fs-md);
    font-family: var(--font-sans);
    font-weight: var(--fw-semibold);
  }
  .ic {
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    border-radius: var(--r-sm);
    background: var(--surface-2);
    color: var(--text-muted);
  }
  .grow {
    flex: 1;
  }
  .qv {
    font-family: var(--font-display);
    font-size: var(--fs-xl);
  }
  .miss {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    color: var(--text-muted);
    font-weight: var(--fw-semibold);
  }
  .pull {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
  }
  .pa {
    display: grid;
    color: var(--text-muted);
  }
  .eff {
    width: 140px;
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .more summary {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    min-height: var(--touch);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    cursor: pointer;
    list-style: none;
    color: var(--accent-link, var(--accent));
  }
  .more summary::-webkit-details-marker {
    display: none;
  }
  .more[open] summary :global(svg) {
    transform: rotate(180deg);
  }
  dl {
    margin: 0;
    display: grid;
    gap: var(--sp-2);
    font-size: var(--fs-sm);
  }
  dl div {
    display: grid;
    grid-template-columns: 110px 1fr;
    gap: var(--sp-3);
  }
  dt {
    color: var(--text-muted);
    font-weight: var(--fw-semibold);
    font-size: var(--fs-xs);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding-top: 2px;
  }
  dd {
    margin: 0;
  }
  .foot {
    margin: var(--sp-3) 0 0;
  }
  .unusual {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }
  .unusual li {
    display: flex;
    gap: var(--sp-3);
    align-items: baseline;
    flex-wrap: wrap;
  }
  .limits {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-5);
  }
  .limits ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    font-size: var(--fs-sm);
  }
  .limits li {
    display: flex;
    gap: var(--sp-2);
    align-items: flex-start;
  }
  .limits li :global(svg) {
    flex: none;
    margin-top: 2px;
  }
  .yes :global(svg) {
    color: var(--ok);
  }
  .no :global(svg) {
    color: var(--text-muted);
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
  }
  @media (max-width: 899px) {
    .limits {
      grid-template-columns: 1fr;
    }
  }
  @media (max-width: 479px) {
    dl div {
      grid-template-columns: 1fr;
      gap: 0;
    }
  }
</style>
