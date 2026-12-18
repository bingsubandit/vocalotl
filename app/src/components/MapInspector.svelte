<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  // The inspector of the map: a side panel from 1024 px (an overlay on the medium layout, only while something is
  // selected) and a bottom sheet on a phone. It shows one reference voice (clip, "me, then this voice", values, how it
  // compares with you, nearby voices) or your session (its numbers and a link to its page). Not modal: the map stays usable.
  import {
    compareRatio,
    markerPath,
    type Hit,
    type MapUser,
  } from '../lib/mapgeom';
  import { noteName } from '../lib/describe';
  import { nearestVoices, type Reference } from '../lib/reference';
  import { roundRows } from '../lib/rounding';
  import { player } from '../lib/player.svelte';
  import { localPlayer } from '../lib/localplayer.svelte';
  import ClipButton from './ClipButton.svelte';
  import Button from '../design/Button.svelte';
  import IconButton from '../design/IconButton.svelte';
  import X from '@lucide/svelte/icons/x';
  import Swap from '@lucide/svelte/icons/arrow-left-right';
  import Locate from '@lucide/svelte/icons/locate-fixed';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import Star from '@lucide/svelte/icons/star';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import CircleAlert from '@lucide/svelte/icons/circle-alert';

  let {
    reference,
    user,
    hasAudio = false,
    selected,
    sheet,
    onclose,
    onpick,
    labels = true,
    goal = null,
    isFav = () => false,
    onfav,
  }: {
    reference: Reference;
    user?: MapUser;
    /** Your recording of the focused session is stored on this device. */
    hasAudio?: boolean;
    selected: Hit | null;
    /** Phone: a bottom sheet. */
    sheet: boolean;
    onclose: () => void;
    /** Show a reference voice on the map (select it and centre it). */
    onpick: (i: number) => void;
    /** Gender labels shown (off: "Comparison voice", a grey dot). */
    labels?: boolean;
    /** The goal's target bands. */
    goal?: { f0: [number, number] | null; sc: [number, number] | null } | null;
    isFav?: (clip: string) => boolean;
    /** Star or unstar the voice; absent when there is no goal to hold favourites. */
    onfav?: (clip: string) => void;
  } = $props();

  const i = $derived(selected?.kind === 'ref' ? selected.index : -1);
  const female = $derived(i >= 0 && reference.label[i] === 'F');
  const group = $derived(!labels ? 'Comparison voice' : female ? 'Female' : 'Male');
  const dur = $derived(i >= 0 ? (reference.dur?.[i] ?? 0) : 0);
  const clip = $derived(i >= 0 ? (reference.clip?.[i] ?? '') : '');
  const source = $derived(
    i < 0
      ? ''
      : [reference.corpus?.[i], dur > 0 ? `clip ${dur.toFixed(1)} s` : '']
          .filter(Boolean)
          .join(' · '),
  );
  const what = (j: number, d = 0, e = 2) =>
    `${reference.f0[j].toFixed(d)} Hz, resonance ${e > 2 ? (reference.scale[j] * 100).toFixed(1) : Math.round(reference.scale[j] * 100)} %`;

  // The two differences from you. Bars are full at 6 semitones and at 12% (drawn scales, not thresholds).
  const dSt = $derived(
    user && i >= 0 ? compareRatio(reference.f0[i] / user.f0).semitones : 0,
  );
  const dPct = $derived(
    user && i >= 0 ? compareRatio(reference.scale[i] / user.scale).percent : 0,
  );
  const sign = (v: number, d: number) => {
    const r = Number(v.toFixed(d));
    return r === 0 ? '0' : `${r < 0 ? '−' : '+'}${Math.abs(r).toFixed(d)}`;
  };
  // Words only say "about the same" below half a semitone and 2%: finer than a repeat reading of the same voice differs.
  const sentence = $derived.by(() => {
    const p =
      Math.abs(dSt) < 0.5 ? '' : dSt > 0 ? 'Higher pitch' : 'Lower pitch';
    const r =
      Math.abs(dPct) < 2
        ? ''
        : `${Math.abs(dPct) < 8 ? 'slightly ' : ''}${dPct > 0 ? 'brighter' : 'darker'} resonance`;
    if (!p && !r) return 'About the same pitch and resonance as you.';
    if (!p) return `About the same pitch, and ${r} than you.`;
    if (!r) return `${p}, about the same resonance as you.`;
    return `${p} and ${r} than you.`;
  });
  const near = $derived.by(() => {
    if (i < 0) return [];
    return nearestVoices(reference, reference.f0[i], reference.scale[i], 4)
      .filter((n) => n.index !== i)
      .slice(0, 3);
  });
  /** The nearby rows rounded as drawn; one more digit only on a row that would read the same as another. */
  const nearRows = $derived.by(() => {
    const r = roundRows(
      near.map((n) => ({
        f0: reference.f0[n.index],
        scale: reference.scale[n.index],
      })),
    );
    return near.map((n, k) => ({ j: n.index, ...r[k] }));
  });
  // Your own 95% range turns each difference into a range: the voice against the two ends of your range.
  const stRange = $derived(
    user && i >= 0 && user.f0Ci
      ? [
          compareRatio(reference.f0[i] / user.f0Ci[1]).semitones,
          compareRatio(reference.f0[i] / user.f0Ci[0]).semitones,
        ]
      : null,
  );
  const pctRange = $derived(
    user && i >= 0
      ? [
          compareRatio(reference.scale[i] / user.ci[1]).percent,
          compareRatio(reference.scale[i] / user.ci[0]).percent,
        ]
      : null,
  );
  // Where this voice sits against your target, one line per axis.
  const inTarget = $derived.by(() => {
    if (!goal || i < 0) return [];
    const out: { ok: boolean; text: string }[] = [];
    const chk = (name: string, v: number, b: [number, number] | null, d: number, u: string) => {
      if (!b) return;
      const t = u === ' %' ? `${resPct(b[0])}–${resPct(b[1])} %` : `${b[0].toFixed(d)}–${b[1].toFixed(d)}${u}`;
      out.push(
        v < b[0]
          ? { ok: false, text: `${name} below ${t}` }
          : v > b[1]
            ? { ok: false, text: `${name} above ${t}` }
            : { ok: true, text: `${name} inside ${t}` },
      );
    };
    chk('Pitch', reference.f0[i], goal.f0, 0, ' Hz');
    chk('Resonance', reference.scale[i], goal.sc, 2, ' %');
    return out;
  });
  const fill = (v: number, full: number) =>
    `left:${v < 0 ? 50 - Math.min(48, (-v / full) * 48) : 50}%;width:${Math.min(48, (Math.abs(v) / full) * 48)}%`;

  const dayOf = (iso?: string) =>
    iso
      ? new Date(iso).toLocaleDateString(undefined, {
          weekday: 'short',
          day: 'numeric',
          month: 'short',
          ...(new Date(iso).getFullYear() !== new Date().getFullYear()
            ? { year: 'numeric' }
            : {}),
        })
      : '';
  // "Me, then this voice": your recording, then the clip right after it.
  function meThenVoice() {
    if (!user?.id || !clip) return;
    void localPlayer.playThen(user.id, () => player.play(clip));
  }
  const showYou = $derived(selected?.kind === 'you' && !!user);
</script>

{#snippet marker(isF: boolean, size = 14)}
  <svg width={size} height={size} viewBox="-8 -8 16 16" aria-hidden="true">
    <path
      d={markerPath([[0, 0]], !labels || isF ? 'circle' : 'triangle', 5.5)}
      fill={!labels ? 'var(--text-muted)' : isF ? 'var(--female)' : 'var(--male)'}
    />
  </svg>
{/snippet}
{#snippet star()}
  {#if onfav && clip}
    <span class="favbtn" class:on={isFav(clip)}>
      <IconButton
        icon={Star}
        label={isFav(clip) ? 'Remove from favourites' : 'Add to favourites'}
        aria-pressed={isFav(clip)}
        data-testid="inspector-fav"
        onclick={() => onfav?.(clip)}
      />
    </span>
  {/if}
{/snippet}

<aside
  class="inspector"
  class:sheet
  class:open={showYou || i >= 0}
  aria-label="Selected voice"
  data-testid="inspector"
  hidden={sheet && !(showYou || i >= 0)}
>
  {#if sheet}
    <span class="grab" aria-hidden="true"></span>
  {/if}
  {#if i >= 0 && sheet}
    <div class="row top">
      {@render marker(female)}
      <b class="name">{group} voice</b>
      <span class="xs muted">{source.replace('clip ', '')}</span>
      <span class="spacer"></span>
      {@render star()}
      <IconButton icon={X} label="Close" onclick={onclose} />
    </div>
    <div class="row">
      {#if clip}
        <ClipButton {clip} what={what(i)} />
      {/if}
      <div class="grow">
        <b class="num xl">{reference.f0[i].toFixed(0)}</b>
        <span class="sm muted">Hz</span>
        <b class="num xl gap">{resPct(reference.scale[i])}</b>
        <span class="sm muted">%</span>
        {#if user}
          <div class="xs muted" data-testid="vs-you">
            {sign(dSt, 1)} st · {sign(dPct, 0)}% vs you
          </div>
        {/if}
      </div>
      {#if user && hasAudio && clip}
        <IconButton
          icon={Swap}
          boxed
          label="Play me, then this voice"
          onclick={meThenVoice}
        />
      {/if}
    </div>
  {:else if i >= 0}
    <div class="row top">
      {@render marker(female, 16)}
      <div class="grow">
        <h2>{group} voice</h2>
        <div class="xs muted">{labels ? `${source} · self-reported` : source}</div>
      </div>
      {@render star()}
      <IconButton icon={X} label="Close" onclick={onclose} />
    </div>
    <div class="row play">
      {#if clip}
        <ClipButton {clip} what={what(i)} large />
      {:else}
        <p class="sm muted">No clip for this voice.</p>
      {/if}
      {#if user && hasAudio && clip}
        <div class="swap">
          <Button variant="secondary" icon={Swap} onclick={meThenVoice}
            >Play mine, then this voice</Button
          >
        </div>
      {/if}
    </div>
    <div class="kv">
      <div>
        <div class="xs muted">Pitch</div>
        <span class="num big">{reference.f0[i].toFixed(0)}</span>
        <span class="muted sm">Hz · {noteName(reference.f0[i])}</span>
      </div>
      <div>
        <div class="xs muted">Resonance</div>
        <span class="num big">{resPct(reference.scale[i])}</span>
        <span class="muted sm">%</span>
      </div>
    </div>
    {#if user}
      <section class="col" aria-label="Compared with you">
        <h3>Compared with you</h3>
        <div class="cmp">
          <span class="muted">Pitch</span>
          <div class="dbar" aria-hidden="true">
            <span class="z"></span><span class="v" style={fill(dSt, 6)}></span>
          </div>
          <b class="num" data-testid="cmp-pitch">{sign(dSt, 1)} st</b>
        </div>
        {#if stRange}
          <div class="xs muted rng num">{sign(stRange[0], 1)} to {sign(stRange[1], 1)} st</div>
        {/if}
        <div class="cmp">
          <span class="muted">Resonance</span>
          <div class="dbar" aria-hidden="true">
            <span class="z"></span
            ><span class="v" style={fill(dPct, 12)}></span>
          </div>
          <b class="num" data-testid="cmp-res">{sign(dPct, 0)}%</b>
        </div>
        {#if pctRange}
          <div class="xs muted rng num">{sign(pctRange[0], 0)} to {sign(pctRange[1], 0)}%</div>
        {/if}
        <p class="xs muted">{sentence}</p>
      </section>
    {:else}
      <p class="sm muted">Make a recording to compare this voice with yours.</p>
    {/if}
    {#if inTarget.length}
      <section class="col" aria-label="Compared with your target" data-testid="vs-target">
        <h3>Compared with your target</h3>
        <ul class="tlist">
          {#each inTarget as t (t.text)}
            <li class="row sm">
              <span class:ok={t.ok} class="mkc">
                {#if t.ok}<CircleCheck size={16} aria-hidden="true" />{:else}<CircleAlert size={16} aria-hidden="true" />{/if}
              </span>{t.text}
            </li>
          {/each}
        </ul>
      </section>
    {/if}
    {#if near.length}
      <section aria-label="Near this voice">
        <h3>Near this voice</h3>
        <ul class="list">
          {#each nearRows as n (n.j)}
            {@const j = n.j}
            <li class="li">
              <ClipButton
                clip={reference.clip?.[j] ?? ''}
                what={`${n.f0} Hz, resonance ${n.scale}`}
              />
              {@render marker(reference.label[j] === 'F', 12)}
              <span class="main-t num grow">{n.f0} Hz · {n.scale}</span>
              <IconButton
                icon={Locate}
                size={18}
                label="Show {n.f0} Hz, resonance {n.scale} on the map"
                onclick={() => onpick(j)}
              />
            </li>
          {/each}
        </ul>
      </section>
    {/if}
  {:else if showYou && user}
    <div class="row top">
      <svg width="16" height="16" viewBox="-8 -8 16 16" aria-hidden="true">
        <path d="M0 -7L7 0L0 7L-7 0Z" fill="var(--text)" />
      </svg>
      <div class="grow">
        <h2>{user.id ? 'Your session' : 'You'}</h2>
        {#if user.date}
          <div class="xs muted">{dayOf(user.date)}</div>
        {/if}
      </div>
      <IconButton icon={X} label="Close" onclick={onclose} />
    </div>
    <div class="kv">
      <div>
        <div class="xs muted">Pitch</div>
        <span class="num big">{user.f0.toFixed(0)}</span>
        <span class="muted sm">Hz · {noteName(user.f0)}</span>
        {#if user.f0Ci}
          <div class="xs muted">
            95% range {user.f0Ci[0].toFixed(0)} to {user.f0Ci[1].toFixed(0)}
          </div>
        {/if}
      </div>
      <div>
        <div class="xs muted">Resonance</div>
        <span class="num big">{resPct(user.scale)}</span>
        <span class="muted sm">%</span>
        <div class="xs muted">
          95% range {resPct(user.ci[0])} to {resPct(user.ci[1])} %
        </div>
      </div>
    </div>
    {#if user.id}
      <Button
        variant="secondary"
        icon={ArrowUpRight}
        href="#/session/{encodeURIComponent(user.id)}"
        >Open session</Button
      >
    {/if}
  {:else}
    <p class="sm muted empty">
      Select a voice on the map to hear it, see its numbers and compare it with
      your voice.
    </p>
  {/if}
</aside>

<style>
  .inspector {
    position: fixed;
    margin: 0; /* the page's stack rule would push a sibling down */
    z-index: var(--z-sheet);
    top: 0;
    right: 0;
    bottom: 0;
    width: var(--inspector-w);
    overflow: auto;
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
    padding: var(--sp-6);
    background: var(--surface);
    border-left: 1px solid var(--border);
    box-shadow: var(--elev-2);
  }
  /* medium layout: an overlay, only while something is selected */
  @media (max-width: 1023px) {
    .inspector:not(.open):not(.sheet) {
      display: none;
    }
  }
  .inspector.sheet {
    z-index: calc(
      var(--z-nav) - 1
    ); /* the tab bar and its Record button stay on top of the sheet */
    top: auto;
    left: 0;
    width: auto;
    bottom: var(--tabbar-h);
    gap: var(--sp-2);
    padding: var(--sp-2) var(--sp-4) var(--sp-5);
    border-left: 0;
    border-bottom: 1px solid var(--border);
    border-radius: var(--r-xl) var(--r-xl) 0 0;
    box-shadow: var(--elev-3);
    overflow: visible;
    animation: up var(--dur-slow) var(--ease-standard);
  }
  .inspector[hidden] {
    display: none;
  }
  @keyframes up {
    from {
      transform: translateY(24px);
      opacity: 0;
    }
  }
  .grab {
    width: 40px;
    height: 5px;
    margin: var(--sp-1) auto 0;
    border-radius: var(--r-full);
    background: var(--border-strong);
    opacity: 0.6;
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
  }
  .row.top {
    align-items: center;
  }
  .grow {
    flex: 1;
    min-width: 0;
  }
  .spacer {
    flex: 1;
  }
  .row.play {
    align-items: flex-start;
    gap: var(--sp-4);
  }
  .swap {
    flex: 1;
    margin-top: var(--sp-2);
  }
  .swap :global(.btn) {
    width: 100%;
  }
  h2 {
    margin: 0;
    font-size: var(--fs-lg);
    line-height: var(--lh-snug);
  }
  h3 {
    margin: 0 0 var(--sp-3);
    font-size: var(--fs-sm);
    font-family: var(--font-sans);
    letter-spacing: normal;
  }
  .name {
    font-family: var(--font-display);
    font-size: var(--fs-md);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .sm {
    font-size: var(--fs-sm);
  }
  .muted {
    color: var(--text-muted);
  }
  .num {
    font-variant-numeric: tabular-nums;
  }
  .xl {
    font-size: var(--fs-xl);
  }
  .gap {
    margin-left: var(--sp-3);
  }
  p {
    margin: 0;
  }
  .kv {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-3);
  }
  .kv > div {
    padding: var(--sp-3);
    border-radius: var(--r-md);
    background: var(--surface-2);
  }
  .big {
    font-size: var(--fs-2xl);
    font-weight: var(--fw-semibold);
  }
  .col {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
  }
  .col h3 {
    margin: 0;
  }
  .cmp {
    display: grid;
    grid-template-columns: 90px 1fr 64px;
    align-items: center;
    gap: var(--sp-2);
    font-size: var(--fs-sm);
  }
  .cmp b {
    text-align: right;
  }
  .dbar {
    position: relative;
    height: 10px;
    background: var(--surface-2);
    border-radius: var(--r-full);
  }
  .dbar .z {
    position: absolute;
    left: 50%;
    top: -3px;
    bottom: -3px;
    width: 2px;
    background: var(--text-muted);
  }
  .dbar .v {
    position: absolute;
    top: 0;
    bottom: 0;
    border-radius: var(--r-full);
    background: var(--accent-data);
  }
  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
  }
  .li {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    min-height: 56px;
    padding: var(--sp-2) var(--sp-3);
    border-radius: var(--r-md);
  }
  .li + .li {
    border-top: 1px solid var(--border);
  }
  .main-t {
    font-weight: var(--fw-semibold);
  }
  .empty {
    max-width: 24ch;
  }
  .rng {
    margin: -4px 0 0 0;
    text-align: right;
  }
  .tlist {
    list-style: none;
    margin: var(--sp-2) 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
  }
  .mkc {
    color: var(--text-muted);
    display: inline-flex;
  }
  .mkc.ok {
    color: var(--ok);
  }
  .favbtn :global(.iconbtn) {
    color: var(--text-muted);
  }
  .favbtn.on :global(.iconbtn) {
    color: var(--accent-link, var(--accent));
  }
  .favbtn.on :global(svg) {
    fill: currentColor;
  }
</style>
