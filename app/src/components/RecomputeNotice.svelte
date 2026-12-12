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
  }: {
    sessions: Session[];
    current?: number;
    run?: (a: Float32Array, rate: number) => Promise<AnalysisResult>;
    ondone: () => void;
  } = $props();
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
      `Recomputed ${r.done} ${r.done === 1 ? 'session' : 'sessions'}.` +
      (r.failed ? ` ${r.failed} could not be recomputed.` : '') +
      (r.skipped
        ? ` ${r.skipped} ${r.skipped === 1 ? 'has' : 'have'} no recording and ${r.skipped === 1 ? 'keeps its' : 'keep their'} old numbers.`
        : '');
    ondone();
  }
</script>

{#if o.recomputable.length || o.stuck.length}
  <div class="notice info stack" data-testid="recompute-notice">
    <p>
      The measuring method has been updated.
      {#if o.recomputable.length}
        {o.recomputable.length}
        {o.recomputable.length === 1 ? 'session was' : 'sessions were'} measured
        with the old method and can be recomputed from
        {o.recomputable.length === 1 ? 'its' : 'their'} saved
        {o.recomputable.length === 1 ? 'recording' : 'recordings'}.
      {/if}
      {#if o.stuck.length}
        {o.stuck.length}
        {o.stuck.length === 1 ? 'has' : 'have'} no saved recording and keep{
        o.stuck.length === 1 ? 's' : ''} the old numbers; the charts show a
        break there.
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
              ? `Recomputing ${done} of ${o.recomputable.length}`
              : 'Recompute all sessions'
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
