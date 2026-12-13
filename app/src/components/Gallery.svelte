<script lang="ts">
  // Component gallery (route #/gallery, not in the navigation): every shared component of design v3 in its states, for
  // review against docs/design/mockups/components.html and for the axe and screenshot checks. No app data.
  import Mic from '@lucide/svelte/icons/mic';
  import Download from '@lucide/svelte/icons/download';
  import Upload from '@lucide/svelte/icons/upload';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Settings from '@lucide/svelte/icons/settings';
  import Plus from '@lucide/svelte/icons/plus';
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
  import AudioLines from '@lucide/svelte/icons/audio-lines';
  import ListFilter from '@lucide/svelte/icons/list-filter';
  import Ear from '@lucide/svelte/icons/ear';
  import ShieldCheck from '@lucide/svelte/icons/shield-check';
  import CircleCheck from '@lucide/svelte/icons/circle-check';
  import Button from '../design/Button.svelte';
  import IconButton from '../design/IconButton.svelte';
  import Chip from '../design/Chip.svelte';
  import Segmented from '../design/Segmented.svelte';
  import Badge from '../design/Badge.svelte';
  import Card from '../design/Card.svelte';
  import Toast from '../design/Toast.svelte';
  import ConfirmDialog from '../design/ConfirmDialog.svelte';
  import Sheet from '../design/Sheet.svelte';
  import Collapsible from '../design/Collapsible.svelte';
  import IconBadge from '../design/IconBadge.svelte';
  import Tooltip from '../design/Tooltip.svelte';
  import LevelMeter from '../design/LevelMeter.svelte';
  import ClipButton from './ClipButton.svelte';
  import type { PlaySource } from '../lib/player.svelte';

  let f = $state(true);
  let m = $state(false);
  let lib = $state(true);
  let vctk = $state(false);
  const RANGES = [
    { id: '1m', label: '1M' },
    { id: '3m', label: '3M' },
    { id: 'all', label: 'All' },
  ];
  let range = $state('3m');
  let sheet = $state(false);
  let dialog = $state(false);
  let toast = $state(false);

  // A static play source: one clip "idle", one "playing at 40%", so the ring states can be seen without audio.
  function fake(playing: boolean): PlaySource {
    return {
      current: playing ? 'x' : '',
      state: playing ? 'playing' : 'idle',
      active: () => playing,
      toggle: () => {},
      position: () => ({ t: 2.2, d: 5.5 }),
      progress: () => 0.4,
    };
  }
</script>

<div class="gal">
  <h1>Components and states</h1>
  <p class="muted">
    Design system v3. Hover, press and focus any control to see its state.
  </p>

  <section>
    <h2>Buttons</h2>
    <div class="rowx">
      <Button variant="primary" icon={Mic}>Record</Button>
      <Button variant="primary" icon={Mic} disabled>Record</Button>
      <Button variant="secondary" icon={Download}>Export</Button>
      <Button variant="tonal" icon={Upload}>Use a file</Button>
      <Button variant="ghost" icon={Upload}>Use a file</Button>
      <Button variant="danger" icon={Trash2}>Delete session</Button>
      <Button variant="primary" size="lg" icon={Mic}>Record</Button>
    </div>
    <div class="rowx">
      <IconButton icon={Settings} label="Settings" />
      <IconButton icon={Plus} label="Zoom in" shortcut="+" boxed />
      <Tooltip text="Pitch is how high or low your voice sounds."
        >What is pitch?</Tooltip
      >
    </div>
  </section>

  <section>
    <h2>Chips, segmented control</h2>
    <div class="rowx">
      <Chip bind:pressed={f} group="female" count={986}>Female</Chip>
      <Chip bind:pressed={m} group="male" count="1,037">Male</Chip>
      <Chip bind:pressed={lib} count="1,918">LibriSpeech</Chip>
      <Chip bind:pressed={vctk} count={105}>VCTK</Chip>
      <Segmented label="Time range" bind:value={range} options={RANGES} />
    </div>
  </section>

  <section>
    <h2>Status, toast, collapsible</h2>
    <div class="rowx">
      <Badge kind="ok">Checks fine</Badge>
      <Badge kind="warn">1 note</Badge>
      <Badge kind="danger">Too noisy</Badge>
      <Badge kind="accent" icon={ShieldCheck}>Stays in this browser</Badge>
      <Badge>Latest</Badge>
      <Button variant="tonal" onclick={() => (toast = true)}
        >Show a toast</Button
      >
    </div>
    <div class="grid2">
      <Collapsible title="How are these measured?" icon={CircleHelp}>
        <p class="muted small">
          Pitch is the median of voiced frames; resonance is a scale from the
          spectrum. Both come with a 95% range.
        </p>
      </Collapsible>
      <LevelMeter level={0.5} />
    </div>
  </section>

  <section>
    <h2>Cards, dialog, sheet</h2>
    <div class="grid2">
      <Card>
        <h3>Card</h3>
        <p class="muted small">Surface, radius 16, elevation 1.</p>
      </Card>
      <Card href="#/progress">
        <h3>Link card</h3>
        <p class="muted small">
          The whole card is one link; it lifts on hover.
        </p>
      </Card>
    </div>
    <div class="rowx">
      <Button variant="secondary" onclick={() => (dialog = true)}
        >Open a dialog</Button
      >
      <Button variant="secondary" onclick={() => (sheet = true)}
        >Open a sheet</Button
      >
    </div>
  </section>

  <section>
    <h2>Play ring, icon badges</h2>
    <div class="rowx">
      <ClipButton clip="x" what="gallery, idle" source={fake(false)} />
      <ClipButton clip="x" what="gallery, playing" source={fake(true)} />
      <IconBadge icon={ChartSpline} name="chart-spline" size={88} />
      <IconBadge icon={AudioLines} name="audio-lines" size={88} pulse />
      <IconBadge icon={ListFilter} name="list-filter" size={88} />
      <IconBadge icon={Ear} name="ear" size={88} />
    </div>
  </section>
</div>

{#if toast}
  <div class="toasts">
    <Toast
      message="Saved to Progress"
      icon={CircleCheck}
      action="View"
      onaction={() => (toast = false)}
      onclose={() => (toast = false)}
    />
  </div>
{/if}

<Sheet bind:open={sheet} title="Selected voice">
  <p class="muted">
    The side panel on wide screens, a bottom sheet on a phone.
  </p>
</Sheet>

<ConfirmDialog
  bind:open={dialog}
  title="Delete this session?"
  body="The result and its recording are removed from this browser. This cannot be undone."
  confirm="Delete session"
  cancel="Keep session"
  onconfirm={() => (dialog = false)}
/>

<style>
  .gal {
    display: flex;
    flex-direction: column;
    gap: var(--sp-8);
  }
  section {
    display: flex;
    flex-direction: column;
    gap: var(--sp-4);
  }
  h1,
  h2,
  h3,
  p {
    margin: 0;
  }
  .rowx {
    display: flex;
    flex-wrap: wrap;
    gap: var(--sp-4);
    align-items: center;
  }
  .grid2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--sp-5);
    align-items: start;
  }
  @media (max-width: 899px) {
    .grid2 {
      grid-template-columns: 1fr;
    }
  }
  .toasts {
    position: fixed;
    left: 50%;
    bottom: calc(var(--tabbar-h) + var(--sp-8));
    transform: translateX(-50%);
    z-index: var(--z-toast);
  }
</style>
