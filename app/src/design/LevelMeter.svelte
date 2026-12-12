<script lang="ts">
  // Live input level: a bar that eases toward the level (quick up, slow down, like a studio meter) and holds a
  // peak tick. `level` is 0 to 1. Role meter for assistive technology; the text value is rounded to 5% so it
  // is not chatty. Under reduced motion the bar jumps (base.css sets the transition to a short fade).
  let { level, label = 'Input level' }: { level: number; label?: string } =
    $props();
  const v = $derived(Math.min(1, Math.max(0, level)));
  let peak = $state(0);
  $effect(() => {
    if (v >= peak) {
      peak = v;
      return;
    }
    const t = setTimeout(() => (peak = Math.max(v, peak - 0.1)), 400);
    return () => clearTimeout(t);
  });
</script>

<div
  class="meter"
  role="meter"
  aria-label={label}
  aria-valuemin="0"
  aria-valuemax="1"
  aria-valuenow={Math.round(v * 20) / 20}
>
  <div class="bar" style:transform="scaleX({v})"></div>
  <div class="peak" style:left="{peak * 100}%"></div>
</div>

<style>
  .meter {
    position: relative;
    height: 1rem;
    border-radius: 999px;
    background: var(--surface-2);
    border: 1px solid var(--border-soft);
    overflow: hidden;
  }
  .bar {
    position: absolute;
    inset: 0;
    transform-origin: left;
    background: var(--accent);
    border-radius: 999px;
    transition: transform var(--dur-2) var(--ease);
  }
  .peak {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 3px;
    margin-left: -3px;
    background: var(--text);
    opacity: 0.7;
    transition: left var(--dur-3) var(--ease);
  }
</style>
