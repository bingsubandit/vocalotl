<script lang="ts">
  // "Voices near you" on the result and session pages: the five closest reference speakers with a clip, each with its play
  // ring, group marker, numbers, source and the pitch difference in semitones. Two rows that would show the same numbers get
  // one more digit.
  import { nearestVoices, type Reference } from '../lib/reference';
  import { semitones } from '../lib/progress';
  import { roundRows } from '../lib/rounding';
  import ClipButton from './ClipButton.svelte';
  import { mapHref } from '../lib/router.svelte';
  import Locate from '@lucide/svelte/icons/locate-fixed';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import Users from '@lucide/svelte/icons/users';

  let {
    reference,
    f0,
    scale,
    title,
    sessionId,
  }: {
    reference: Reference;
    f0: number;
    scale: number;
    title: string;
    /** The session these voices are near: the Map opened by "Show on map" keeps it focused. */
    sessionId?: string;
  } = $props();
  // the difference from you, without a plus sign (the mockup); a real minus for lower voices
  const st = (v: number) => {
    const r = Number(v.toFixed(1));
    return `${r < 0 ? '−' : ''}${Math.abs(r).toFixed(1)}`;
  };
  const near = $derived(nearestVoices(reference, f0, scale));
  const rows = $derived.by(() => {
    // rounded as drawn ("188 Hz · 0.98"); a row that would read the same as another gets one more digit
    const r = roundRows(
      near.map((n) => ({
        f0: reference.f0[n.index],
        scale: reference.scale[n.index],
      })),
    );
    return near.map((n, k) => {
      const i = n.index;
      const dur = reference.dur?.[i] ?? 0;
      return {
        i,
        clip: reference.clip?.[i] ?? '',
        f0: r[k].f0,
        scale: r[k].scale,
        female: reference.label[i] === 'F',
        source: [reference.corpus?.[i], dur > 0 ? `${dur.toFixed(1)} s` : '']
          .filter(Boolean)
          .join(' · '),
        st: st(semitones(reference.f0[i], f0)),
      };
    });
  });
</script>

{#if rows.length}
  <section class="card near" aria-labelledby="near-h" data-testid="near-voices">
  <details>
    <summary class="card-head">
      <span class="ico"><Users size={18} aria-hidden="true" /></span>
      <h2 id="near-h">{title}</h2>
      <span class="spacer"></span>
      <span class="xs muted num">{rows.length}</span>
      <span class="chev"><ChevronDown size={20} aria-hidden="true" /></span>
    </summary>
    <ol class="list">
      {#each rows as r (r.i)}
        <li class="li">
          <ClipButton clip={r.clip} what="{r.f0} Hz, resonance {r.scale}" />
          <span class="mk" class:f={r.female} class:m={!r.female}>
            <span class="sr-only">{r.female ? 'Female' : 'Male'}</span>
          </span>
          <div class="txt">
            <div class="main-t num">{r.f0} Hz · {r.scale}</div>
            <div class="sub-t">{r.source}</div>
          </div>
          <span class="delta num">{r.st} st</span>
          <a
            class="iconbtn locate"
            href={mapHref(r.clip, sessionId)}
            aria-label="Show {r.f0} Hz, resonance {r.scale} on the map"
            title="Show on map"
          >
            <Locate size={18} aria-hidden="true" />
          </a>
        </li>
      {/each}
    </ol>
  </details>
  </section>
{/if}

<style>
  .card-head {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    cursor: pointer;
    list-style: none;
    min-height: var(--touch);
  }
  .card-head::-webkit-details-marker {
    display: none;
  }
  .chev {
    display: inline-flex;
    color: var(--text-muted);
    transition: transform var(--dur-base) var(--ease-standard);
  }
  details[open] .chev {
    transform: rotate(180deg);
  }
  .list {
    margin-top: var(--sp-3);
  }
  .card-head h2 {
    margin: 0;
    font-size: var(--fs-md);
    font-weight: var(--fw-semibold);
    font-family: var(--font-display);
  }
  .ico {
    display: grid;
    color: var(--text-muted);
  }
  .spacer {
    flex: 1;
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
  }
  .li {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    min-height: 56px;
    padding: var(--sp-2) var(--sp-3);
    border-radius: var(--r-md);
  }
  .li:hover {
    background: var(--surface-2);
  }
  .li + .li {
    border-top: 1px solid var(--border);
  }
  .txt {
    flex: 1;
    min-width: 0;
  }
  .main-t {
    font-weight: var(--fw-semibold);
  }
  .sub-t {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .delta {
    font-size: var(--fs-xs);
    color: var(--text-muted);
  }
  .locate {
    display: inline-grid;
    place-items: center;
    width: var(--touch);
    height: var(--touch);
    border-radius: var(--r-full);
    color: var(--text-muted);
    text-decoration: none;
  }
  .locate:hover {
    background: var(--surface-2);
    color: var(--text);
  }
  @media (max-width: 639px) {
    .locate {
      display: none;
    }
  }
  .mk {
    display: inline-block;
    flex: none;
  }
  .mk.f {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--female);
  }
  .mk.m {
    width: 0;
    height: 0;
    border-left: 6px solid transparent;
    border-right: 6px solid transparent;
    border-bottom: 10px solid var(--male);
  }
</style>
