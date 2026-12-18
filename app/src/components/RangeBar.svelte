<script lang="ts">
  // Likely range of one cue (the middle 90 % of the model's reference voices) with this recording marked.
  import { posOf } from '../lib/perception';
  let {
    range,
    rangeText,
    value = NaN,
    text = '',
    name,
  }: {
    range: { lo: number; hi: number; min: number; max: number };
    rangeText: [string, string];
    value?: number;
    text?: string;
    name: string;
  } = $props();
  const pct = (v: number) => ((v - range.min) / (range.max - range.min)) * 100;
  const l = $derived(pct(range.lo));
  const h = $derived(pct(range.hi));
  const has = $derived(Number.isFinite(value));
</script>

<div
  class="qrange"
  role="img"
  aria-label="{name}: likely range {rangeText[0]} to {rangeText[1]}.{has ? ` This recording: ${text}.` : ''}"
>
  <span class="rail"></span>
  <span class="span" style="left:{l}%;width:{h - l}%"></span>
  {#if has}<span class="you" style="left:{posOf(range, value)}%"></span>{/if}
  <span class="lbl" style="left:{l}%">{rangeText[0]}</span>
  <span class="lbl r" style="right:{100 - h}%">{rangeText[1]}</span>
</div>

<style>
  .qrange {
    position: relative;
    height: 34px;
    min-width: 0;
  }
  .rail {
    position: absolute;
    left: 0;
    right: 0;
    top: 8px;
    height: 8px;
    border-radius: var(--r-full);
    background: var(--surface-2);
    border: 1px solid var(--border);
  }
  .span {
    position: absolute;
    top: 8px;
    height: 8px;
    border-radius: var(--r-full);
    background: var(--accent-data);
    opacity: 0.55;
  }
  .you {
    position: absolute;
    top: 2px;
    width: 4px;
    height: 20px;
    margin-left: -2px;
    border-radius: 2px;
    background: var(--text);
  }
  .lbl {
    position: absolute;
    top: 22px;
    font-size: var(--fs-xs);
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
</style>
