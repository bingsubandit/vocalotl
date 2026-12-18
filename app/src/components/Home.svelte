<script lang="ts">
  import { resPct, fmtRes } from '../lib/resonance';
  import type { Reference } from '../lib/reference';
  import { listSessions, type Session } from '../lib/storage';
  import { sessionsRev } from '../lib/sessionsStore.svelte';
  import { bumpSessions } from '../lib/sessionsStore.svelte';
  import { groupBands } from '../lib/bands';
  import { direction } from '../lib/change';
  import { describePitch, noteName } from '../lib/describe';
  import { summarize } from '../lib/summary';
  import { semitones, trends } from '../lib/progress';
  import { visibleMask, ALL_ON } from '../lib/mapfilter';
  import IconBadge from '../design/IconBadge.svelte';
  import Badge from '../design/Badge.svelte';
  import Button from '../design/Button.svelte';
  import DistStrip from './DistStrip.svelte';
  import GoalCard from './GoalCard.svelte';
  import GoalStrip from './GoalStrip.svelte';
  import { goalState } from '../lib/goalStore.svelte';
  import { PARTS, partCi, startAndLatest, type PartId } from '../lib/goal';
  import MapPlot from './MapPlot.svelte';
  import Sparkline from './Sparkline.svelte';
  import CalendarStrip from './CalendarStrip.svelte';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import MicIcon from '@lucide/svelte/icons/mic';
  import Upload from '@lucide/svelte/icons/upload';
  import Waves from '@lucide/svelte/icons/waves';
  import History from '@lucide/svelte/icons/history';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import MoveUpRight from '@lucide/svelte/icons/move-up-right';
  import MoveDownRight from '@lucide/svelte/icons/move-down-right';
  import Equal from '@lucide/svelte/icons/equal';
  import ShieldCheck from '@lucide/svelte/icons/shield-check';
  import Info from '@lucide/svelte/icons/info';
  import Ear from '@lucide/svelte/icons/ear';
  import BookOpen from '@lucide/svelte/icons/book-open';
  import Dumbbell from '@lucide/svelte/icons/dumbbell';
  import WandSparkles from '@lucide/svelte/icons/wand-sparkles';
  import Users from '@lucide/svelte/icons/users';

  let {
    reference,
    onrecord,
    onfile,
    onopen,
  }: {
    reference: Reference | null;
    onrecord: () => void;
    onfile: (e: Event) => void;
    onopen: (s: Session) => void;
  } = $props();

  let sessions = $state<Session[] | null>(null);
  $effect(() => {
    void sessionsRev.n;
    void listSessions().then(
      (l) => (sessions = l),
      () => (sessions = []),
    );
  });
  const sum = $derived(sessions ? summarize(sessions) : null);
  const goal = $derived(goalState.goal);
  const gsl = $derived(startAndLatest(goal, sessions ?? []));
  const now = new Date();

  const day = (t: Date | string) =>
    new Date(t).toLocaleDateString(undefined, {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
    });
  const short = (t: string) =>
    new Date(t).toLocaleDateString(undefined, {
      day: 'numeric',
      month: 'short',
    });
  const ago = (t: string) => {
    const a = new Date(t);
    const n = Math.round(
      (new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() -
        new Date(a.getFullYear(), a.getMonth(), a.getDate()).getTime()) /
        86400000,
    );
    return n <= 0 ? 'today' : n === 1 ? 'yesterday' : `${n} days ago`;
  };
  const cues = (s: Session) => s.result.cues;
  const problems = $derived(
    sum
      ? sum.latest.result.flags.filter((f) => f.level === 'problem').length
      : 0,
  );
  const dir = $derived(sum?.change ? direction(sum.change) : 'none');
  const pct = $derived(
    sum?.change ? Math.abs(sum.change.rel * 100).toFixed(0) : '',
  );
  const signed = (v: number, digits = 0) => {
    const r = Number(v.toFixed(digits));
    return `${r > 0 ? '+' : r < 0 ? '−' : ''}${Math.abs(r).toFixed(digits)}`;
  };
  // Pitch since the first session, as a plain difference (its reliable-change verdict, lib/change.ts SDC_F0_REL, has no
  // approved slot in the mockups yet).
  const pitchClear = $derived(
    sum?.change
      ? trends([sum.first, sum.latest]).some((t) => t.kind === 'pitch')
      : false,
  );
  const pitch = $derived.by(() => {
    if (!sum?.change) return null;
    const a = cues(sum.first).f0MedianHz;
    const b = cues(sum.latest).f0MedianHz;
    if (!Number.isFinite(a) || !Number.isFinite(b)) return { missing: true };
    return { missing: false, a, b, d: b - a, st: semitones(b, a) };
  });
  const pitchPoints = $derived(
    sessions
      ? [...sessions]
          .reverse()
          .filter((s) => Number.isFinite(cues(s).f0MedianHz))
          .map((s) => {
            const c = cues(s);
            return {
              t: Date.parse(s.createdAt),
              v: c.f0MedianHz,
              lo: c.f0MedianCi?.[0] ?? c.f0MedianHz,
              hi: c.f0MedianCi?.[1] ?? c.f0MedianHz,
            };
          })
      : [],
  );
  const times = $derived((sessions ?? []).map((s) => Date.parse(s.createdAt)));
  const mask = $derived(reference ? visibleMask(reference, ALL_ON) : []);
  // First visit: a sample "you" on the map preview, so the page shows what the result will look like.
  const NONE: never[] = [];
  const SAMPLE = {
    f0: 193,
    f0Ci: [183, 204] as [number, number],
    scale: 0.99,
    ci: [0.95, 1.28] as [number, number],
  };
  const voices = $derived(reference ? reference.n.toLocaleString('en') : null);
</script>

{#snippet fileLink()}
  <label class="filelink">
    <Upload size={18} aria-hidden="true" />
    Use a file
    <input
      type="file"
      accept="audio/*"
      class="sr-only"
      onchange={onfile}
      data-testid="file-input"
    />
  </label>
{/snippet}

{#if sessions === null}
  <div class="loading">
    <IconBadge icon={AudioLines} name="audio-lines" pulse size={96} />
  </div>
{:else if !sum}
  <div class="page-home">
    <section class="hero" aria-labelledby="home-h">
      <div class="copy">
        <div class="trust" data-testid="banner">
          <Badge kind="accent" icon={ShieldCheck}
            >Saved only on this device</Badge
          >
          <Badge icon={Info}>Early version</Badge>
        </div>
        <h1 id="home-h">See how your voice compares.</h1>
        <p class="lead">
          Read a short passage aloud for about a minute. You get your pitch and
          resonance, shown next to {voices ?? 'thousands of'} other voices.
        </p>
        <div class="ctas">
          <Button
            variant="secondary"
            size="lg"
            icon={MicIcon}
            onclick={onrecord}
            data-testid="start-mic"
            >Start recording</Button
          >
          {@render fileLink()}
        </div>
      </div>
      <div class="art">
        {#if reference}
          <div class="preview" aria-hidden="true">
            <div class="cap">Example of your result</div>
            <MapPlot
              {reference}
              user={SAMPLE}
              past={NONE}
              {mask}
              selected={null}
              onselect={() => {}}
              interactive={false}
              preview
              describe={() => ''}
            />
          </div>
        {/if}
        <div class="badge-art">
          <IconBadge icon={AudioLines} name="audio-lines" size={88} />
        </div>
      </div>
    </section>
    <section class="steps" aria-label="How it works">
      <div class="step">
        <span class="n"><Ear size={22} aria-hidden="true" /></span>
        <div>
          <b>Sound check</b>
          <span class="small muted"
            >9 seconds. Stay quiet, say “aaah”, stay quiet.</span
          >
        </div>
      </div>
      <div class="step">
        <span class="n"><BookOpen size={22} aria-hidden="true" /></span>
        <div>
          <b>Read aloud</b>
          <span class="small muted"
            >Read the Rainbow Passage shown on screen.</span
          >
        </div>
      </div>
      <div class="step">
        <span class="n"><ChartSpline size={22} aria-hidden="true" /></span>
        <div>
          <b>See your result</b>
          <span class="small muted"
            >See your pitch and resonance on a map. The result is saved in
            Progress.</span
          >
        </div>
      </div>
    </section>
    <section aria-labelledby="later-h">
      <h2 id="later-h" class="eyebrow">Not available yet</h2>
      <div class="later-row">
        <div class="soon">
          <Dumbbell size={20} aria-hidden="true" />
          <div>
            <b>Practice</b>
            <div class="small muted">
              Live pitch and resonance meters with a target range.
            </div>
          </div>
        </div>
        <div class="soon">
          <WandSparkles size={20} aria-hidden="true" />
          <div>
            <b>Hear your voice changed</b>
            <div class="small muted">
              Play your recording with a higher or lower pitch or resonance.
            </div>
          </div>
        </div>
        <div class="soon">
          <Users size={20} aria-hidden="true" />
          <div>
            <b>How others hear you</b>
            <div class="small muted">
              A guess at whether listeners hear your voice as female or male.
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
{:else}
  <div class="page-home">
    <section class="card today" aria-labelledby="home-dash-h">
      <div class="grow">
        <div class="small muted">
          {day(now)} · last session {ago(sum.latest.createdAt)}
        </div>
        <h1 id="home-dash-h">Record today’s session</h1>
        <p class="muted">
          It takes about a minute. For the best comparison, use the same
          passage, the same room and the same microphone each time.
        </p>
      </div>
      <div class="acts">
        <Button
          variant="secondary"
          size="lg"
          icon={MicIcon}
          onclick={onrecord}
          title="Start a new session; this one stays saved"
          data-testid="start-mic"
          >New recording</Button
        >
        {@render fileLink()}
      </div>
    </section>

    <div class="grid2">
      <section class="card link latest" aria-labelledby="lt">
        <div class="card-head">
          <span class="ico"><History size={18} aria-hidden="true" /></span>
          <h2 id="lt">Latest · {day(sum.latest.createdAt)}</h2>
          <span class="spacer"></span>
          {#if problems}
            <Badge kind="warn"
              >{problems} {problems === 1 ? 'problem' : 'problems'} in
              checks</Badge
            >
          {:else}
            <Badge kind="ok">Checks fine</Badge>
          {/if}
          <ChevronRight class="muted" size={20} aria-hidden="true" />
        </div>
        {#each [{ k: 'f0', t: 'Pitch', icon: AudioLines }, { k: 'scale', t: 'Resonance', icon: Waves }] as m (m.k)}
          {@const c = cues(sum.latest)}
          {@const v = m.k === 'f0' ? c.f0MedianHz : c.scale}
          {@const ci = m.k === 'f0' ? (c.f0MedianCi ?? null) : c.scaleCi}
          {@const fmt = (n: number) =>
            m.k === 'f0' ? n.toFixed(0) : String(resPct(n))}
          <div class="lrow">
            <div
              class="metric"
              data-testid={m.k === 'f0' ? 'home-pitch' : 'home-resonance'}
            >
              <h3 class="label">
                <m.icon size={14} aria-hidden="true" />{m.t}
              </h3>
              {#if Number.isFinite(v)}
                <div class="top">
                  <span class="val num">{fmt(v)}</span>
                  <span class="unit">{m.k === 'f0' ? 'Hz' : '%'}</span>
                  {#if m.k === 'f0'}
                    <span class="pillval">{noteName(v)}</span>
                  {/if}
                </div>
                {#if ci}
                  <div class="xs muted">
                    95% range {fmt(ci[0])}–{fmt(ci[1])}{m.k === 'f0' ? '' : ' %'}
                  </div>
                {/if}
              {:else}
                <p class="miss">{describePitch(c).headline}</p>
              {/if}
            </div>
            {#if Number.isFinite(v) && goal}
              {@const pid = (m.k === 'f0' ? 'f0' : 'sc') as PartId}
              {@const bv = gsl.base ? (pid === 'f0' ? cues(gsl.base).f0MedianHz : cues(gsl.base).scale) : null}
              <div class="strip" data-testid="goal-strip-{pid}">
                <GoalStrip
                  part={pid}
                  obj={goal.obj ? goal.obj[pid] : 'explore'}
                  base={bv !== null && Number.isFinite(bv) ? bv : null}
                  now={v}
                  {ci}
                  baseCi={gsl.base ? partCi(cues(gsl.base), pid) : null}
                />
              </div>
            {:else if Number.isFinite(v)}
              <div class="strip">
                <DistStrip
                  metric={m.k as 'f0' | 'scale'}
                  {reference}
                  value={v}
                  {ci}
                  label={m.t}
                  female={groupBands(reference, 'F', m.k as 'f0' | 'scale')}
                  male={groupBands(reference, 'M', m.k as 'f0' | 'scale')}
                />
              </div>
            {/if}
          </div>
        {/each}
        <div class="legend">
          {#if goal}
            <span><span class="mk you"></span>&nbsp;Now, 95% range</span>
            <span
              ><svg width="4" height="14" aria-hidden="true"><line x1="2" x2="2" y1="0" y2="14" stroke="currentColor" stroke-dasharray="3 2" stroke-width="1.5" /></svg
              >Start</span
            >
            {#if goal.obj && (goal.obj.f0.o === 'target' || goal.obj.sc.o === 'target')}
              <span
                ><svg width="16" height="12" aria-hidden="true"><rect x="1" y="1" width="14" height="10" rx="2" fill="var(--accent-soft)" stroke="var(--accent-data)" stroke-width="1.5" /></svg
                >Target</span
              >
            {/if}
          {:else}
            <span><span class="mk f"></span>Female</span>
            <span><span class="mk m"></span>Male</span>
            <span><span class="mk you"></span>&nbsp;You</span>
          {/if}
          <span class="spacer"></span>
          <button
            type="button"
            class="open"
            onclick={() => onopen(sum.latest)}
            data-testid="open-latest"
          >
            Open session<ChevronRight size={14} aria-hidden="true" />
          </button>
        </div>
      </section>

      {#if goal}
        <GoalCard {goal} base={gsl.base} now={gsl.now} />
      {:else}
      <section
        class="card link since"
        aria-labelledby="ch"
        data-testid="change"
      >
        <div class="card-head">
          <span class="ico"><ChartSpline size={18} aria-hidden="true" /></span>
          <h2 id="ch">Since you started · {short(sum.first.createdAt)}</h2>
          <span class="spacer"></span>
          <a class="stretch" href="#/progress" aria-label="Open Progress"></a>
          <ChevronRight class="muted" size={20} aria-hidden="true" />
        </div>
        <div class="col">
          {#if !sum.change}
            <p class="muted">
              Make a new recording on another day to see how your pitch and
              resonance change.
            </p>
            <Sparkline
              points={sum.points}
              label="Resonance over 1 session, latest {cues(sum.latest).scale.toFixed(2)}"
            />
          {:else}
            <div class="trend" data-testid="change-pitch">
              {#if pitch?.missing}
                <span class="ic flat"
                  ><Equal size={20} aria-hidden="true"
                /></span>
                <div class="grow">
                  <b>Pitch not compared</b>
                  <div class="small muted">
                    Pitch could not be measured in the first or the latest
                    session.
                  </div>
                </div>
              {:else if pitch}
                <span class="ic flat">
                  {#if Math.round(pitch.d!) > 0}
                    <MoveUpRight size={20} aria-hidden="true" />
                  {:else if Math.round(pitch.d!) < 0}
                    <MoveDownRight size={20} aria-hidden="true" />
                  {:else}
                    <Equal size={20} aria-hidden="true" />
                  {/if}
                </span>
                <div class="grow">
                  <b>Pitch {signed(pitch.d!)} Hz</b>
                  <div class="small muted">
                    {pitch.a!.toFixed(0)} → {pitch.b!.toFixed(0)} Hz ·
                    {signed(pitch.st!, 1)} st{#if !pitchClear}
                      · no clear change yet{/if}
                  </div>
                </div>
              {/if}
              <div class="sp">
                <Sparkline
                  testid="sparkline-pitch"
                  showBand={false}
                  points={pitchPoints}
                  label="Pitch over {pitchPoints.length} sessions, latest {cues(sum.latest).f0MedianHz.toFixed(0)} Hz"
                />
              </div>
            </div>
            <div class="trend">
              <span
                class="ic"
                class:up={dir !== 'none'}
                class:flat={dir === 'none'}
              >
                {#if dir === 'up'}
                  <MoveUpRight size={20} aria-hidden="true" />
                {:else if dir === 'down'}
                  <MoveDownRight size={20} aria-hidden="true" />
                {:else}
                  <Equal size={20} aria-hidden="true" />
                {/if}
              </span>
              <div class="grow">
                {#if dir === 'none'}
                  <b>Resonance: no clear change yet</b>
                  <div class="small muted">
                    {resPct(cues(sum.first).scale)} →
                    {fmtRes(cues(sum.latest).scale)}
                    · The change is small enough that it may be measurement
                    error.
                  </div>
                {:else}
                  <b
                    >Resonance: clear change, {pct}%
                    {dir === 'up' ? 'higher' : 'lower'}</b
                  >
                  <div class="small muted">
                    {resPct(cues(sum.first).scale)} →
                    {fmtRes(cues(sum.latest).scale)}
                    · The change is larger than the usual measurement error.
                  </div>
                {/if}
              </div>
              <div class="sp">
                <Sparkline
                  showBand={false}
                  points={sum.points}
                  label="Resonance over {sum.points.length} {sum.points.length === 1 ? 'session' : 'sessions'}, latest {cues(sum.latest).scale.toFixed(2)}"
                />
              </div>
            </div>
          {/if}
          <CalendarStrip {times} nWeeks={9} compact />
        </div>
      </section>
      {/if}
    </div>
    {#if !goal}
      <a class="btn ghost setgoal" href="#/goal" data-testid="set-goal">Set a goal</a>
    {/if}

    <section class="soon coming" aria-labelledby="pc">
      <Dumbbell size={20} aria-hidden="true" />
      <div>
        <b id="pc">Practice is not available yet</b>
        <div class="small muted">
          Live meters and a target range, to practise between recordings.
        </div>
      </div>
    </section>
  </div>
{/if}

<style>
  .setgoal {
    justify-self: start;
  }
  .page-home {
    display: grid;
    gap: var(--sp-5);
  }
  .loading {
    display: grid;
    place-items: center;
    padding: var(--sp-16) 0;
  }
  .grow {
    flex: 1;
    min-width: 0;
  }
  .small {
    font-size: var(--fs-sm);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .spacer {
    flex: 1;
  }

  /* first visit */
  .hero {
    display: grid;
    grid-template-columns: 1.1fr 0.9fr;
    gap: var(--sp-8);
    align-items: center;
    background: linear-gradient(160deg, var(--accent-soft), var(--surface) 60%);
    border: 1px solid var(--border);
    border-radius: var(--r-xl);
    padding: var(--sp-12) var(--sp-10);
    box-shadow: var(--elev-1);
  }
  .trust {
    display: flex;
    gap: var(--sp-2);
    flex-wrap: wrap;
    margin-bottom: var(--sp-5);
  }
  .hero h1 {
    display: block;
    margin: 0 0 var(--sp-4);
    font-size: var(--fs-4xl);
    line-height: 1.05;
  }
  .lead {
    max-width: 30rem;
    margin: 0 0 var(--sp-6);
    font-size: var(--fs-lg);
    color: var(--text-muted);
  }
  .ctas {
    display: flex;
    gap: var(--sp-3);
    flex-wrap: wrap;
    align-items: center;
  }
  .art {
    display: grid;
    place-items: center;
  }
  .preview {
    width: 100%;
    max-width: 360px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--r-lg);
    box-shadow: var(--elev-2);
    padding: var(--sp-3);
  }
  .cap {
    font-size: var(--fs-xs);
    font-weight: var(--fw-semibold);
    color: var(--text-muted);
    margin-bottom: var(--sp-1);
  }
  .badge-art {
    display: none;
  }
  .steps,
  .later-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: var(--sp-4);
  }
  .step {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
  }
  .step b {
    display: block;
  }
  .n {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border-radius: var(--r-md);
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
    flex: none;
  }
  .eyebrow {
    margin: 0 0 var(--sp-3);
    font-family: var(--font-sans);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--text-muted);
  }
  .soon {
    display: flex;
    gap: var(--sp-3);
    align-items: center;
    padding: var(--sp-4);
    border: 1px dashed var(--border-strong);
    border-radius: var(--r-lg);
    color: var(--text-muted);
  }
  .soon b {
    color: var(--text);
  }

  /* returning */
  .today {
    display: flex;
    align-items: center;
    gap: var(--sp-6);
    padding: var(--sp-6) var(--sp-8);
    background: color-mix(in srgb, var(--accent-soft) 55%, var(--surface));
  }
  .today h1 {
    display: block;
    margin: 0 0 var(--sp-1);
    font-size: var(--fs-2xl);
  }
  .today p {
    margin: 0;
  }
  .acts {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: var(--sp-2);
  }
  .grid2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-5);
    align-items: stretch;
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
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .card-head .ico {
    display: grid;
    color: var(--text-muted);
  }
  .card-head :global(.muted) {
    color: var(--text-muted);
  }
  .link {
    position: relative;
    transition:
      box-shadow var(--dur-fast) var(--ease-standard),
      transform var(--dur-fast) var(--ease-standard);
  }
  .link:hover,
  .link:focus-within {
    box-shadow: var(--elev-2);
  }
  @media (prefers-reduced-motion: no-preference) {
    .link:hover {
      transform: translateY(-2px);
    }
  }
  .latest {
    display: flex;
    flex-direction: column;
  }
  .lrow {
    display: grid;
    grid-template-columns: 170px 1fr;
    gap: var(--sp-4);
    align-items: center;
    padding: var(--sp-3) 0;
  }
  .lrow + .lrow {
    border-top: 1px solid var(--border);
  }
  .strip {
    min-width: 0;
  }
  .metric {
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }
  .label {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    margin: 0;
    font-family: var(--font-sans);
    font-weight: var(--fw-semibold);
    color: var(--text-muted);
    font-size: var(--fs-sm);
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }
  .top {
    display: flex;
    align-items: baseline;
    gap: var(--sp-2);
    flex-wrap: wrap;
  }
  .val {
    font-family: var(--font-display);
    font-size: var(--fs-3xl);
    font-weight: var(--fw-semibold);
    line-height: 1;
    letter-spacing: -0.03em;
  }
  .unit {
    font-size: var(--fs-lg);
    color: var(--text-muted);
    font-weight: var(--fw-medium);
  }
  .pillval {
    display: inline-flex;
    align-items: center;
    height: 26px;
    padding: 0 var(--sp-2);
    border-radius: var(--r-sm);
    background: var(--surface-2);
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
  }
  .miss {
    margin: 0;
    font-weight: var(--fw-semibold);
  }
  .legend {
    display: flex;
    gap: var(--sp-4);
    flex-wrap: wrap;
    align-items: center;
    margin-top: auto;
    padding-top: var(--sp-4);
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .legend > span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .mk {
    display: inline-block;
    flex: none;
  }
  .mk.f {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--female);
  }
  .mk.m {
    width: 0;
    height: 0;
    border-left: 6px solid transparent;
    border-right: 6px solid transparent;
    border-bottom: 10px solid var(--male);
  }
  .mk.you {
    width: 10px;
    height: 10px;
    background: var(--you);
    transform: rotate(45deg);
    box-shadow:
      0 0 0 2px var(--you-ring),
      0 0 0 5px var(--you-halo);
  }
  /* The whole card opens the session: the button's pseudo-element covers the card. */
  .open {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    min-height: var(--touch);
    padding: 0;
    border: 0;
    background: none;
    font: inherit;
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    color: var(--accent-link, var(--accent));
    cursor: pointer;
  }
  .open::after,
  .stretch::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: var(--r-lg);
  }
  .open:focus-visible,
  .stretch:focus-visible {
    outline: none;
  }
  .open:focus-visible::after,
  .stretch:focus-visible::after {
    outline: 3px solid var(--focus-ring);
    outline-offset: 2px;
  }
  .stretch {
    position: static;
  }
  .col {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  .trend {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
  }
  .trend b {
    display: block;
  }
  .ic {
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: var(--r-md);
    flex: none;
  }
  .ic.up {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .ic.flat {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .sp {
    width: 140px;
    flex: none;
  }
  .coming {
    padding: var(--sp-4) var(--sp-5);
  }
  .filelink {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--sp-2);
    min-height: var(--touch);
    padding: 0 var(--sp-3);
    border-radius: var(--r-md);
    color: var(--accent-link, var(--accent));
    font-weight: var(--fw-semibold);
    cursor: pointer;
    transition: background-color var(--dur-instant) var(--ease-standard);
  }
  .filelink:hover {
    background: var(--accent-soft);
  }
  .filelink:focus-within {
    outline: 3px solid var(--focus-ring);
    outline-offset: 2px;
  }

  @media (max-width: 899px) {
    .grid2,
    .steps,
    .later-row {
      grid-template-columns: 1fr;
    }
    .hero {
      grid-template-columns: 1fr;
      padding: var(--sp-6);
      text-align: center;
    }
    .lead {
      margin-inline: auto;
    }
    .ctas,
    .trust {
      justify-content: center;
    }
    .art {
      order: -1;
    }
    .preview {
      display: none;
    }
    .badge-art {
      display: block;
    }
  }
  @media (max-width: 639px) {
    .hero h1 {
      font-size: var(--fs-2xl);
    }
    .lead {
      font-size: var(--fs-md);
    }
    .hero {
      padding: var(--sp-6) var(--sp-4);
    }
    .lrow {
      grid-template-columns: 1fr;
      gap: var(--sp-1);
    }
    .today {
      flex-direction: column;
      align-items: stretch;
      padding: var(--sp-5);
    }
    .sp {
      width: 84px;
    }
  }
</style>
