<script lang="ts">
  import { resPct } from '../lib/resonance';
  // Compare voices for a goal that mixes pitch and resonance: the same pitch with different resonance, and the reverse; star
  // the voices that sound right, then set the target from them. Mockup: docs/design/mockups/goal-mix.html.
  import { onDestroy, onMount } from 'svelte';
  import ChevronLeft from '@lucide/svelte/icons/chevron-left';
  import Map from '@lucide/svelte/icons/map';
  import Star from '@lucide/svelte/icons/star';
  import Play from '@lucide/svelte/icons/play';
  import Target from '@lucide/svelte/icons/target';
  import Waves from '@lucide/svelte/icons/waves';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import ClipButton from './ClipButton.svelte';
  import GoalMap from './GoalMap.svelte';
  import Button from '../design/Button.svelte';
  import IconButton from '../design/IconButton.svelte';
  import { bandFromFavs, partCi, targetBand, toggleFav, withBand } from '../lib/goal';
  import { goalDraft, goalState, starVoice } from '../lib/goalStore.svelte';
  import { samePitch, sameResonance, type Voice } from '../lib/compare';
  import { player } from '../lib/player.svelte';
  import type { Reference } from '../lib/reference';
  import { listSessions, type Session } from '../lib/storage';
  import './goals.css';

  let { reference }: { reference: Reference | null } = $props();
  // the goal being edited (unsaved changes included), else the saved one
  const goal = $derived(goalDraft.goal ?? goalState.goal);
  let sessions = $state<Session[]>([]);
  onMount(() => {
    void listSessions().then(
      (l) => (sessions = l),
      () => {},
    );
  });
  onDestroy(() => {
    cancelled = true;
    player.stop();
    // leaving for anywhere but the editor drops the unsaved changes that were waiting for it
    if (!location.hash.startsWith('#/goal/edit')) {
      goalDraft.goal = null;
      goalDraft.back = false;
    }
  });
  const latest = $derived(sessions[0] ?? null);
  const median = (v: number[]) => [...v].sort((a, b) => a - b)[v.length >> 1];
  const you = $derived(
    latest && Number.isFinite(latest.result.cues.f0MedianHz)
      ? { f0: latest.result.cues.f0MedianHz, sc: latest.result.cues.scale, f0ci: partCi(latest.result.cues, 'f0'), scci: partCi(latest.result.cues, 'sc') }
      : null,
  );
  const tf = $derived(targetBand(goal, 'f0'));
  const ts = $derived(targetBand(goal, 'sc'));
  // the sets centre on the target, else on you, else on the typical voice
  const centre = $derived({
    f0: tf ? Math.sqrt(tf[0] * tf[1]) : (you?.f0 ?? (reference?.n ? median(reference.f0) : 175)),
    sc: ts ? (ts[0] + ts[1]) / 2 : (you?.sc ?? (reference?.n ? median(reference.scale) : 1.03)),
  });
  const setA = $derived.by((): Voice[] => (reference?.clip ? samePitch(reference, centre.f0, centre.sc) : []));
  const setB = $derived.by((): Voice[] => {
    if (!reference?.clip) return [];
    return sameResonance(reference, centre.f0, centre.sc, new Set(setA.map((v) => v.i)));
  });
  const LA = ['A', 'B', 'C', 'D'];
  const LB = ['E', 'F', 'G', 'H'];
  const letter = (v: Voice) => (setA.includes(v) ? LA[setA.indexOf(v)] : LB[setB.indexOf(v)]);
  const isFav = (v: Voice) => !!goal?.favs.includes(v.clip);
  const favList = $derived.by(() => {
    const all = [...setA, ...setB];
    return all.filter((v) => isFav(v));
  });
  const favBandF = $derived(bandFromFavs(reference, goal?.favs ?? [], 'f0'));
  const favBandS = $derived(bandFromFavs(reference, goal?.favs ?? [], 'sc'));
  const med = (v: Voice[]): [number, number] | null => (v.length ? [Math.min(...v.map((x) => x.f0)), Math.max(...v.map((x) => x.f0))] : null);

  // Play A to D: one clip after the other
  let cancelled = false;
  let playingSet = $state('');
  async function playAll(name: string, vs: Voice[]) {
    if (playingSet === name) {
      player.stop();
      playingSet = '';
      return;
    }
    player.stop();
    playingSet = name;
    for (const v of vs) {
      if (playingSet !== name || cancelled) return;
      player.toggle(v.clip);
      // wait until this clip ends (or fails, or is stopped by the person)
      await new Promise<void>((done) => {
        const t = setInterval(() => {
          if (player.current !== v.clip || cancelled) {
            clearInterval(t);
            done();
          }
        }, 120);
      });
      if (player.state === 'error') break;
    }
    if (playingSet === name) playingSet = '';
  }
  function star(v: Voice) {
    starVoice(v.clip, toggleFav);
  }
  function setTarget() {
    const g = goalDraft.goal ?? goalState.goal;
    if (!g) return;
    let n = g;
    if (favBandF) n = withBand(n, 'f0', favBandF[0], favBandF[1]);
    if (favBandS) n = withBand(n, 'sc', favBandS[0], favBandS[1]);
    goalDraft.goal = n;
    goalDraft.back = true;
    goalDraft.isNew = goalDraft.isNew;
    location.hash = goalDraft.isNew ? '#/goal/edit?new=1' : '#/goal/edit';
  }
  const backHref = $derived(goalDraft.isNew && goalDraft.goal ? '#/goal/edit?new=1' : '#/goal/edit');
  function back() {
    if (goalDraft.goal) goalDraft.back = true;
  }
  // mini bar: where a voice sits on the axis that changes
  const mini = (v: number, dom: [number, number], log: boolean) => {
    const f = log ? (Math.log(v) - Math.log(dom[0])) / (Math.log(dom[1]) - Math.log(dom[0])) : (v - dom[0]) / (dom[1] - dom[0]);
    return 6 + Math.min(1, Math.max(0, f)) * 84;
  };
  // the favourites strip: the band around the starred voices on one axis, with tick labels
  const strip = (dom: [number, number], log: boolean, band: [number, number] | null, pts: [number, string][], ticks: number[], fmt: (v: number) => string) => {
    const W = 300;
    const x = (v: number) => 10 + (log ? Math.log(v / dom[0]) / Math.log(dom[1] / dom[0]) : (v - dom[0]) / (dom[1] - dom[0])) * (W - 20);
    return { W, x, band, pts, ticks, fmt };
  };
  const sF = $derived(strip([115, 260], true, favBandF, favList.map((v) => [v.f0, letter(v)] as [number, string]), [120, 150, 180, 210, 240], (v) => String(v)));
  const sS = $derived(strip([0.86, 1.18], false, favBandS, favList.map((v) => [v.sc, letter(v)] as [number, string]), [0.9, 1.0, 1.1], (v) => String(resPct(v))));
</script>

<div class="cmp">
  <a class="back" href={backHref} onclick={back} data-testid="compare-back"><ChevronLeft size={18} aria-hidden="true" />Edit goal</a>
  <div class="pagehead">
    <h1 data-testid="compare">Compare voices</h1>
    <span class="spacer"></span>
    {#if goal && (favBandF || favBandS)}
      <Button variant="secondary" icon={Target} onclick={setTarget} data-testid="set-from-favs">Set target from favourites</Button>
    {/if}
  </div>
  {#if !goal}
    <section class="card empty">
      <p>Set a goal to star voices.</p>
      <Button variant="primary" href="#/goal">Choose a starting point</Button>
    </section>
  {/if}
  <section class="card mapcard" aria-labelledby="cm">
    <div class="card-head">
      <span class="ico"><Map size={18} aria-hidden="true" /></span>
      <h2 id="cm">Where these voices are</h2>
    </div>
    <GoalMap
      {reference}
      goal={tf || ts ? { f0: tf, sc: ts } : null}
      {you}
      picks={[...setA.map((v, i) => ({ f0: v.f0, sc: v.sc, l: LA[i] })), ...setB.map((v, i) => ({ f0: v.f0, sc: v.sc, l: LB[i] }))]}
      strips={{ f0: med(setA), sc: setB.length ? [Math.min(...setB.map((v) => v.sc)), Math.max(...setB.map((v) => v.sc))] : null }}
      xd={[115, 250]}
      yd={[0.86, 1.18]}
      h={320}
      label="Map with two sets of voices: A to D at about {centre.f0.toFixed(0)} Hz with different resonance, E to H at about {resPct(centre.sc)} % with different pitch."
    />
    <ul class="legend xs">
      <li>
        <svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="7" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5" /><text x="8" y="11.5" text-anchor="middle" style="font-size:9px;font-weight:700;fill:var(--text)">A</text></svg>Voices below
      </li>
      {#if you}
        <li>
          <span class="mk you"></span>You now
        </li>
        <li>
          <svg width="16" height="12" aria-hidden="true"><rect x="1" y="1" width="14" height="10" rx="2" fill="var(--you-halo)" fill-opacity=".35" stroke="var(--you)" stroke-width="1.25" stroke-dasharray="4 3" /></svg>Your 95% range
        </li>
      {/if}
      {#if tf || ts}
        <li>
          <svg width="16" height="12" aria-hidden="true"><rect x="1" y="1" width="14" height="10" rx="2" fill="none" stroke="var(--accent-data)" stroke-width="1.5" stroke-dasharray="3 2" /></svg>Target
        </li>
      {/if}
      <li>
        <svg width="10" height="10" aria-hidden="true"><circle cx="5" cy="5" r="3.5" fill="var(--text-muted)" fill-opacity=".5" /></svg>Others
      </li>
    </ul>
  </section>
  <div class="sets">
    {#each [{ id: 'a', title: 'Same pitch', icon: Waves, vs: setA, ls: LA, sub: `About ${centre.f0.toFixed(0)} Hz`, vary: 'sc' as const, range: 'A to D' }, { id: 'b', title: 'Same resonance', icon: AudioLines, vs: setB, ls: LB, sub: `About ${resPct(centre.sc)} %`, vary: 'f0' as const, range: 'E to H' }] as s (s.id)}
      <section class="card setcard" aria-labelledby="set-{s.id}">
        <div class="card-head">
          <span class="ico"><s.icon size={18} aria-hidden="true" /></span>
          <h2 id="set-{s.id}">{s.title}</h2>
          <span class="spacer"></span>
          <Button variant="ghost" icon={Play} onclick={() => void playAll(s.id, s.vs)} disabled={!s.vs.length} data-testid="play-all-{s.id}">
            {playingSet === s.id ? 'Stop' : `Play ${s.range}`}
          </Button>
        </div>
        <p class="sm muted">{s.sub}</p>
        <div class="list" role="list">
          {#each s.vs as v, i (v.clip)}
            <div class="vrow" role="listitem" data-testid="voice-{s.ls[i]}">
              <ClipButton clip={v.clip} what="voice {s.ls[i]}, {v.f0.toFixed(0)} Hz, {resPct(v.sc)} %" />
              <span class="lt" aria-hidden="true">{s.ls[i]}</span>
              <div style="min-width:0">
                <div class="num" style="font-weight:600">
                  {#if s.vary === 'sc'}<span class="muted" style="font-weight:400">{v.f0.toFixed(0)} Hz ·</span> {resPct(v.sc)} %{:else}{v.f0.toFixed(0)} Hz <span class="muted" style="font-weight:400">· {resPct(v.sc)} %</span>{/if}
                </div>
                <div class="xs muted">{v.corpus}{v.dur ? ` · ${v.dur.toFixed(1)} s` : ''}</div>
              </div>
              <svg class="mb" viewBox="0 0 96 20" aria-hidden="true">
                <line x1="6" x2="90" y1="10" y2="10" stroke="var(--axis)" stroke-width="3" stroke-linecap="round" />
                <circle cx={s.vary === 'sc' ? mini(v.sc, [0.88, 1.16], false) : mini(v.f0, [120, 230], true)} cy="10" r="5" fill="var(--accent-data)" stroke="var(--surface)" stroke-width="1.5" />
              </svg>
              <span class="favbtn" class:on={isFav(v)}>
                <IconButton
                  icon={Star}
                  label={isFav(v) ? `Remove voice ${s.ls[i]} from favourites` : `Add voice ${s.ls[i]} to favourites`}
                  aria-pressed={isFav(v)}
                  disabled={!goal}
                  data-testid="star-{s.ls[i]}"
                  onclick={() => star(v)}
                />
              </span>
            </div>
          {/each}
        </div>
      </section>
    {/each}
  </div>
  {#if favList.length}
    <section class="card" aria-labelledby="cf">
      <div class="card-head">
        <span class="ico"><Star size={18} aria-hidden="true" /></span>
        <h2 id="cf">From your favourites</h2>
      </div>
      {#each [{ n: 'Pitch', s: sF, unit: ' Hz', b: favBandF, d: (v: number) => v.toFixed(0) }, { n: 'Resonance', s: sS, unit: ' %', b: favBandS, d: (v: number) => String(resPct(v)) }] as r (r.n)}
        <div class="dist" data-testid="fav-{r.n.toLowerCase()}">
          <span>{r.n}</span>
          <svg viewBox="0 0 {r.s.W} 44" aria-label="{r.n} of your favourite voices">
            {#each r.s.ticks as t (t)}
              <text x={r.s.x(t)} y="42" text-anchor="middle" class="tk">{r.s.fmt(t)}</text>
            {/each}
            <line x1="8" x2={r.s.W - 8} y1="14" y2="14" stroke="var(--axis)" stroke-width="3" stroke-linecap="round" />
            {#if r.s.band}
              <rect x={r.s.x(r.s.band[0])} y="4" width={Math.max(4, r.s.x(r.s.band[1]) - r.s.x(r.s.band[0]))} height="20" rx="5" fill="var(--accent-soft)" stroke="var(--accent-data)" stroke-width="1.5" />
            {/if}
            {#each r.s.pts as [v, l] (l)}
              <circle cx={r.s.x(v)} cy="14" r="8" fill="var(--surface)" stroke="var(--text)" stroke-width="1.5" />
              <text x={r.s.x(v)} y="17.5" text-anchor="middle" style="font-size:10px;font-weight:700;fill:var(--text)">{l}</text>
            {/each}
          </svg>
          <span class="r">{#if r.b}<b class="num">{r.d(r.b[0])}–{r.d(r.b[1])}{r.unit}</b>{/if}</span>
        </div>
      {/each}
    </section>
  {/if}
</div>

<style>
  .cmp {
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
  }
  .back {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-1);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    min-height: var(--touch);
    align-self: flex-start;
  }
  .pagehead {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    flex-wrap: wrap;
  }
  .pagehead h1 {
    margin: 0;
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-2);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
  }
  .ico {
    color: var(--text-muted);
    display: grid;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-3);
    list-style: none;
    margin: var(--sp-2) 0 0;
    padding: 0;
    color: var(--text-muted);
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .mk.you {
    display: inline-block;
    width: 12px;
    height: 12px;
    background: var(--you);
    transform: rotate(45deg) scale(0.8);
    border: 2px solid var(--you-ring);
  }
  .sets {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-5);
  }
  @media (max-width: 899px) {
    .sets {
      grid-template-columns: 1fr;
    }
  }
  .vrow {
    display: grid;
    grid-template-columns: 44px 32px minmax(0, 1fr) auto 44px;
    gap: var(--sp-3);
    align-items: center;
    min-height: 60px;
    padding: var(--sp-2);
  }
  .vrow + .vrow {
    border-top: 1px solid var(--border);
  }
  .lt {
    display: inline-grid;
    place-items: center;
    width: 28px;
    height: 28px;
    border-radius: 50%;
    border: 1.5px solid var(--text);
    font-weight: var(--fw-bold);
    font-size: var(--fs-sm);
  }
  .mb {
    display: block;
    width: 96px;
    height: 20px;
  }
  @media (max-width: 639px) {
    .vrow {
      grid-template-columns: 44px 28px minmax(0, 1fr) 44px;
    }
    .mb {
      display: none;
    }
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
  .dist {
    display: grid;
    grid-template-columns: 90px minmax(0, 1fr) 130px;
    gap: var(--sp-3);
    align-items: center;
    font-size: var(--fs-sm);
  }
  .dist + .dist {
    margin-top: var(--sp-2);
  }
  .dist svg {
    display: block;
    width: 100%;
    height: 44px;
    overflow: visible;
  }
  .dist .tk {
    font-size: 10px;
    fill: var(--text-muted);
  }
  .dist .r {
    text-align: right;
  }
  @media (max-width: 639px) {
    .dist {
      grid-template-columns: 1fr auto;
    }
    .dist svg {
      grid-column: 1 / 3;
      grid-row: 2;
    }
  }
  .empty {
    display: flex;
    gap: var(--sp-4);
    align-items: center;
    flex-wrap: wrap;
  }
  .empty p {
    margin: 0;
  }
</style>
