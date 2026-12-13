<script lang="ts">
  // Live input level: a track with three zones (too quiet, good, too loud), a bar that eases toward the level (quick
  // up, slow down, like a studio meter) and a held peak tick. `level` is the position 0 to 1 (lib/level.ts meterPos).
  // The bar colour follows the verdict (muted, green, amber), never colour alone: the words are next to it. Role meter
  // for assistive technology; the value is rounded to 5% so it is not chatty. Under reduced motion the bar fades.
  import { ZONE_GOOD_FROM, ZONE_LOUD_FROM, type Zone } from '../lib/level';
  let {
    level,
    zone = 'good',
    label = 'Input level',
    thin = false,
  }: { level: number; zone?: Zone; label?: string; thin?: boolean } = $props();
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
  class:thin
  role="meter"
  aria-label={label}
  aria-valuemin="0"
  aria-valuemax="1"
  aria-valuenow={Math.round(v * 20) / 20}
  style:--good="{ZONE_GOOD_FROM * 100}%"
  style:--loud="{ZONE_LOUD_FROM * 100}%"
>
  <div class="lvl {zone}" style:width="{v * 100}%"></div>
  <div class="peak" style:left="{peak * 100}%"></div>
</div>

<style>
  .meter {
    position: relative;
    height: 16px;
    border-radius: var(--r-full);
    background: linear-gradient(
      to right,
      var(--surface-2) 0 var(--good),
      var(--ok-soft) var(--good) var(--loud),
      var(--warn-soft) var(--loud)
    );
    overflow: hidden;
  }
  .meter.thin {
    height: 10px;
  }
  .lvl {
    position: absolute;
    left: 0;
    top: 3px;
    bottom: 3px;
    border-radius: var(--r-full);
    background: var(--ok);
    transition:
      width var(--dur-fast) var(--ease-linear),
      background-color var(--dur-fast) var(--ease-standard);
  }
  .thin .lvl {
    top: 2px;
    bottom: 2px;
  }
  .lvl.quiet,
  .lvl.bit-quiet {
    background: var(--text-muted);
  }
  .lvl.loud,
  .lvl.bit-loud {
    background: var(--warn);
  }
  .peak {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 3px;
    margin-left: -3px;
    background: var(--text);
    transition: left var(--dur-slow) var(--ease-standard);
  }
</style>
