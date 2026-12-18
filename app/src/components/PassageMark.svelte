<script lang="ts">
  // The mark of a text: its icon in a tinted square (docs/design/mockups/assets/passages.css). The tint is decoration; the
  // name always goes with the mark, or `label` names it for a screen reader when the name is not beside it.
  import { PASSAGE_ICON } from '../lib/passageIcons';
  import { passageInfo, type PassageId } from '../lib/passages';

  let {
    id,
    size = 28,
    plain = false,
    label,
  }: {
    id: PassageId | undefined;
    size?: number;
    /** A plain surface behind the icon: on a tile that already has the accent wash. */
    plain?: boolean;
    label?: string;
  } = $props();
  const info = $derived(passageInfo(id));
  const Icon = $derived(PASSAGE_ICON[info.id]);
</script>

<span
  class="pmark pm-{info.id}"
  class:plain
  style:width="{size}px"
  style:height="{size}px"
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  data-passage={info.id}
><Icon size={Math.round(size * 0.6)} /></span>

<style>
  .pmark {
    display: inline-grid;
    place-items: center;
    flex: none;
    border-radius: var(--r-sm);
  }
  .pm-rainbow {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .pm-wind {
    background: var(--warn-soft);
    color: var(--warn);
  }
  .pm-bakery {
    background: var(--ok-soft);
    color: var(--ok);
  }
  .pm-storm {
    background: var(--surface-3);
    color: var(--text);
  }
  .plain {
    background: var(--surface);
  }
</style>
