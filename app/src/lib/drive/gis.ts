// Google Identity Services, token model (docs/design/drive-security-review.md sections 1 and 3.3).
// - The script is loaded only when the person asks to connect (`loadGis`), never on a visit.
// - The access token lives in the module variable below and nowhere else: not in storage, a URL, a message or a log.
//   It is dropped before it expires, on a 401, on sign-out and when the page is hidden for good.
// - There is no refresh token: a new token needs a click (the Google popup usually closes by itself).
import { DRIVE_SCOPE, GIS_URL, GOOGLE_CLIENT_ID } from './config';
import { DriveError } from './errors';

interface TokenResponse {
  access_token?: string;
  expires_in?: number | string;
  scope?: string;
  error?: string;
  error_description?: string;
}
interface TokenClient {
  callback: (r: TokenResponse) => void;
  error_callback: (e: { type?: string }) => void;
  requestAccessToken(o?: { prompt?: string }): void;
}
interface Oauth2 {
  initTokenClient(c: Record<string, unknown>): TokenClient;
  hasGrantedAllScopes(r: TokenResponse, ...scopes: string[]): boolean;
  revoke(token: string, done?: () => void): void;
}
const oauth2 = (): Oauth2 | undefined =>
  (globalThis as { google?: { accounts?: { oauth2?: Oauth2 } } }).google
    ?.accounts?.oauth2;

let token: string | null = null;
let expiryTimer: ReturnType<typeof setTimeout> | undefined;
let client: TokenClient | null = null;
let scriptP: Promise<void> | null = null;
let pending: Promise<void> | null = null;
let hideHooked = false;
const listeners = new Set<() => void>();

/// Called whenever a token is gained or dropped (the Settings row re-reads its state).
export function onAuthChange(f: () => void): () => void {
  listeners.add(f);
  return () => listeners.delete(f);
}
const changed = () => listeners.forEach((f) => f());

export const hasToken = () => token !== null;
/// The bearer token, for the Drive client only.
export const bearer = () => token;

export function dropToken() {
  const had = token !== null;
  token = null;
  clearTimeout(expiryTimer);
  if (had) changed();
}

/// Load Google's sign-in script, once. Rejects with a person-readable error when it cannot be reached.
export function loadGis(): Promise<void> {
  if (oauth2()) return Promise.resolve();
  scriptP ??= new Promise<void>((ok, fail) => {
    const s = document.createElement('script');
    s.src = GIS_URL;
    s.async = true;
    s.onload = () =>
      oauth2()
        ? ok()
        : fail(new DriveError('script', 'Could not reach Google.'));
    s.onerror = () => {
      s.remove();
      fail(
        new DriveError('script', 'Could not reach Google. Check your connection.'),
      );
    };
    document.head.appendChild(s);
  }).catch((e) => {
    scriptP = null;
    throw e;
  });
  return scriptP;
}

function setToken(r: TokenResponse) {
  token = r.access_token ?? null;
  clearTimeout(expiryTimer);
  const secs = Math.max(0, Number(r.expires_in ?? 0) - 60);
  expiryTimer = setTimeout(dropToken, secs * 1000);
  if (!hideHooked) {
    hideHooked = true;
    addEventListener('pagehide', dropToken);
  }
  changed();
}

/// Ask Google for an access token. Call from a click handler. `prompt` '' reconnects quietly; 'select_account' shows the
/// account chooser (first sign-in, and the first one after sign-out). Resolves with the token held in memory.
export function requestToken(prompt: '' | 'select_account'): Promise<void> {
  if (pending) return pending;
  pending = (async () => {
    await loadGis();
    const g = oauth2()!;
    client ??= g.initTokenClient({
      client_id: GOOGLE_CLIENT_ID,
      scope: DRIVE_SCOPE,
      include_granted_scopes: false,
      callback: () => {},
      error_callback: () => {},
    });
    const c = client;
    await new Promise<void>((ok, fail) => {
      c.callback = (r) => {
        if (r.error || !r.access_token)
          return fail(
            new DriveError(
              'denied',
              'Google did not sign you in. Try again.',
            ),
          );
        if (!g.hasGrantedAllScopes(r, DRIVE_SCOPE))
          return fail(
            new DriveError(
              'scope',
              'Vocalotl needs access to its Drive folder to save there.',
            ),
          );
        setToken(r);
        ok();
      };
      c.error_callback = (e) =>
        fail(
          e?.type === 'popup_failed_to_open'
            ? new DriveError(
                'popup-blocked',
                'Allow pop-ups for this site, then try again.',
              )
            : new DriveError('popup-closed', 'Sign-in was closed.'),
        );
      try {
        c.requestAccessToken({ prompt });
      } catch {
        fail(new DriveError('denied', 'Google did not sign you in. Try again.'));
      }
    });
  })().finally(() => {
    pending = null;
  });
  return pending;
}

/// Revoke the held token (removes the app's access to this Google account) and drop it. Without a token there is
/// nothing to revoke here; the person can remove access in their Google account.
export async function revokeToken(): Promise<boolean> {
  const t = token;
  dropToken();
  const g = oauth2();
  if (!t || !g) return false;
  await new Promise<void>((done) => {
    const stop = setTimeout(done, 5000);
    g.revoke(t, () => {
      clearTimeout(stop);
      done();
    });
  });
  return true;
}

/// Test hook.
export function resetGis() {
  dropToken();
  client = null;
  scriptP = null;
  pending = null;
}
