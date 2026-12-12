<script lang="ts">
  // The vocalotl axolotl: one original line drawing in three poses. Used in onboarding, while loading (the gills
  // pulse) and in empty states; never next to a result judgement (design spec). Decorative: aria-hidden unless a
  // `label` is given. Under prefers-reduced-motion the pulse is off (base.css turns every animation off).
  let {
    pose = 'waving',
    size = 160,
    pulse = false,
    label,
  }: {
    pose?: 'waving' | 'listening' | 'sleeping';
    size?: number;
    pulse?: boolean;
    label?: string;
  } = $props();
  const open = $derived(pose !== 'sleeping');
</script>

<svg
  class="axo"
  class:pulse
  viewBox="0 0 160 120"
  width={size}
  height={size * 0.75}
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  data-pose={pose}
>
  <!-- tail, behind the body -->
  <path class="line" d="M104 98 C124 100 138 94 148 78 C140 90 128 88 118 88" />
  <path class="line thin" d="M122 96 C132 96 140 90 144 82" />
  <!-- body -->
  <ellipse class="body" cx="80" cy="94" rx="32" ry="17" />
  <!-- legs -->
  <path class="line" d="M58 108 C54 114 60 116 66 112" />
  <path class="line" d="M102 108 C106 114 100 116 94 112" />
  {#if pose === 'waving'}
    <!-- raised arm, waving -->
    <g class="wave">
      <path class="line" d="M108 90 C120 84 124 72 122 62" />
      <path class="line" d="M118 60 l4 -6 l4 6 M122 62 l-2 -8 M122 62 l7 -4" />
    </g>
  {:else}
    <path class="line" d="M108 94 C116 96 118 102 114 106" />
  {/if}
  <path class="line" d="M52 94 C44 96 42 102 46 106" />
  <g transform={pose === 'listening' ? 'rotate(-7 80 62)' : undefined}>
    <!-- gills: three feathers a side -->
    <g class="gills">
      <path class="line" d="M52 50 C40 44 30 40 22 34" />
      <path class="line" d="M49 58 C36 56 24 54 14 52" />
      <path class="line" d="M52 66 C40 68 30 72 22 78" />
      <path class="line" d="M108 50 C120 44 130 40 138 34" />
      <path class="line" d="M111 58 C124 56 136 54 146 52" />
      <path class="line" d="M108 66 C120 68 130 72 138 78" />
      <circle class="tip" cx="22" cy="34" r="3.5" />
      <circle class="tip" cx="14" cy="52" r="3.5" />
      <circle class="tip" cx="22" cy="78" r="3.5" />
      <circle class="tip" cx="138" cy="34" r="3.5" />
      <circle class="tip" cx="146" cy="52" r="3.5" />
      <circle class="tip" cx="138" cy="78" r="3.5" />
    </g>
    <!-- head -->
    <ellipse class="body" cx="80" cy="60" rx="34" ry="26" />
    {#if open}
      <circle class="dot" cx="67" cy="56" r="3.2" />
      <circle class="dot" cx="93" cy="56" r="3.2" />
      <circle class="shine" cx="68" cy="55" r="1" />
      <circle class="shine" cx="94" cy="55" r="1" />
    {:else}
      <path class="line thin" d="M62 57 C65 61 70 61 73 57" />
      <path class="line thin" d="M87 57 C90 61 95 61 98 57" />
    {/if}
    {#if pose === 'listening'}
      <path class="line thin" d="M74 70 C78 72 82 72 86 70" />
    {:else}
      <path class="line thin" d="M71 68 C76 74 84 74 89 68" />
    {/if}
  </g>
  {#if pose === 'listening'}
    <!-- sound waves arriving from the left -->
    <path class="line thin wavy" d="M12 20 C6 26 6 36 12 42" />
    <path class="line thin wavy w2" d="M4 14 C-4 24 -4 40 4 48" />
  {/if}
  {#if pose === 'sleeping'}
    <path class="line thin" d="M112 22 h12 l-12 12 h12" />
    <path class="line thin" d="M130 8 h8 l-8 8 h8" />
  {/if}
</svg>

<style>
  .axo {
    display: block;
    color: var(--accent);
    overflow: visible;
  }
  .line,
  .body,
  .tip {
    stroke: currentColor;
    stroke-width: 3;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .line {
    fill: none;
  }
  .thin {
    stroke-width: 2.2;
  }
  .body {
    fill: var(--surface);
  }
  .tip {
    fill: var(--accent-soft);
    stroke-width: 2.4;
  }
  .dot {
    fill: var(--text);
  }
  .shine {
    fill: var(--surface);
  }
  .wave {
    transform-origin: 108px 90px;
    animation: wave 1.6s var(--ease) infinite;
  }
  .wavy {
    animation: fade 1.6s var(--ease) infinite;
  }
  .w2 {
    animation-delay: 0.3s;
  }
  .pulse .gills {
    animation: gills 1.4s ease-in-out infinite;
    transform-origin: 80px 58px;
  }
  @keyframes wave {
    0%,
    100% {
      transform: rotate(0);
    }
    50% {
      transform: rotate(-12deg);
    }
  }
  @keyframes fade {
    0%,
    100% {
      opacity: 0.25;
    }
    50% {
      opacity: 1;
    }
  }
  @keyframes gills {
    0%,
    100% {
      transform: scale(1);
    }
    50% {
      transform: scale(1.06);
    }
  }
</style>
