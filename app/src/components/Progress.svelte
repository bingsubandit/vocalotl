<script lang="ts">
  import type { Session } from '../lib/storage';
  import History from './History.svelte';
  let { onopen }: { onopen: (s: Session) => void } = $props();
</script>

<h1>Progress</h1>
<History {onopen} />
