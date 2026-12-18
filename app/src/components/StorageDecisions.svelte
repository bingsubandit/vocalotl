<script lang="ts">
  // The three storage decisions (design: docs/design/mockups/first-use.html, `assets/storage.js` decisions()): Keep
  // recordings, Keep progress, Where to store. One card and one heading each, always in this order; the place applies to
  // both kinds of data and is dimmed while both switches are off. A cloud destination is one more row under "Cloud
  // storage" (the group is absent when the build has none). Shared by "Before you record" and, later, Settings.
  import { RadioGroup } from 'bits-ui';
  import HardDrive from '@lucide/svelte/icons/hard-drive';
  import Cloud from '@lucide/svelte/icons/cloud';
  import Switch from '../design/Switch.svelte';
  import Button from '../design/Button.svelte';
  import Badge from '../design/Badge.svelte';
  import type { StorageDestination } from '../lib/destination';
  import { isFramed } from '../lib/framed';

  let {
    keepRecordings = $bindable(false),
    keepProgress = $bindable(true),
    destinationId = $bindable('browser'),
    destinations,
    idPrefix = 'dec',
    compact = false,
  }: {
    keepRecordings?: boolean;
    keepProgress?: boolean;
    destinationId?: string;
    destinations: StorageDestination[];
    idPrefix?: string;
    /** Settings: the switch names speak for themselves; the one-line explanations, the "Cloud storage" label and the sign-in note stay on the first-use screen. */
    compact?: boolean;
  } = $props();

  const none = $derived(!keepRecordings && !keepProgress);
  const local = $derived(destinations.filter((d) => d.kind === 'local'));
  const cloud = $derived(destinations.filter((d) => d.kind === 'cloud'));
  const BLURB: Record<string, string> = {
    browser: 'Anyone who uses this browser can play them.',
    drive:
      'Anyone with access to your Google account can play these recordings.',
  };
  // A cloud row can be chosen before signing in (data then stays on this device until sign-in, then uploads); its own
  // button signs in (docs/design/mockups/first-use.html?c=drive).
  const framed = isFramed();
  const signedIn = (d: StorageDestination) =>
    ['connected', 'offline'].includes(d.status().state);
  let signErr = $state('');
  let signing = $state(false);
  async function signIn(d: StorageDestination) {
    signErr = '';
    signing = true;
    try {
      await d.connect();
    } catch (e) {
      signErr = e instanceof Error ? e.message : 'Could not sign in.';
    } finally {
      signing = false;
    }
  }
</script>

<section class="card dec" aria-labelledby="{idPrefix}-rec">
  <div class="decrow">
    <div class="t">
      <h2 id="{idPrefix}-rec">Keep recordings</h2>
      {#if !compact}<p>Save your recordings to play them later.</p>{/if}
    </div>
    <Switch bind:checked={keepRecordings} labelledby="{idPrefix}-rec" />
  </div>
</section>

<section class="card dec" aria-labelledby="{idPrefix}-prog">
  <div class="decrow">
    <div class="t">
      <h2 id="{idPrefix}-prog">Keep progress</h2>
      {#if !compact}<p>Save your results to track changes over time.</p>{/if}
    </div>
    <Switch bind:checked={keepProgress} labelledby="{idPrefix}-prog" />
  </div>
</section>

<section
  class="card dec"
  class:off={none}
  aria-labelledby="{idPrefix}-where"
  data-testid="where-card"
>
  <h2 id="{idPrefix}-where">Where to store</h2>
  {#if none}
    <p id="{idPrefix}-why">Turn on Keep recordings or Keep progress first.</p>
  {/if}
  <RadioGroup.Root
    bind:value={destinationId}
    disabled={none}
    class="choices"
    aria-labelledby="{idPrefix}-where"
    aria-describedby={none ? `${idPrefix}-why` : undefined}
  >
    {#each local as d (d.id)}
      <div class="cbox" class:sel={destinationId === d.id}>
        <RadioGroup.Item value={d.id} class="choice">
          <span class="rd" aria-hidden="true"></span>
          <span class="body">
            <b><HardDrive size={18} aria-hidden="true" />{d.displayName}</b>
            {#if !compact}<span class="d">{BLURB[d.id] ?? ''}</span>{/if}
          </span>
        </RadioGroup.Item>
      </div>
    {/each}
    {#if cloud.length}
      {#if !compact}<div class="grouplabel">Cloud storage</div>{/if}
      {#each cloud as d (d.id)}
        <div class="cbox" class:sel={destinationId === d.id}>
          <RadioGroup.Item value={d.id} class="choice" disabled={none}>
            <span class="rd" aria-hidden="true"></span>
            <span class="body">
              <b><Cloud size={18} aria-hidden="true" />{d.displayName}</b>
              {#if !compact}<span class="d">{BLURB[d.id] ?? ''}</span>{/if}
            </span>
          </RadioGroup.Item>
          {#if d.needsConnection}
            <div class="extra">
              {#if signedIn(d)}
                <!-- Settings (compact): the Drive group right below says it; the badge would repeat it. -->
                {#if !compact}<Badge kind="ok">Signed in</Badge>{/if}
              {:else}
                <Button
                  variant={destinationId === d.id && !none
                    ? 'primary'
                    : 'secondary'}
                  disabled={none || framed || signing}
                  onclick={() => signIn(d)}
                  aria-label="Sign in with Google"
                  data-testid="sign-in-{d.id}">{compact ? 'Sign in' : 'Sign in with Google'}</Button
                >
                {#if destinationId === d.id && !none && !compact}
                  <span class="d"
                    >Recordings stay on this device until you sign in.</span
                  >
                {/if}
                {#if framed}
                  <span class="d" role="alert"
                    >Open Vocalotl in its own tab to sign in.</span
                  >
                {/if}
                {#if signErr}
                  <span class="d err" role="alert" data-testid="sign-in-error"
                    >{signErr}</span
                  >
                {/if}
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    {/if}
  </RadioGroup.Root>
</section>

<style>
  .dec {
    display: flex;
    flex-direction: column;
    gap: var(--sp-3);
    padding: var(--sp-5);
  }
  .dec:hover {
    transform: none;
    box-shadow: var(--elev-1);
  }
  .dec h2 {
    margin: 0;
    font-size: var(--fs-lg);
  }
  .dec p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--fs-sm);
  }
  .decrow {
    display: flex;
    gap: var(--sp-4);
    align-items: center;
  }
  .t {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
  }
  :global(.dec .choices) {
    display: grid;
    grid-template-columns: 1fr;
    gap: var(--sp-3);
    margin: 0;
  }
  .grouplabel {
    font-size: var(--fs-sm);
    font-weight: var(--fw-semibold);
    color: var(--text-muted);
    padding-top: var(--sp-1);
  }
  .cbox {
    border: 1.5px solid var(--border-strong);
    border-radius: var(--r-md);
    background: var(--surface);
  }
  .cbox.sel {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .dec.off .cbox {
    background: var(--surface-2);
    border-style: dashed;
  }
  .dec.off .cbox,
  .dec.off .cbox :global(.choice) {
    color: var(--text-muted);
  }
  :global(.dec .choice) {
    display: flex;
    gap: var(--sp-3);
    align-items: flex-start;
    width: 100%;
    min-height: var(--touch);
    padding: var(--sp-3) var(--sp-4);
    border: 0;
    background: transparent;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  :global(.dec .choice[data-disabled]) {
    cursor: not-allowed;
  }
  .rd {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    border: 2px solid var(--border-strong);
    flex: none;
    margin-top: 2px;
    display: grid;
    place-items: center;
    background: var(--surface);
  }
  :global(.choice[data-state="checked"]) .rd {
    border-color: var(--accent);
  }
  :global(.choice[data-state="checked"]) .rd::after {
    content: "";
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--accent);
  }
  .body {
    display: flex;
    flex-direction: column;
  }
  .body b {
    display: flex;
    align-items: center;
    gap: var(--sp-2);
    font-weight: var(--fw-semibold);
  }
  .d {
    font-size: var(--fs-sm);
    color: var(--text-muted);
  }
  .err {
    color: var(--danger);
  }
  .extra {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--sp-2);
    padding: 0 var(--sp-4) var(--sp-3) calc(var(--sp-4) + 32px);
  }
</style>
