<script lang="ts">
  // Switch (design system: 44 x 26 track, 20 px thumb; on = accent). Always with a visible label, which names it.
  import { Switch } from 'bits-ui';
  let {
    checked = $bindable(false),
    label,
    labelledby,
    ...rest
  }: {
    checked?: boolean;
    /** Visible label, shown beside the switch. */
    label?: string;
    /** Instead of `label`: the id of a heading elsewhere that names this switch. */
    labelledby?: string;
    [k: string]: unknown;
  } = $props();
  const uid = $props.id();
</script>

<span class="swrow">
  <Switch.Root
    bind:checked
    class="switch"
    aria-labelledby={labelledby ?? `${uid}-l`}
    {...rest}
  >
    <Switch.Thumb class="thumb" />
  </Switch.Root>
  {#if label}
    <span id="{uid}-l" class="swlabel">{label}</span>
  {/if}
</span>

<style>
  .swrow {
    display: inline-flex;
    align-items: center;
    gap: var(--sp-2);
    font-size: var(--fs-sm);
  }
  .swlabel {
    cursor: default;
  }
  :global(.switch) {
    position: relative;
    flex: none;
    width: 44px;
    height: 26px;
    padding: 0;
    border: 0;
    border-radius: var(--r-full);
    background: var(--border-strong);
    cursor: pointer;
    transition: background-color var(--dur-base) var(--ease-standard);
  }
  :global(.switch[data-disabled]) {
    opacity: 0.45;
    cursor: not-allowed;
  }
  :global(.switch[data-state="checked"]) {
    background: var(--accent);
  }
  :global(.switch .thumb) {
    position: absolute;
    top: 3px;
    left: 3px;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: #fff;
    box-shadow: var(--elev-1);
    transition: transform var(--dur-base) var(--ease-standard);
  }
  :global(.switch .thumb[data-state="checked"]) {
    transform: translateX(18px);
  }
  /* the touch target is 44 px tall without growing the track */
  :global(.switch)::before {
    content: "";
    position: absolute;
    inset: -9px 0;
  }
</style>
