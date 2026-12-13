<script lang="ts">
  import { onMount } from 'svelte';
  import { mapSessionOf } from '../lib/router.svelte';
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
  let focused = $state(false);
  onMount(async () => {
    const all = await listSessions(); // newest first
    // `#/map?session=<id>` focuses the map on that session; otherwise on the latest one
    const wanted = mapSessionOf(location.hash);
    const at = Math.max(
      0,
      all.findIndex((s) => s.id === wanted),
    );
    focused = wanted !== null && all[at]?.id === wanted;
    const latest = all[at];
    if (latest) {
      const c = latest.result.cues;
      user = {
        f0: c.f0MedianHz,
        scale: c.scale,
        f0Ci: c.f0MedianCi,
        ci: c.scaleCi,
      };
      past = all
        .slice(at + 1, at + 31)
        .reverse() // oldest first
        .map((s) => ({
          f0: s.result.cues.f0MedianHz,
          scale: s.result.cues.scale,
          date: s.createdAt,
        }));
    }
  });
</script>

<div>
  <h1>Map</h1>
  <p class="muted">
    Reference voices by pitch and resonance{

      user
        ? `, and you from ${focused ? 'the session you opened' : 'your latest session'}`
        : '. Record a session to see where you land'

    }.
  </p>
  <VoiceMap reference={reference ?? EMPTY} {user} {past} />
</div>
