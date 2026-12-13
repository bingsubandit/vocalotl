<script lang="ts">
  // An icon in a tinted circle: the visual for onboarding, loading and empty states (no drawn illustrations: owner
  // rule, docs/design/design-system.md). Decorative (aria-hidden): the text next to it carries the meaning. `pulse`
  // breathes the ring while something is working; under prefers-reduced-motion it is off (base.css).
  import type { Component } from 'svelte';
  let {
    icon: Icon,
    name,
    size = 96,
    pulse = false,
  }: {
    icon: Component<{ size?: number; 'aria-hidden'?: boolean | 'true' }>;
    name: string;
    size?: number;
    pulse?: boolean;
  } = $props();
</script>

<span
  class="badge"
  class:pulse
  data-icon={name}
  aria-hidden="true"
  style:width="{size}px"
  style:height="{size}px"
>
  <Icon size={Math.round(size * 0.44)} aria-hidden="true" />
</span>

<style>
  .badge {
    display: inline-grid;
    place-items: center;
    flex: none;
    border-radius: 50%;
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .pulse {
    animation: breathe 1.6s var(--ease-standard) infinite;
  }
  @keyframes breathe {
    0%,
    100% {
      box-shadow: 0 0 0 0
        color-mix(in srgb, var(--accent-soft) 60%, transparent);
    }
    50% {
      box-shadow: 0 0 0 10px
        color-mix(in srgb, var(--accent-soft) 60%, transparent);
    }
  }
</style>
