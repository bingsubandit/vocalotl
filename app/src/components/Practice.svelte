<script lang="ts">
  // Placeholder for the coming practice features; the destination exists now so the navigation never changes when it ships.
  import Dumbbell from '@lucide/svelte/icons/dumbbell';
  import IconBadge from '../design/IconBadge.svelte';
  import Badge from '../design/Badge.svelte';
</script>

<section class="soon" data-testid="practice">
  <IconBadge icon={Dumbbell} name="dumbbell" size={96} />
  <h1>Practice</h1>
  <Badge kind="accent">Soon</Badge>
  <p class="muted">
    Guided exercises will live here. For now, record to see where your voice
    sits.
  </p>
</section>

<style>
  .soon {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--sp-3);
    padding: var(--sp-12) 0;
    text-align: center;
  }
  h1 {
    margin: var(--sp-2) 0 0;
  }
  p {
    margin: 0;
  }
</style>
