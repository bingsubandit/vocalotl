import { justSaved } from './sessionsStore.svelte';
import { memoryAudio } from './storage';
// Hash router: `#/` Home, `#/progress` Progress, `#/map` Map, `#/practice` (live pitch and guided drills), `#/practice/live` (live pitch), `#/practice/drill/<pitch|resonance|both>` (a guided drill; both are full-screen and belong to Practice in the navigation), `#/gallery` (component gallery, not in the navigation), `#/listen` (blinded listening audit, dev and test builds only like the gallery, not in the navigation), `#/goal` (choose a starting point), `#/goal/edit` (edit the goal; `?new=1` is step 2 of the first set-up), `#/goal/compare` (compare voices for the goal; belongs to Map), `#/settings`, `#/session/<id>` (the details page of one saved session, also the result right after a recording; not in the navigation). An unknown hash is Home. Static hosting needs no server rules.
export type Route =
  | 'home'
  | 'progress'
  | 'map'
  | 'practice'
  | 'live'
  | 'goal'
  | 'goaledit'
  | 'compare'
  | 'drill'
  | 'gallery'
  | 'settings'
  | 'listen'
  | 'perception'
  | 'evidence'
  | 'session';
export const ROUTES: { id: Route; hash: string; label: string }[] = [
  { id: 'home', hash: '#/', label: 'Home' },
  { id: 'progress', hash: '#/progress', label: 'Progress' },
  { id: 'map', hash: '#/map', label: 'Map' },
  { id: 'practice', hash: '#/practice', label: 'Practice' },
  { id: 'gallery', hash: '#/gallery', label: 'Component gallery' },
  { id: 'settings', hash: '#/settings', label: 'Settings' },
  { id: 'listen', hash: '#/listen', label: 'Listening audit' },
  { id: 'perception', hash: '#/perception', label: 'How the estimate works' },
  { id: 'evidence', hash: '#/perception/evidence', label: 'Evidence for the estimate' },
];
/// The destinations shown in the navigation (the gallery and `#/listen`, an internal research tool, are reached by their address only; Settings has its own link at the foot of the sidebar and in the top bar).
export const NAV_ROUTES = ROUTES.filter(
  (r) =>
    r.id !== 'gallery' &&
    r.id !== 'settings' &&
    r.id !== 'listen' &&
    r.id !== 'perception' &&
    r.id !== 'evidence',
);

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
  return mapParam(hash, 'session');
}

/// The session of `#/perception?session=<id>` (the cues page for that session), or null.
export function perceptionSessionOf(hash: string): string | null {
  return mapParam(hash, 'session');
}

/// The voice of `#/map?voice=<clip name>` (the map with that reference voice selected and centred), or null. The clip
/// name is the voice's id in the reference table.
export function mapVoiceOf(hash: string): string | null {
  return mapParam(hash, 'voice');
}

function mapParam(hash: string, name: string): string | null {
  const q = hash.split('?')[1]?.split('#')[0];
  return q ? new URLSearchParams(q).get(name) : null;
}

/// The Map address that selects a reference voice (and optionally keeps a session focused).
export function mapHref(voice: string, session?: string): string {
  const q = new URLSearchParams({ voice });
  if (session) q.set('session', session);
  return `#/map?${q}`;
}

export const DRILLS = ['pitch', 'resonance', 'both'] as const;
export type DrillId = (typeof DRILLS)[number];
/// The drill of `#/practice/drill/<id>`, or null for any other address (an unknown drill is no drill).
export function drillIdOf(hash: string): DrillId | null {
  const m = /^practice\/drill\/([^/]+)$/.exec(pathOf(hash));
  return m && (DRILLS as readonly string[]).includes(m[1]) ? (m[1] as DrillId) : null;
}

export function parseHash(hash: string): Route {
  const path = pathOf(hash);
  if (sessionIdOf(hash) !== null) return 'session';
  if (drillIdOf(hash) !== null) return 'drill';
  if (path === 'practice/live') return 'live';
  if (path === 'goal') return 'goal';
  if (path === 'goal/edit') return 'goaledit';
  if (path === 'goal/compare') return 'compare';
  const id = ROUTES.find((r) => r.hash === `#/${path}`)?.id ?? 'home';
  // the component gallery and the listening audit are development tools: dev and test builds only, Home in the production build
  return (id === 'gallery' || id === 'listen') && !import.meta.env.DEV
    ? 'home'
    : id;
}

export const router = $state<{
  route: Route;
  id: string | null;
  drill: DrillId | null;
}>({
  drill: typeof location === 'undefined' ? null : drillIdOf(location.hash),
  route: typeof location === 'undefined' ? 'home' : parseHash(location.hash),
  id: typeof location === 'undefined' ? null : sessionIdOf(location.hash),
});

/// Start listening to hash changes; returns the stop function.
export function startRouter(): () => void {
  // Each event is judged by its own target address (not the address at the time the handler runs), so a quick
  // there-and-back never skips the departure. The result state belongs to the session just recorded and ends at the
  // first navigation to anything else.
  const on = (e?: HashChangeEvent) => {
    const h = e ? new URL(e.newURL).hash : location.hash;
    router.route = parseHash(h);
    router.id = sessionIdOf(h);
    router.drill = drillIdOf(h);
    if (justSaved.id !== null && router.id !== justSaved.id) {
      justSaved.id = null;
      justSaved.note = '';
      memoryAudio.clear(); // the recording of a take that was not stored is gone once its result is left
    }
  };
  on();
  window.addEventListener('hashchange', on);
  return () => window.removeEventListener('hashchange', on);
}

/// `#/goal/edit?new=1`: the details step of the first set-up (a step header with Back, not Cancel).
export const goalNewOf = (hash: string): boolean => mapParam(hash, 'new') === '1';
