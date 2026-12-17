// Playwright side of the fake Google: route the Identity Services script and the Drive API of a browser context to the
// in-memory `FakeGoogle`. Every other host is refused and recorded, so a test can assert that no other request was made.
import type { BrowserContext } from '@playwright/test';
import { FakeGoogle, GIS_SCRIPT } from './fakeGoogle';

export interface GoogleMock {
  g: FakeGoogle;
  /// How many times the sign-in script was requested.
  gisLoads: () => number;
  /// Requests to any host other than the app's own, Google's script and the Drive API.
  stray: string[];
  /// Every request to a Google host, "METHOD url".
  google: string[];
}

const CORS = {
  'access-control-allow-origin': '*',
  'access-control-allow-headers': '*',
  'access-control-allow-methods': 'GET,POST,PUT,PATCH,DELETE,OPTIONS',
  'access-control-expose-headers': 'Location',
};

export async function mockGoogle(
  context: BrowserContext,
  origin: string,
  g = new FakeGoogle(),
): Promise<GoogleMock> {
  const m: GoogleMock = { g, gisLoads: () => gis, stray: [], google: [] };
  let gis = 0;
  await context.route(
    (u) => u.origin !== origin && /^https?:$/.test(u.protocol),
    async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      if (url.href === 'https://accounts.google.com/gsi/client') {
        gis++;
        m.google.push(`GET ${url.href}`);
        return route.fulfill({
          status: 200,
          headers: { 'content-type': 'text/javascript' },
          body: GIS_SCRIPT,
        });
      }
      if (url.origin === 'https://www.googleapis.com') {
        m.google.push(`${req.method()} ${url.href}`);
        if (req.method() === 'OPTIONS')
          return route.fulfill({ status: 204, headers: CORS });
        const res = g.handle({
          method: req.method(),
          url: url.href,
          headers: req.headers(),
          body: new Uint8Array(req.postDataBuffer() ?? []),
        });
        if (res.status === -1) return route.abort('failed');
        return route.fulfill({
          status: res.status,
          headers: { ...CORS, ...(res.headers ?? {}) },
          body: res.body ? Buffer.from(res.body as Uint8Array | string) : undefined,
        });
      }
      m.stray.push(`${req.method()} ${url.href}`);
      return route.abort('blockedbyclient');
    },
  );
  return m;
}
