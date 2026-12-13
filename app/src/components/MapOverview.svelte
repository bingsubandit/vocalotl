<script lang="ts">
  // The overview inset: the whole map in 96 x 62 px (every shown voice as a faint dot, you as a diamond) with a frame
  // around the part the plot shows. Decoration for sighted users; the plot itself carries the readout.
  import {
    makeScales,
    markerD,
    type MapPast,
    type MapUser,
  } from '../lib/mapgeom';
  import type { Reference } from '../lib/reference';

  let {
    reference,
    mask,
    user,
    past = [],
    viewport,
  }: {
    reference: Reference;
    mask: boolean[];
    user?: MapUser;
    past?: MapPast[];
    viewport: { x0: number; y0: number; x1: number; y1: number };
  } = $props();
  const W = 96;
  const H = 62;
  const PAD = 4;
  const box = { w: W, h: H, l: PAD, r: PAD, t: PAD, b: PAD };
  const sc = $derived(makeScales(reference, user, box, past));
  const paths = $derived.by(() => {
    const out = { F: '', M: '' };
    for (let i = 0; i < reference.n; i++) {
      if (!mask[i]) continue;
      const g = reference.label[i] === 'F' ? 'F' : 'M';
      out[g] += markerD(
        'dot',
        sc.x(reference.f0[i]),
        sc.y(reference.scale[i]),
        1,
      );
    }
    return out;
  });
  const frame = $derived.by(() => {
    const pw = W - 2 * PAD;
    const ph = H - 2 * PAD;
    const c = (v: number) => Math.min(1, Math.max(0, v));
    const x0 = PAD + c(viewport.x0) * pw;
    const x1 = PAD + c(viewport.x1) * pw;
    const y0 = PAD + c(viewport.y0) * ph;
    const y1 = PAD + c(viewport.y1) * ph;
    return { x: x0, y: y0, w: Math.max(3, x1 - x0), h: Math.max(3, y1 - y0) };
  });
</script>

<svg
  class="overview"
  width={W}
  height={H}
  viewBox="0 0 {W} {H}"
  aria-hidden="true"
>
  <path
    d={paths.F}
    stroke="var(--female)"
    stroke-width="2"
    stroke-linecap="round"
    opacity="0.4"
  />
  <path
    d={paths.M}
    stroke="var(--male)"
    stroke-width="2"
    stroke-linecap="round"
    opacity="0.4"
  />
  {#if user}
    {@const x = sc.x(user.f0)}
    {@const y = sc.y(user.scale)}
    <path
      d="M{x} {y - 4}l4 4l-4 4l-4 -4z"
      fill="var(--text)"
      stroke="var(--surface)"
    />
  {/if}
  <rect
    class="vp"
    x={frame.x}
    y={frame.y}
    width={frame.w}
    height={frame.h}
    rx="3"
  />
</svg>

<style>
  .overview {
    flex: none;
    border-radius: var(--r-sm);
    background: var(--surface-2);
  }
  .vp {
    fill: rgb(127 127 127 / 0.08);
    stroke: var(--text);
    stroke-width: 2;
  }
</style>
