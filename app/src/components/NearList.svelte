<script lang="ts">
  import { nearestVoices, type Reference } from '../lib/reference';
  import ClipButton from './ClipButton.svelte';

  // "Voices near you": the closest reference speakers that have a clip. Rows must be told apart: a dataset badge,
  // the group, the clip length when known, and one more digit when two rows would otherwise show the same numbers.
  let {
    reference,
    f0,
    scale,
  }: { reference: Reference; f0: number; scale: number } = $props();
  const near = $derived(nearestVoices(reference, f0, scale));
  const rows = $derived.by(() => {
    const at = (d: number, e: number) =>
      near.map(
        (n) =>
          `${reference.f0[n.index].toFixed(d)}|${Math.round(reference.scale[n.index] * (e > 2 ? 1000 : 100))}`,
      );
    const coarse = at(0, 2);
    const tie = coarse.some((c, i) => coarse.indexOf(c) !== i);
    const [d, e] = tie ? [1, 3] : [0, 2];
    return near.map((n) => {
      const i = n.index;
      const dur = reference.dur?.[i] ?? 0;
      return {
        i,
        clip: reference.clip?.[i] ?? '',
        f0: reference.f0[i].toFixed(d),
        scale: e > 2 ? `${(reference.scale[i] * 100).toFixed(1)} %` : `${Math.round(reference.scale[i] * 100)} %`,
        group: reference.label[i] === 'F' ? 'Female' : 'Male',
        corpus: reference.corpus?.[i] ?? '',
        dur: dur > 0 ? `${dur.toFixed(1)} s` : '',
      };
    });
  });
</script>

{#if rows.length}
  <section class="card" aria-labelledby="near-h">
    <h3 id="near-h">Voices near you</h3>
    <p class="small muted">
      The five voices closest to yours in pitch and resonance.
    </p>
    <ol class="near">
      {#each rows as r (r.i)}
        <li>
          <ClipButton clip={r.clip} what="{r.f0} Hz, resonance {r.scale}" />
          <span class="num">{r.f0} Hz, resonance {r.scale}</span>
          <span class="meta small muted">
            {r.group}
            {#if r.corpus}
              <span class="badge">{r.corpus}</span>
            {/if}
            {#if r.dur}
              <span>{r.dur}</span>
            {/if}
          </span>
        </li>
      {/each}
    </ol>
  </section>
{/if}

<style>
  h3 {
    margin-top: 0;
  }
  .near {
    list-style: none;
    padding: 0;
    margin: 0;
    display: grid;
    gap: var(--space-2);
  }
  .near li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-3);
  }
  .meta {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .badge {
    padding: 1px var(--space-2);
    border-radius: 999px;
    background: var(--surface-2);
    color: var(--text);
  }
</style>
