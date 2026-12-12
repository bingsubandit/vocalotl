<script lang="ts">
  import { onMount } from 'svelte';
  import { listSessions } from '../lib/storage';
  import type { Reference } from '../lib/reference';
  import type { MapPast, MapUser } from '../lib/mapgeom';
  import VoiceMap from './VoiceMap.svelte';

  let { reference }: { reference: Reference | null } = $props();
  const EMPTY: Reference = {
    n: 0,
    f0: [],
    scale: [],
    lo: [],
    hi: [],
    label: [],
    corpus: [],
  };
  // The map shows you from your latest saved session, and the earlier ones as a faded trail.
  let user = $state<MapUser | undefined>();
  let past = $state<MapPast[]>([]);
  onMount(async () => {
    const all = await listSessions(); // newest first
    const latest = all[0];
    if (latest) {
      const c = latest.result.cues;
      user = {
        f0: c.f0MedianHz,
        scale: c.scale,
        f0Ci: c.f0MedianCi,
        ci: c.scaleCi,
      };
      past = all
        .slice(1, 31)
        .reverse() // oldest first
        .map((s) => ({
          f0: s.result.cues.f0MedianHz,
          scale: s.result.cues.scale,
          date: s.createdAt,
        }));
    }
  });
</script>

<div class="wide">
  <h1>Map</h1>
  <p class="muted">
    Reference voices by pitch and resonance{

      user
        ? ', and you from your latest session'
        : '. Record a session to see where you land'

    }.
  </p>
  <VoiceMap reference={reference ?? EMPTY} {user} {past} />
</div>

<style>
  /* The map wants more than the 46rem text column: room for the plot and the selection panel. */
  .wide {
    margin-inline: calc(50% - min(35rem, 50vw - 1.5rem));
  }
  @media (max-width: 719px) {
    .wide {
      margin-inline: 0;
    }
  }
</style>
