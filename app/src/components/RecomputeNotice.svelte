<script lang="ts">
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import Button from '../design/Button.svelte';
  import { METHOD_VERSION } from '../lib/method';
  import { outdated, recomputeAll } from '../lib/recompute';
  import { analyze } from '../lib/client';
  import type { AnalysisResult } from '../lib/analysis';
  import type { Session } from '../lib/storage';

  // Shown only when some sessions were measured with an older method than the app now runs. "Recompute" re-runs the
  // analysis on the stored recordings; sessions without a recording keep their old numbers and the charts mark the break.
  let {
    sessions,
    current = METHOD_VERSION,
    run = analyze,
    ondone,
    variant = 'card',
  }: {
    sessions: Session[];
    current?: number;
    run?: (a: Float32Array, rate: number) => Promise<AnalysisResult>;
    ondone: () => void;
    /** `banner`: the one-line strip on Home (icon, short text, Later, Update). `card`: the longer text on Progress. */
    variant?: 'card' | 'banner';
  } = $props();
  let later = $state(false);
  const o = $derived(outdated(sessions, current));
  let busy = $state(false);
  let done = $state(0);
  let result = $state('');

  async function go() {
    busy = true;
    done = 0;
    const r = await recomputeAll($state.snapshot(sessions) as Session[], run, {
      current,
      onProgress: (d) => (done = d),
    });
    busy = false;
    result =
      `Measured ${r.done} ${r.done === 1 ? 'session' : 'sessions'} again.` +
      (r.failed ? ` ${r.failed} could not be measured again.` : '') +
      (r.skipped
        ? ` ${r.skipped} ${r.skipped === 1 ? 'session has' : 'sessions have'} no recording and ${r.skipped === 1 ? 'keeps its' : 'keep their'} old numbers.`
        : '');
    ondone();
  }
</script>

{#if variant === 'banner'}
  {#if (o.recomputable.length || o.stuck.length) && !later}
    <div class="banner" role="status" data-testid="recompute-notice">
      <span class="ic"><RefreshCw size={20} aria-hidden="true" /></span>
      <p class="txt">
        <b>Measurements are more accurate now.</b>
        <span class="muted">
          {#if o.recomputable.length}
            Measure {o.recomputable.length} older
            {o.recomputable.length === 1 ? 'session' : 'sessions'} again with
            the new version.
          {/if}
          {#if o.stuck.length}
            {o.stuck.length}
            {o.stuck.length === 1 ? 'session has' : 'sessions have'} no saved
            recording, so
            {o.stuck.length === 1 ? 'it keeps its' : 'they keep their'} old
            {o.stuck.length === 1 ? 'number' : 'numbers'}.
          {/if}
        </span>
      </p>
      <div class="acts">
        <Button variant="ghost" onclick={() => (later = true)}>Not now</Button>
        {#if o.recomputable.length}
          <Button
            icon={RefreshCw}
            disabled={busy}
            onclick={go}
            data-testid="recompute"
          >
            {
              busy
                ? `Measuring ${done} of ${o.recomputable.length}`
                : 'Measure again'
            }
          </Button>
        {/if}
      </div>
    </div>
  {/if}
{:else if o.recomputable.length || o.stuck.length}
  <div class="notice info stack" data-testid="recompute-notice">
    <p>
      The app now measures differently.
      {#if o.recomputable.length}
        {o.recomputable.length}
        {o.recomputable.length === 1 ? 'session was' : 'sessions were'} measured
        with the old version. {o.recomputable.length === 1 ? 'It' : 'They'} can
        be measured again from
        {o.recomputable.length === 1 ? 'its' : 'their'} saved
        {o.recomputable.length === 1 ? 'recording' : 'recordings'}.
      {/if}
      {#if o.stuck.length}
        {o.stuck.length}
        {o.stuck.length === 1 ? 'session has' : 'sessions have'} no saved
        recording and keep{o.stuck.length === 1 ? 's' : ''} the old numbers. The
        charts show a break between old and new.
      {/if}
    </p>
    {#if o.recomputable.length}
      <div>
        <Button
          icon={RefreshCw}
          variant="primary"
          disabled={busy}
          onclick={go}
          data-testid="recompute"
        >
          {
            busy
              ? `Measuring ${done} of ${o.recomputable.length}`
              : 'Measure all sessions again'
          }
        </Button>
      </div>
    {/if}
  </div>
{/if}
{#if result}
  <p class="notice info small" role="status" data-testid="recompute-done">
    {result}
  </p>
{/if}

<style>
  .banner {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-3) var(--sp-4);
    border-radius: var(--r-lg);
    background: var(--accent-soft);
    border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent);
  }
  .ic {
    display: grid;
    color: var(--accent-link, var(--accent));
  }
  .txt {
    flex: 1;
    margin: 0;
  }
  .txt .muted {
    font-size: var(--fs-sm);
  }
  .acts {
    display: flex;
    gap: var(--sp-2);
    align-items: center;
  }
  @media (max-width: 639px) {
    .banner {
      flex-wrap: wrap;
    }
    .txt {
      flex-basis: calc(100% - 44px);
    }
    .acts {
      width: 100%;
      justify-content: flex-end;
    }
  }
</style>
