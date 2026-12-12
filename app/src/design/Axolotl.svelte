<script lang="ts">
  // The vocalotl axolotl: one original line drawing in three poses. A wide rounded head with three feathery frond
  // gills a side, small eyes, a wide smile, stubby legs and a long tail with a fin. Used in onboarding, while loading
  // (the gills pulse) and in empty states; never next to a result judgement (design spec). Decorative (aria-hidden)
  // unless a `label` is given. Under prefers-reduced-motion every animation is off (base.css).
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

  // A frond: a leaf from its base to its tip, `w` wide at the middle, with a centre vein.
  function frond(bx: number, by: number, tx: number, ty: number, w: number) {
    const mx = (bx + tx) / 2;
    const my = (by + ty) / 2;
    const dx = tx - bx;
    const dy = ty - by;
    const len = Math.hypot(dx, dy);
    const nx = (-dy / len) * w;
    const ny = (dx / len) * w;
    return {
      leaf: `M${bx} ${by} Q${mx + nx} ${my + ny} ${tx} ${ty} Q${mx - nx} ${my - ny} ${bx} ${by}Z`,
      vein: `M${bx} ${by} L${mx + (tx - mx) * 0.55} ${my + (ty - my) * 0.55}`,
    };
  }
  // three per side, fanning up and back; the right side mirrors the left around x = 80
  const L = [
    [46, 46, 16, 16],
    [42, 56, 6, 40],
    [45, 66, 12, 66],
  ];
  const fronds = $derived(
    L.flatMap(([bx, by, tx, ty]) => [
      frond(bx, by, tx, ty, 6),
      frond(160 - bx, by, 160 - tx, ty, 6),
    ]),
  );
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
  <!-- tail with a fin, behind the body -->
  <path
    class="body"
    d="M104 88 C124 84 142 76 152 58 C154 80 146 100 124 104 C114 106 108 104 104 102Z"
  />
  <path class="line thin" d="M118 92 C130 88 140 80 146 70" />
  <!-- body -->
  <ellipse class="body" cx="80" cy="88" rx="32" ry="20" />
  <!-- feet -->
  <ellipse class="body" cx="56" cy="107" rx="9" ry="5" />
  <ellipse class="body" cx="104" cy="107" rx="9" ry="5" />
  {#if pose === 'waving'}
    <g class="wave">
      <path
        class="body"
        d="M108 86 C120 82 128 72 126 60 C126 56 122 55 120 58 C118 68 112 74 104 76Z"
      />
    </g>
  {:else}
    <ellipse class="body" cx="112" cy="94" rx="7" ry="5" />
  {/if}
  <ellipse class="body" cx="48" cy="94" rx="7" ry="5" />
  <g transform={pose === 'listening' ? 'rotate(-6 80 60)' : undefined}>
    <g class="gills">
      {#each fronds as f, i (i)}
        <path class="frond" d={f.leaf} />
        <path class="line thin vein" d={f.vein} />
      {/each}
    </g>
    <!-- head -->
    <ellipse class="body" cx="80" cy="58" rx="40" ry="28" />
    <circle class="cheek" cx="52" cy="64" r="5" />
    <circle class="cheek" cx="108" cy="64" r="5" />
    {#if open}
      <circle class="dot" cx="64" cy="53" r="2.8" />
      <circle class="dot" cx="96" cy="53" r="2.8" />
    {:else}
      <path class="line thin" d="M60 54 C63 58 68 58 71 54" />
      <path class="line thin" d="M89 54 C92 58 97 58 100 54" />
    {/if}
    {#if pose === 'listening'}
      <path class="line thin" d="M70 66 C76 71 84 71 90 66" />
    {:else}
      <path class="line thin" d="M62 64 C70 78 90 78 98 64" />
    {/if}
  </g>
  {#if pose === 'listening'}
    <path class="line thin wavy" d="M10 14 C4 20 4 30 10 36" />
    <path class="line thin wavy w2" d="M2 8 C-6 18 -6 32 2 42" />
  {/if}
  {#if pose === 'sleeping'}
    <path class="line thin" d="M116 22 h12 l-12 12 h12" />
    <path class="line thin" d="M134 6 h8 l-8 8 h8" />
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
  .frond {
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
  .frond {
    fill: var(--accent-soft);
    stroke-width: 2.4;
  }
  .vein {
    opacity: 0.6;
  }
  .cheek {
    fill: var(--accent-soft);
  }
  .dot {
    fill: var(--text);
  }
  .wave {
    transform-origin: 108px 86px;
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
    transform-origin: 80px 56px;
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
