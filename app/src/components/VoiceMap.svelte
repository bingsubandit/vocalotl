<script lang="ts">
  import {
    groupPoints,
    makeScales,
    markerPath,
    SIZE,
    type MapUser,
  } from '../lib/mapgeom';
  import type { Reference } from '../lib/reference';

  let { reference, user }: { reference: Reference; user?: MapUser } = $props();
  const sc = $derived(makeScales(reference, user));
  const xTicks = $derived(
    [70, 100, 150, 200, 300, 400].filter(
      (t) => t >= sc.x.domain()[0] && t <= sc.x.domain()[1],
    ),
  );
  const yTicks = $derived(sc.y.ticks(6));
  const groups = $derived(
    [
      {
        label: 'F',
        shape: 'circle' as const,
        name: 'Circles: reference speakers labelled F in their corpus',
      },
      {
        label: 'M',
        shape: 'triangle' as const,
        name: 'Triangles: reference speakers labelled M in their corpus',
      },
    ].map((g) => ({
      ...g,
      d: markerPath(groupPoints(reference, g.label, sc.x, sc.y), g.shape),
    })),
  );
</script>

<figure class="map">
  <svg
    viewBox="0 0 {SIZE.w} {SIZE.h}"
    role="img"
    aria-labelledby="map-title map-desc"
  >
    <title id="map-title">Pitch and resonance map</title>
    <desc id="map-desc">
      Each shape is one reference speaker. Horizontal: typical pitch in hertz.
      Vertical: resonance scale, where higher means higher vowel resonances.
      {
        user
          ? `Your point is at ${user.f0.toFixed(0)} hertz, scale ${user.scale.toFixed(2)}.`
          : ''
      }
    </desc>
    {#each yTicks as t (t)}
      <line
        x1={SIZE.l}
        x2={SIZE.w - SIZE.r}
        y1={sc.y(t)}
        y2={sc.y(t)}
        class="grid"
      />
      <text
        x={SIZE.l - 8}
        y={sc.y(t)}
        class="tick"
        text-anchor="end"
        dominant-baseline="middle"
        >{t.toFixed(2)}</text
      >
    {/each}
    {#each xTicks as t (t)}
      <line
        x1={sc.x(t)}
        x2={sc.x(t)}
        y1={SIZE.t}
        y2={SIZE.h - SIZE.b}
        class="grid"
      />
      <text
        x={sc.x(t)}
        y={SIZE.h - SIZE.b + 18}
        class="tick"
        text-anchor="middle"
        >{t}</text
      >
    {/each}
    <text
      x={(SIZE.l + SIZE.w - SIZE.r) / 2}
      y={SIZE.h - 8}
      class="axis"
      text-anchor="middle"
    >
      Typical pitch (Hz, log scale)
    </text>
    <text
      transform="translate(16 {(SIZE.t + SIZE.h - SIZE.b) / 2}) rotate(-90)"
      class="axis"
      text-anchor="middle"
    >
      Resonance scale
    </text>
    {#each groups as g (g.label)}
      <path d={g.d} class="ref {g.shape}" />
    {/each}
    {#if user}
      <line
        x1={sc.x(user.f0)}
        x2={sc.x(user.f0)}
        y1={sc.y(user.ci[0])}
        y2={sc.y(user.ci[1])}
        class="ci"
      />
      <line
        x1={sc.x(user.f0) - 8}
        x2={sc.x(user.f0) + 8}
        y1={sc.y(user.ci[0])}
        y2={sc.y(user.ci[0])}
        class="ci"
      />
      <line
        x1={sc.x(user.f0) - 8}
        x2={sc.x(user.f0) + 8}
        y1={sc.y(user.ci[1])}
        y2={sc.y(user.ci[1])}
        class="ci"
      />
      <path
        d="M{sc.x(user.f0)} {sc.y(user.scale) - 11}l11 11l-11 11l-11 -11z"
        class="you"
      />
      <text x={sc.x(user.f0) + 16} y={sc.y(user.scale) - 10} class="youlabel"
        >You</text
      >
    {/if}
  </svg>
  <figcaption class="small muted">
    {reference.n} reference speakers from the open corpora (LibriSpeech, VCTK):
    <span aria-hidden="true">●</span> circles are labelled female and
    <span aria-hidden="true">▲</span> triangles male in the corpus metadata,
    which may not match how each person describes themselves.
    <span aria-hidden="true">◆</span> The large diamond is you; its vertical bar
    is the 95% range of your resonance scale.
  </figcaption>
</figure>

<style>
  .map {
    margin: 0;
  }
  svg {
    width: 100%;
    height: auto;
    max-width: 40rem;
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius-md);
  }
  .grid {
    stroke: var(--border-soft);
    stroke-width: 1;
  }
  .tick,
  .axis {
    fill: var(--text-muted);
    font-size: 12px;
  }
  .axis {
    font-size: 13px;
  }
  .ref {
    fill: none;
    stroke: var(--ref-dot);
    stroke-width: 1;
    opacity: 0.55;
  }
  .ref.circle {
    fill: var(--ref-dot);
    fill-opacity: 0.18;
  }
  .you {
    fill: var(--accent);
    stroke: var(--text);
    stroke-width: 2;
  }
  .ci {
    stroke: var(--text);
    stroke-width: 3;
  }
  .youlabel {
    fill: var(--text);
    font-weight: 700;
    font-size: 14px;
  }
</style>
