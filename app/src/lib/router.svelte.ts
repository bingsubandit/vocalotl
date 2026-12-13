// Hash router: `#/` Home, `#/progress` Progress, `#/map` Map, `#/practice` (placeholder, "Soon"), `#/gallery` (component gallery, not in the navigation), `#/session/<id>` (the details page of one saved session, also the result right after a recording; not in the navigation). An unknown hash is Home. Static hosting needs no server rules.
export type Route =
  'home' | 'progress' | 'map' | 'practice' | 'gallery' | 'session';
export const ROUTES: { id: Route; hash: string; label: string }[] = [
  { id: 'home', hash: '#/', label: 'Home' },
  { id: 'progress', hash: '#/progress', label: 'Progress' },
  { id: 'map', hash: '#/map', label: 'Map' },
  { id: 'practice', hash: '#/practice', label: 'Practice' },
  { id: 'gallery', hash: '#/gallery', label: 'Component gallery' },
];
/// The destinations shown in the navigation (the gallery is reached by its address only).
export const NAV_ROUTES = ROUTES.filter((r) => r.id !== 'gallery');

function pathOf(hash: string): string {
  return hash.replace(/^#\/?/, '').split(/[?#]/)[0].replace(/\/+$/, '');
}

/// The session id of `#/session/<id>`, or null for any other address.
export function sessionIdOf(hash: string): string | null {
  const m = /^session\/([^/]+)$/.exec(pathOf(hash));
  return m ? decodeURIComponent(m[1]) : null;
}

/// The session id of a Map address `#/map?session=<id>` (the map focused on that session), or null.
export function mapSessionOf(hash: string): string | null {
  const q = hash.split('?')[1]?.split('#')[0];
  return q ? new URLSearchParams(q).get('session') : null;
}

export function parseHash(hash: string): Route {
  const path = pathOf(hash);
  if (sessionIdOf(hash) !== null) return 'session';
  return ROUTES.find((r) => r.hash === `#/${path}`)?.id ?? 'home';
}

export const router = $state<{ route: Route; id: string | null }>({
  route: typeof location === 'undefined' ? 'home' : parseHash(location.hash),
  id: typeof location === 'undefined' ? null : sessionIdOf(location.hash),
});

/// Start listening to hash changes; returns the stop function.
export function startRouter(): () => void {
  const on = () => {
    router.route = parseHash(location.hash);
    router.id = sessionIdOf(location.hash);
  };
  on();
  window.addEventListener('hashchange', on);
  return () => window.removeEventListener('hashchange', on);
}
