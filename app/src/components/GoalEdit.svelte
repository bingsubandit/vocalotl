<script lang="ts">
  import { resPct } from '../lib/resonance';
  // Step 2 of setting a goal, and the editor of an existing one: what each part should do, the goal on the map, the start
  // session, favourite voices. Mockup: docs/design/mockups/goal-edit.html (owner-approved 2026-12-18, fewer words).
  import { onMount } from 'svelte';
  import Target from '@lucide/svelte/icons/target';
  import Hourglass from '@lucide/svelte/icons/hourglass';
  import Map from '@lucide/svelte/icons/map';
  import Flag from '@lucide/svelte/icons/flag';
  import Star from '@lucide/svelte/icons/star';
  import Check from '@lucide/svelte/icons/check';
  import GitCompareArrows from '@lucide/svelte/icons/git-compare-arrows';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import GoalShell from './GoalShell.svelte';
  import GoalCue from './GoalCue.svelte';
  import GoalMap from './GoalMap.svelte';
  import ClipButton from './ClipButton.svelte';
  import Button from '../design/Button.svelte';
  import Collapsible from '../design/Collapsible.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import Sheet from '../design/Sheet.svelte';
  import IconButton from '../design/IconButton.svelte';
  import {
    bandFromFavs,
    PART_IDS,
    PARTS,
    partCi,
    partValue,
    setAim,
    STARTS,
    startAndLatest,
    targetBand,
    toggleFav,
    withBand,
    type AimId,
    type Goal,
    type PartId,
  } from '../lib/goal';
  import { goalDraft, goalState, setGoal } from '../lib/goalStore.svelte';
  import { goalNewOf } from '../lib/router.svelte';
  import type { Reference } from '../lib/reference';
  import { listSessions, type Session } from '../lib/storage';
  import './goals.css';

  let { reference }: { reference: Reference | null } = $props();

  const isNew = goalNewOf(location.hash);
  const source = isNew || goalDraft.back ? goalDraft.goal : goalState.goal;
goalDraft.back = false;
  // Nothing to edit (the page was opened directly, or the goal is Explore): the starting point comes first.
  if (!source || !source.obj) queueMicrotask(() => (location.hash = '#/goal'));
  let g = $state<Goal>(structuredClone($state.snapshot(source) ?? goalState.goal ?? ({} as Goal)));
  let sessions = $state<Session[]>([]);
  onMount(() => {
    void listSessions().then(
      (l) => (sessions = l),
      () => {},
    );
  });
  const sl = $derived(startAndLatest(g, sessions));
  const fav = (clip: string) => reference?.clip?.indexOf(clip) ?? -1;
  const favVoices = $derived(
    g.favs
      .map((c) => ({ clip: c, i: fav(c) }))
      .filter((v) => v.i >= 0 && reference)
      .map((v) => ({ clip: v.clip, f0: reference!.f0[v.i], sc: reference!.scale[v.i], corpus: reference!.corpus?.[v.i], dur: reference!.dur?.[v.i] })),
  );
  const val = (s: Session | null, p: PartId) => {
    if (!s) return null;
    const v = partValue(s.result.cues, p);
    return Number.isFinite(v) && v > 0 ? v : null;
  };
  const day = (t: string) => new Date(t).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' });

  function aim(p: PartId, a: AimId) {
    g = setAim(g, p, a, val(sl.base, p) ?? undefined);
  }
  function band(p: PartId, lo: number, hi: number) {
    g = withBand(g, p, lo, hi);
  }
  function fromFavs(p: 'f0' | 'sc') {
    const b = bandFromFavs(reference, g.favs, p);
    if (b) g = withBand(g, p, b[0], b[1]);
  }
  const goalBands = $derived({ f0: targetBand(g, 'f0'), sc: targetBand(g, 'sc') });
  const startName = $derived(STARTS.find((s) => s.id === g.start)?.name ?? '');
  const nowV = $derived(sl.now ? { f0: val(sl.now, 'f0'), sc: val(sl.now, 'sc') } : null);
  const baseV = $derived(sl.base ? { f0: val(sl.base, 'f0'), sc: val(sl.base, 'sc') } : null);

  function save() {
    const name = g.name.trim() || startName || 'My goal';
    setGoal({ ...g, name, updatedAt: Date.now() });
    goalDraft.goal = null;
    location.hash = '#/';
  }
  // Compare voices is another page: the unsaved changes travel with the draft and come back with it.
  function toCompare() {
    goalDraft.goal = $state.snapshot(g) as Goal;
    goalDraft.isNew = isNew;
    goalDraft.back = true;
  }
  function leave() {
    goalDraft.goal = null;
    location.hash = isNew ? '#/goal' : '#/';
  }
  let removing = $state(false);
  function remove() {
    setGoal(null);
    goalDraft.goal = null;
    location.hash = '#/';
  }
  let sheet = $state(false);
  function pickBase(id: string) {
    g = { ...g, baseId: id, updatedAt: Date.now() };
    sheet = false;
  }
  const baseLabel = $derived(
    sl.base ? `${day(sl.base.createdAt)}${sessions.length && sl.base.id === sessions[sessions.length - 1].id ? ' · first session' : ''}` : 'No session yet',
  );
  const LATER = ['Vocal weight', 'Brightness of “s”', 'Vowel spread'];
</script>

<GoalShell
  steps={isNew ? ['Starting point', 'Details'] : []}
  current={1}
  title={isNew ? undefined : 'Edit goal'}
  onclose={leave}
  closeLabel={isNew ? 'Back' : undefined}
  wide
>
  {#snippet children()}
    {#if g.obj}
      <div class="col" style="gap: var(--sp-2)">
        {#if isNew}<h1 data-testid="goal-edit">Set the details</h1>{/if}
        <p class="muted lead" data-testid="goal-edit-line">Ignored parts are still measured.</p>
      </div>
      <div class="twocol">
        <div class="col" style="gap: var(--sp-5)">
          <section class="card" aria-labelledby="gn">
            <div class="fieldrow">
              <div class="col" style="gap:4px;flex:1;min-width:240px">
                <label for="goal-name" class="sm" id="gn" style="font-weight:600">Name</label>
                <input id="goal-name" class="textin" maxlength="60" bind:value={g.name} data-testid="goal-name" />
              </div>
              <div class="col" style="gap:4px">
                <span class="sm" style="font-weight:600">Starting point</span>
                <div class="row">
                  <span class="chosen"><Check size={14} aria-hidden="true" />{startName}</span>
                  <a href="#/goal" class="sm change" data-testid="goal-change-start">Change</a>
                </div>
              </div>
            </div>
          </section>
          <section class="card" aria-labelledby="ga" style="padding-block: var(--sp-3)">
            <div class="card-head">
              <span class="ico"><Target size={18} aria-hidden="true" /></span>
              <h2 id="ga">What to aim for</h2>
            </div>
            <div class="g-cues">
              {#each PART_IDS as p (p)}
                <GoalCue
                  part={p}
                  obj={g.obj[p]}
                  base={val(sl.base, p)}
                  now={val(sl.now, p)}
                  ci={sl.now ? partCi(sl.now.result.cues, p) : null}
                  baseCi={sl.base ? partCi(sl.base.result.cues, p) : null}
                  hasFavs={(p === 'f0' || p === 'sc') && favVoices.length > 0}
                  onaim={(a) => aim(p, a)}
                  onband={(lo, hi) => band(p, lo, hi)}
                  onfavs={() => fromFavs(p as 'f0' | 'sc')}
                />
              {/each}
            </div>
            <Collapsible title="Being tested" icon={Hourglass}>
              <p class="sm muted">{LATER.join(', ')}</p>
            </Collapsible>
          </section>
        </div>
        <div class="side">
          <section class="card" aria-labelledby="gm">
            <div class="card-head">
              <span class="ico"><Map size={18} aria-hidden="true" /></span>
              <h2 id="gm">On the map</h2>
            </div>
            <GoalMap
              {reference}
              goal={goalBands.f0 || goalBands.sc ? goalBands : null}
              start={baseV?.f0 && baseV.sc ? { f0: baseV.f0, sc: baseV.sc } : null}
              you={nowV?.f0 && nowV.sc && sl.now ? { f0: nowV.f0, sc: nowV.sc, f0ci: partCi(sl.now.result.cues, 'f0'), scci: partCi(sl.now.result.cues, 'sc') } : null}
              favs={favVoices.map((v) => [v.f0, v.sc] as [number, number])}
              h={260}
              label="Your goal on the map. {goalBands.f0 ? `Target pitch ${goalBands.f0[0]} to ${goalBands.f0[1]} Hz. ` : ''}{goalBands.sc ? `Target resonance ${goalBands.sc[0]} to ${goalBands.sc[1]}. ` : ''}"
            />
            <ul class="legend xs">
              {#if nowV}
                <li><span class="mk you"></span>Now</li>
              {/if}
              {#if baseV}
                <li>
                  <svg width="12" height="12" aria-hidden="true"><path d="M6 1L11 6L6 11L1 6Z" fill="none" stroke="currentColor" stroke-width="1.5" /></svg>Start
                </li>
              {/if}
              {#if goalBands.f0 || goalBands.sc}
                <li>
                  <svg width="16" height="12" aria-hidden="true"><rect x="1" y="1" width="14" height="10" rx="2" fill="none" stroke="var(--accent-data)" stroke-width="1.5" stroke-dasharray="3 2" /></svg>Target
                </li>
              {/if}
              {#if favVoices.length}
                <li><Star size={12} aria-hidden="true" />Favourite</li>
              {/if}
            </ul>
          </section>
          <section class="card" aria-labelledby="gb">
            <div class="card-head">
              <span class="ico"><Flag size={18} aria-hidden="true" /></span>
              <h2 id="gb">Start point</h2>
            </div>
            <div class="row" style="gap: var(--sp-3)">
              <div style="flex:1">
                {#if sl.base}
                  <b data-testid="goal-base">{baseLabel}</b>
                  <div class="sm muted num">
                    {val(sl.base, 'f0') ? `${val(sl.base, 'f0')!.toFixed(0)} Hz` : 'no pitch'} · {val(sl.base, 'sc') ? resPct(val(sl.base, 'sc')!) + ' %' : '–'}
                  </div>
                {:else}
                  <b>Your first session</b>
                {/if}
              </div>
              {#if sessions.length > 1}
                <Button variant="secondary" onclick={() => (sheet = true)} data-testid="goal-base-change">Change</Button>
              {/if}
            </div>
          </section>
          <section class="card favs" aria-labelledby="gf">
            <div class="card-head">
              <span class="ico"><Star size={18} aria-hidden="true" /></span>
              <h2 id="gf">Favourite voices</h2>
              <span class="spacer"></span>
              <span class="xs muted">{favVoices.length} of 10</span>
            </div>
            {#if favVoices.length}
              <div class="list">
                {#each favVoices.slice(0, 3) as v, i (v.clip)}
                  <div class="li">
                    <ClipButton clip={v.clip} what="favourite voice {i + 1}, {v.f0.toFixed(0)} Hz" />
                    <div style="flex: 1; min-width: 0">
                      <div class="main-t num">{v.f0.toFixed(0)} Hz · {resPct(v.sc)} %</div>
                      <div class="xs muted">{v.corpus}{v.dur ? ` · ${v.dur.toFixed(1)} s` : ''}</div>
                    </div>
                    <span class="favbtn">
                      <IconButton
                        icon={Star}
                        label="Remove from favourites"
                        aria-pressed="true"
                        onclick={() => (g = toggleFav(g, v.clip))}
                      />
                    </span>
                  </div>
                {/each}
              </div>
            {:else}
              <p class="sm muted">None yet.</p>
            {/if}
            <a href="#/goal/compare" onclick={toCompare} class="btn ghost compare" data-testid="goal-compare"><GitCompareArrows size={18} aria-hidden="true" />Compare voices</a>
          </section>
          {#if !isNew}
            <Button variant="ghost" icon={Trash2} onclick={() => (removing = true)} data-testid="goal-remove">Remove goal</Button>
          {/if}
        </div>
      </div>
    {/if}
  {/snippet}
  {#snippet dock()}
    <Button variant="primary" size="lg" onclick={save} data-testid="goal-save" data-autofocus>Save goal</Button>
  {/snippet}
</GoalShell>

<Sheet bind:open={sheet} title="Start point">
  <div class="list" role="radiogroup" aria-label="Start session">
    {#each [...sessions].reverse() as s (s.id)}
      <button type="button" class="pick" role="radio" aria-checked={s.id === sl.base?.id} onclick={() => pickBase(s.id)} data-testid="base-{s.id}">
        <span class="rd" aria-hidden="true"></span>
        <span class="num">{day(s.createdAt)}</span>
        <span class="muted num">{Number.isFinite(s.result.cues.f0MedianHz) ? `${s.result.cues.f0MedianHz.toFixed(0)} Hz` : ''} · {resPct(s.result.cues.scale)} %</span>
      </button>
    {/each}
  </div>
</Sheet>
<ConfirmDialog
  bind:open={removing}
  title="Remove goal?"
  body="Your sessions stay as they are."
  confirm="Remove goal"
  cancel="Keep goal"
  onconfirm={remove}
  testid="goal-remove-dialog"
/>

<style>
  .twocol {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 340px;
    gap: var(--sp-5);
    align-items: start;
  }
  @media (max-width: 1100px) {
    .twocol {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  .side {
    display: flex;
    flex-direction: column;
    gap: var(--sp-5);
    position: sticky;
    top: 88px;
  }
  @media (max-width: 1100px) {
    .side {
      position: static;
    }
  }
  .lead {
    max-width: var(--measure);
  }
  .fieldrow {
    display: flex;
    gap: var(--sp-3);
    align-items: center;
    flex-wrap: wrap;
  }
  .textin {
    height: var(--touch);
    padding: 0 var(--sp-3);
    border: 1px solid var(--border-strong);
    border-radius: var(--r-sm);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-weight: var(--fw-medium);
    min-width: 260px;
    width: 100%;
  }
  .textin:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 2px;
  }
  @media (max-width: 639px) {
    .textin {
      min-width: 0;
    }
  }
  .chosen {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    height: 32px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    background: var(--surface-2);
    border: 1px solid var(--border);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .change {
    min-height: 44px;
    display: inline-flex;
    align-items: center;
    padding: 0 var(--sp-2);
  }
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin-bottom: var(--sp-3);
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
  .list {
    display: flex;
    flex-direction: column;
  }
  .li {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-2) 0;
  }
  .li + .li {
    border-top: 1px solid var(--border);
  }
  .main-t {
    font-weight: var(--fw-semibold);
  }
  .favbtn :global(.iconbtn) {
    color: var(--accent-link, var(--accent));
  }
  .favbtn :global(svg) {
    fill: currentColor;
  }
  .compare {
    margin-top: var(--sp-2);
    width: 100%;
  }
  .pick {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    min-height: var(--touch);
    padding: 0 var(--sp-2);
    border: 0;
    border-top: 1px solid var(--border);
    background: transparent;
    font: inherit;
    color: inherit;
    text-align: left;
    cursor: pointer;
  }
  .pick .rd {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    border: 2px solid var(--border-strong);
    display: grid;
    place-items: center;
  }
  .pick[aria-checked='true'] .rd {
    border-color: var(--accent);
  }
  .pick[aria-checked='true'] .rd::after {
    content: '';
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--accent);
  }
</style>
