// Hash router: `#/` Home, `#/progress` Progress, `#/map` Map. An unknown hash is Home. Static hosting needs no server rules.
export type Route = 'home' | 'progress' | 'map';
export const ROUTES: { id: Route; hash: string; label: string }[] = [
  { id: 'home', hash: '#/', label: 'Home' },
  { id: 'progress', hash: '#/progress', label: 'Progress' },
  { id: 'map', hash: '#/map', label: 'Map' },
];

export function parseHash(hash: string): Route {
  const path = hash.replace(/^#\/?/, '').split(/[?#]/)[0].replace(/\/+$/, '');
  return ROUTES.find((r) => r.hash === `#/${path}`)?.id ?? 'home';
}

export const router = $state<{ route: Route }>({
  route: typeof location === 'undefined' ? 'home' : parseHash(location.hash),
});

/// Start listening to hash changes; returns the stop function.
export function startRouter(): () => void {
  const on = () => (router.route = parseHash(location.hash));
  on();
  window.addEventListener('hashchange', on);
  return () => window.removeEventListener('hashchange', on);
}
