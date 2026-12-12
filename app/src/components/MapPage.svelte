<script lang="ts">
  import { onMount } from 'svelte';
  import { listSessions } from '../lib/storage';
  import type { Reference } from '../lib/reference';
  import type { MapUser } from '../lib/mapgeom';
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
  // The map shows you from your latest saved session, if there is one.
  let user = $state<MapUser | undefined>();
  onMount(async () => {
    const latest = (await listSessions())[0];
    if (latest) {
      const c = latest.result.cues;
      user = {
        f0: c.f0MedianHz,
        scale: c.scale,
        f0Ci: c.f0MedianCi,
        ci: c.scaleCi,
      };
    }
  });
</script>

<h1>Map</h1>
<p class="muted">
  Reference voices by pitch and resonance{

    user
      ? ', and you from your latest session'
      : '. Record a session to see where you land'

  }.
</p>
<VoiceMap reference={reference ?? EMPTY} {user} />
