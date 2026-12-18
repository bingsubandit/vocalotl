<script lang="ts">
  // Practice (design: docs/design/mockups/practice.html): live pitch and three guided drills. Nothing here is saved to
  // Progress; goal-neutral: every drill works with no goal set.
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import Waves from '@lucide/svelte/icons/waves';
  import MessageCircleQuestionMark from '@lucide/svelte/icons/message-circle-question-mark';
  import Mic from '@lucide/svelte/icons/mic';
  import Info from '@lucide/svelte/icons/info';
  import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal';
  import Equal from '@lucide/svelte/icons/equal';
  import Compass from '@lucide/svelte/icons/compass';
  import IconBadge from '../design/IconBadge.svelte';

  const DRILLS = [
    {
      id: 'pitch',
      icon: AudioLines,
      title: 'Pitch',
      time: '3 minutes',
      text: 'Hold your pitch in a range.',
      chips: [{ t: 'Pitch: Raise, Lower, Keep or Explore', i: SlidersHorizontal }],
    },
    {
      id: 'resonance',
      icon: Waves,
      title: 'Resonance, pitch held steady',
      time: '3 minutes',
      text: 'Same pitch, three voice sizes.',
      chips: [
        { t: 'Pitch: Keep', i: Equal },
        { t: 'Resonance: Explore', i: Compass },
      ],
    },
    {
      id: 'both',
      icon: MessageCircleQuestionMark,
      title: 'Both, in speech',
      time: '3 minutes',
      text: 'Read a sentence in your range.',
      chips: [
        { t: 'Pitch: your choice', i: SlidersHorizontal },
        { t: 'Resonance: your choice', i: SlidersHorizontal },
      ],
    },
  ] as const;
</script>

<section class="stack" data-testid="practice">
  <div class="pagehead">
    <h1>Practice</h1>
  </div>
  <section class="card live" aria-labelledby="lp">
    <IconBadge icon={AudioLines} name="audio-lines" size={72} />
    <div class="grow">
      <h2 id="lp">Live pitch</h2>
      <p class="small muted">Watch your pitch as you speak.</p>
    </div>
    <a class="btn secondary" href="#/practice/live" data-testid="open-live"><Mic size={18} aria-hidden="true" />Open live pitch</a>
  </section>
  <div>
    <h2 class="sub">Guided drills</h2>
    <div class="pcards">
      {#each DRILLS as d (d.id)}
        {@const Ic = d.icon}
        <section class="card pcard" aria-labelledby="d-{d.id}">
          <div class="top">
            <span class="ic"><Ic size={24} aria-hidden="true" /></span>
            <div>
              <h3 id="d-{d.id}">{d.title}</h3>
              <div class="xs muted">About {d.time}</div>
            </div>
          </div>
          <p class="small">{d.text}</p>
          <div class="chips">
            {#each d.chips as c (c.t)}{@const Ci = c.i}<span class="objtag"><Ci size={12} aria-hidden="true" />{c.t}</span>{/each}
          </div>
          <a class="btn secondary" href="#/practice/drill/{d.id}" data-testid="start-{d.id}">Start drill<span class="sr-only">: {d.title}</span></a>
        </section>
      {/each}
    </div>
  </div>
  <div class="note" role="note">
    <Info size={18} aria-hidden="true" />
    <div>
      <b>Not saved to Progress.</b>
      <details>
        <summary>What happens to my voice?</summary>
        <p>Drill recordings stay in memory and are released when you leave.</p>
      </details>
    </div>
  </div>
</section>

<style>
  .pagehead h1 {
    margin: 0;
  }
  .live {
    display: flex;
    align-items: center;
    gap: var(--sp-5);
    flex-wrap: wrap;
  }
  .grow {
    flex: 1;
    min-width: 240px;
  }
  .grow h2 {
    margin: 0;
    font-size: var(--fs-lg);
  }
  .grow p {
    margin: var(--sp-1) 0 0;
    max-width: var(--measure);
  }
  .sub {
    margin: 0 0 var(--sp-3);
    font-size: var(--fs-md);
  }
  .pcards {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: var(--sp-5);
  }
  @media (max-width: 1099px) {
    .pcards {
      grid-template-columns: 1fr;
    }
  }
  .pcard {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
  }
  .top {
    display: flex;
    gap: var(--sp-3);
    align-items: center;
  }
  .ic {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border-radius: var(--r-md);
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
    flex: none;
  }
  .pcard h3 {
    margin: 0;
    font-size: var(--fs-lg);
  }
  .xs {
    font-size: var(--fs-xs);
  }
  .pcard p {
    flex: 1;
    margin: 0;
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-2);
  }
  .objtag {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 28px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-full);
    background: var(--surface-2);
    font-size: var(--fs-sm);
    font-weight: var(--fw-medium);
  }
  .note {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
    padding: var(--sp-4) var(--sp-5);
    border-radius: var(--r-lg);
    background: var(--surface-2);
    font-size: var(--fs-sm);
  }
  .note :global(svg) {
    flex: none;
    margin-top: 2px;
  }
</style>
