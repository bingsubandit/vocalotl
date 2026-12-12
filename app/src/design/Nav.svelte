<script lang="ts">
  import ChartLine from '@lucide/svelte/icons/chart-line';
  import House from '@lucide/svelte/icons/house';
  import MapIcon from '@lucide/svelte/icons/map';
  import { ROUTES, router } from '../lib/router.svelte';
  // One list of links, shown in the top bar on desktop and as a bottom bar on mobile (CSS in App).
  let { where }: { where: 'top' | 'bottom' } = $props();
  const ICONS = { home: House, progress: ChartLine, map: MapIcon };
</script>

<nav
  class="nav {where}"
  aria-label={where === 'top' ? 'Main' : 'Main (mobile)'}
>
  <ul>
    {#each ROUTES as r (r.id)}
      {@const Icon = ICONS[r.id]}
      <li>
        <a
          href={r.hash}
          aria-current={router.route === r.id ? 'page' : undefined}
          data-testid="nav-{r.id}"
        >
          <Icon size={20} aria-hidden="true" />
          <span>{r.label}</span>
        </a>
      </li>
    {/each}
  </ul>
</nav>

<style>
  ul {
    display: flex;
    gap: var(--space-2);
    list-style: none;
    margin: 0;
    padding: 0;
  }
  a {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: var(--space-2);
    min-height: var(--touch);
    min-width: var(--touch);
    padding: 0 var(--space-3);
    border-radius: var(--radius-md);
    color: var(--text-muted);
    font-weight: 600;
    text-decoration: none;
    transition:
      background-color var(--dur-1) var(--ease),
      color var(--dur-1) var(--ease),
      transform var(--dur-1) var(--ease);
  }
  a:hover {
    background: var(--accent-soft);
    color: var(--text);
  }
  a:active {
    transform: scale(0.97);
  }
  a[aria-current="page"] {
    background: var(--accent-soft);
    color: var(--accent);
    box-shadow: inset 0 -3px 0 var(--accent);
  }
  .bottom a {
    flex-direction: column;
    gap: 2px;
    font-size: var(--text-sm);
    padding: var(--space-1) var(--space-2);
  }
  .bottom ul {
    justify-content: space-around;
    gap: 0;
  }
  .bottom li {
    flex: 1;
  }
  .bottom a {
    width: 100%;
  }
</style>
