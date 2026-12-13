<script lang="ts">
  // The app navigation (design system, section 6): a sidebar (>= 1024 px, labels, Record pill), an 88 px icon rail
  // (640 to 1023 px, round Record) and, in `compact` mode, a bottom tab bar with a raised centre Record button.
  // Rail and sidebar are one markup; CSS decides. Record is on every screen; it is the only filled primary action
  // outside a page's own content.
  import House from '@lucide/svelte/icons/house';
  import ChartSpline from '@lucide/svelte/icons/chart-spline';
  import MapIcon from '@lucide/svelte/icons/map';
  import Dumbbell from '@lucide/svelte/icons/dumbbell';
  import Mic from '@lucide/svelte/icons/mic';
  import Settings from '@lucide/svelte/icons/settings';
  import Square from '@lucide/svelte/icons/square';
  import { NAV_ROUTES, router, type Route } from '../lib/router.svelte';
  import { justSaved } from '../lib/sessionsStore.svelte';
  import type { Component } from 'svelte';

  let {
    where,
    live = false,
    time = '',
    onrecord,
    onhome,
  }: {
    where: 'side' | 'tabs';
    /** Recording in progress: Record becomes a red Stop with the elapsed time. */
    live?: boolean;
    time?: string;
    onrecord: () => void;
    onhome?: () => void;
  } = $props();
  type Icon = Component<{ size?: number; 'aria-hidden'?: 'true' }>;
  const ICONS: Record<string, Icon> = {
    home: House,
    progress: ChartSpline,
    map: MapIcon,
    practice: Dumbbell,
  };
  const recLabel = $derived(live ? `Stop recording, ${time}` : 'Record');
  // A session's page belongs to Progress; the result right after a recording belongs to Home.
  const section = $derived<Route>(
    router.route !== 'session'
      ? router.route
      : justSaved.id === router.id
        ? 'home'
        : 'progress',
  );
  const current = (id: Route) => (section === id ? 'page' : undefined);
</script>

{#if where === 'side'}
  <nav class="sidebar" aria-label="Main">
    <button
      type="button"
      class="brand"
      onclick={onhome}
      aria-label="vocalotl, back to start"
    >
      vocalotl
    </button>
    <button
      type="button"
      class="btn-record"
      class:live
      aria-label={recLabel}
      onclick={onrecord}
      data-testid="nav-record"
    >
      {#if live}
        <Square size={18} aria-hidden="true" />
      {:else}
        <Mic size={20} aria-hidden="true" />
      {/if}
      <span class="lbl">{live ? `Stop · ${time}` : 'Record'}</span>
    </button>
    <ul>
      {#each NAV_ROUTES as r (r.id)}
        {@const Ic = ICONS[r.id]}
        <li>
          <a
            class="navlink"
            href={r.hash}
            aria-current={current(r.id)}
            data-testid="nav-{r.id}"
          >
            <Ic size={22} aria-hidden="true" />
            <span class="lbl-wide">{r.label}</span>
            {#if r.id === 'practice'}
              <span class="soon">Soon</span>
            {/if}
          </a>
        </li>
      {/each}
    </ul>
    <div class="foot">
      <a
        class="navlink"
        href="#/settings"
        aria-current={current('settings')}
        data-testid="nav-settings"
      >
        <Settings size={22} aria-hidden="true" />
        <span class="lbl-wide">Settings</span>
      </a>
    </div>
  </nav>
{:else}
  <nav class="tabbar" aria-label="Main (mobile)">
    {#each NAV_ROUTES.slice(0, 2) as r (r.id)}
      {@const Ic = ICONS[r.id]}
      <a
        class="tab"
        href={r.hash}
        aria-current={current(r.id)}
        data-testid="nav-{r.id}"
      >
        <span class="pill"><Ic size={22} aria-hidden="true" /></span>{r.label}
      </a>
    {/each}
    <button
      type="button"
      class="tab rec"
      aria-label={recLabel}
      onclick={onrecord}
      data-testid="nav-record"
    >
      <span class="fab" class:live>
        {#if live}
          <Square size={26} aria-hidden="true" />
        {:else}
          <Mic size={26} aria-hidden="true" />
        {/if}
      </span>
      <span class="reclbl">{live ? 'Stop' : 'Record'}</span>
    </button>
    {#each NAV_ROUTES.slice(2) as r (r.id)}
      {@const Ic = ICONS[r.id]}
      <a
        class="tab"
        href={r.hash}
        aria-current={current(r.id)}
        data-testid="nav-{r.id}"
      >
        <span class="pill"><Ic size={22} aria-hidden="true" /></span>{r.label}
      </a>
    {/each}
  </nav>
{/if}

<style>
  /* ---------- sidebar (>= 1024 px) and rail (640 to 1023 px) ---------- */
  .sidebar {
    position: sticky;
    top: 0;
    height: 100vh;
    height: 100dvh;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
    padding: var(--sp-5) var(--sp-4);
    /* the surface and the divider are drawn by the page grid (App.svelte `.app::before`), so they run the full height
       of a long page, also in a full-page capture; this column only sticks to the top of the viewport */
    overflow-y: auto;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--sp-2);
  }
  .brand {
    align-self: flex-start;
    padding: 0 var(--sp-2) var(--sp-4);
    border: 0;
    border-radius: var(--r-md);
    background: none;
    color: var(--text);
    font-family: var(--font-display);
    font-weight: var(--fw-bold);
    font-size: var(--fs-xl);
    letter-spacing: var(--tracking-display);
    cursor: pointer;
    min-height: var(--touch);
  }
  .btn-record {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: var(--sp-2);
    height: 52px;
    margin-bottom: var(--sp-4);
    border: 0;
    border-radius: var(--r-full);
    background: var(--accent);
    color: var(--on-accent);
    font: inherit;
    font-weight: var(--fw-semibold);
    box-shadow: var(--elev-2);
    cursor: pointer;
    transition:
      background-color var(--dur-instant) var(--ease-standard),
      transform var(--dur-fast) var(--ease-standard);
  }
  .btn-record:hover {
    background: var(--accent-hover);
    transform: translateY(-1px);
  }
  .btn-record:active {
    background: var(--accent-press);
    transform: scale(0.98);
  }
  .btn-record.live {
    background: var(--record);
    color: #fff;
  }
  .navlink {
    display: flex;
    align-items: center;
    gap: var(--sp-3);
    height: 44px;
    padding: 0 var(--sp-3);
    border-radius: var(--r-md);
    color: var(--text-muted);
    font-weight: var(--fw-medium);
    text-decoration: none;
    transition:
      background-color var(--dur-instant) var(--ease-standard),
      color var(--dur-instant) var(--ease-standard);
  }
  .navlink:hover {
    background: var(--surface-2);
    color: var(--text);
  }
  .navlink[aria-current="page"] {
    background: var(--accent-soft);
    color: var(--accent-link, var(--accent));
  }
  .soon {
    margin-left: auto;
    padding: 0 var(--sp-2);
    border: 1px solid var(--border-strong);
    border-radius: var(--r-full);
    color: var(--text-muted);
    font-size: var(--fs-xs);
  }
  .foot {
    margin-top: auto;
    display: flex;
    flex-direction: column;
    gap: var(--sp-1);
  }
  @media (max-width: 1023px) {
    .sidebar {
      padding: var(--sp-4) var(--sp-2);
      align-items: center;
    }
    .brand {
      padding: 0 0 var(--sp-3);
      font-size: var(--fs-sm);
    }
    .lbl,
    .soon {
      display: none;
    }
    .btn-record {
      width: 56px;
      height: 56px;
      padding: 0;
    }
    .navlink {
      flex-direction: column;
      justify-content: center;
      width: 72px;
      height: auto;
      min-height: var(--touch);
      padding: var(--sp-2);
      gap: 2px;
      font-size: var(--fs-xs);
    }
    .foot {
      align-items: center;
    }
  }

  /* ---------- tab bar (< 640 px) ---------- */
  .tabbar {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: var(--z-nav);
    height: calc(var(--tabbar-h) + env(safe-area-inset-bottom));
    padding: 0 var(--sp-1) env(safe-area-inset-bottom);
    background: var(--surface);
    border-top: 1px solid var(--border);
  }
  .tab {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    border: 0;
    background: none;
    font: inherit;
    font-size: var(--fs-xs);
    font-weight: var(--fw-medium);
    color: var(--text-muted);
    text-decoration: none;
    cursor: pointer;
  }
  .tab[aria-current="page"] {
    color: var(--accent-link, var(--accent));
  }
  .pill {
    display: grid;
    place-items: center;
    width: 52px;
    height: 28px;
    border-radius: var(--r-full);
    transition: background-color var(--dur-fast) var(--ease-standard);
  }
  .tab[aria-current="page"] .pill {
    background: var(--accent-soft);
  }
  .rec {
    position: relative;
    color: var(--text);
  }
  .fab {
    position: absolute;
    top: -18px;
    display: grid;
    place-items: center;
    width: 60px;
    height: 60px;
    border-radius: 50%;
    border: 4px solid var(--bg);
    background: var(--accent);
    color: var(--on-accent);
    box-shadow: var(--elev-3);
    transition: transform var(--dur-fast) var(--ease-standard);
  }
  .rec:active .fab {
    transform: scale(0.96);
  }
  .fab.live {
    background: var(--record);
    color: #fff;
  }
  .reclbl {
    margin-top: 34px;
  }
</style>
