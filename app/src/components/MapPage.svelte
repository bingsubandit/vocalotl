<script lang="ts">
  import { onMount } from 'svelte';
  import { mapSessionOf, mapVoiceOf } from '../lib/router.svelte';
  import { listSessions } from '../lib/storage';
  import type { Reference } from '../lib/reference';
  import type { MapPast, MapUser } from '../lib/mapgeom';
  import VoiceMap from './VoiceMap.svelte';
  import { goalState } from '../lib/goalStore.svelte';
  import { startAndLatest } from '../lib/goal';

  let { reference }: { reference: Reference | null } = $props();
  // The map shows you from your latest saved session, and the earlier ones as a faded trail.
  let user = $state<MapUser | undefined>();
  let past = $state<MapPast[]>([]);
  let hasAudio = $state(false);
  // where you started: the goal's start session
  let start = $state<{ f0: number; scale: number } | null>(null);
  // The plot's scales come from the reference voices, you and your trail, so the map is drawn only once all three are
  // read. Before that its domain would be computed from nothing (NaN); a plain loading state stands in.
  let sessionsRead = $state(false);
  const focusVoice = mapVoiceOf(location.hash);
  onMount(async () => {
    let all: Awaited<ReturnType<typeof listSessions>> = [];
    try {
      all = await listSessions(); // newest first
    } catch {
      all = []; // storage unavailable: the map still shows the reference voices
    }
    // `#/map?session=<id>` focuses the map on that session; otherwise on the latest one
    const wanted = mapSessionOf(location.hash);
    const at = Math.max(
      0,
      all.findIndex((s) => s.id === wanted),
    );
    const latest = all[at];
    if (latest) {
      const c = latest.result.cues;
      hasAudio = !!latest.audio;
      user = {
        id: latest.id,
        date: latest.createdAt,
        f0: c.f0MedianHz,
        scale: c.scale,
        f0Ci: c.f0MedianCi,
        ci: c.scaleCi,
      };
      past = all
        .slice(at + 1, at + 31)
        .reverse() // oldest first
        .map((s) => ({
          id: s.id,
          f0: s.result.cues.f0MedianHz,
          scale: s.result.cues.scale,
          date: s.createdAt,
        }));
    }
    if (goalState.goal) {
      const b = startAndLatest(goalState.goal, all).base;
      const c = b?.result.cues;
      if (c && Number.isFinite(c.f0MedianHz) && Number.isFinite(c.scale))
        start = { f0: c.f0MedianHz, scale: c.scale };
    }
    sessionsRead = true;
  });
</script>

{#if reference && sessionsRead}
  <VoiceMap {reference} {user} {past} {hasAudio} {focusVoice} {start} />
{:else}
  <div class="loading" data-testid="map-loading">
    <h1>Map</h1>
    <p class="muted" role="status">Loading the voices…</p>
  </div>
{/if}

<style>
  .loading h1 {
    margin: 0 0 var(--sp-3);
    font-size: var(--fs-2xl);
  }
</style>
