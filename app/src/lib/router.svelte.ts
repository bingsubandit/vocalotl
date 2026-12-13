// Hash router: `#/` Home, `#/progress` Progress, `#/map` Map, `#/practice` (placeholder, "Soon"), `#/gallery` (component gallery, not in the navigation). An unknown hash is Home. Static hosting needs no server rules.
export type Route = 'home' | 'progress' | 'map' | 'practice' | 'gallery';
export const ROUTES: { id: Route; hash: string; label: string }[] = [
  { id: 'home', hash: '#/', label: 'Home' },
  { id: 'progress', hash: '#/progress', label: 'Progress' },
  { id: 'map', hash: '#/map', label: 'Map' },
  { id: 'practice', hash: '#/practice', label: 'Practice' },
  { id: 'gallery', hash: '#/gallery', label: 'Component gallery' },
];
/// The destinations shown in the navigation (the gallery is reached by its address only).
export const NAV_ROUTES = ROUTES.filter((r) => r.id !== 'gallery');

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
