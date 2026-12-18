import AxeBuilder from '@axe-core/playwright';
import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { mkdirSync } from 'node:fs';
import { FakeGoogle } from './support/fakeGoogle';
import { mockGoogle, type GoogleMock } from './support/googleRoutes';

// Google Drive sync (docs/design/drive-security-review.md section 6), against a fake Google: the sign-in script and the
// Drive API are answered in memory by e2e/support/fakeGoogle.ts through route interception. Synthetic data only, no real
// account. The feature is off in the public build, so this file runs only against a build made with `VITE_CLOUD_STORAGE=1`
// and `E2E_DRIVE=1` (the drive-preview workflow, or locally; see docs/self-hosting.md). Otherwise it is skipped.
test.skip(process.env.E2E_DRIVE !== '1', 'Drive sync is off in this build (set E2E_DRIVE=1 with a VITE_CLOUD_STORAGE=1 build)');
const ORIGIN = new URL(process.env.E2E_BASE_URL ?? 'http://localhost:4173/').origin;
const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const fixtureSeconds = (readFileSync(fixture).length - 44) / 32000;

/// Settings every spec here starts with: past "Before you record", Google Drive as the place, progress kept.
const driveSettings = (keepRecordings = false) => ({
  cookies: [],
  origins: [
    {
      origin: ORIGIN,
      localStorage: [
        {
          name: 'vocalotl-storage',
          value: JSON.stringify({
            keepRecordings,
            keepProgress: true,
            destinationId: 'drive',
            introduced: true,
          }),
        },
      ],
    },
  ],
});
test.use({ storageState: driveSettings() });

const DAY = 86_400_000;
const sessionOf = (id: string, daysAgo: number, withAudio = false) => ({
  id,
  createdAt: new Date(Date.now() - daysAgo * DAY).toISOString(),
  source: 'file',
  device: { userAgent: 'seed', sampleRate: 16000 },
  appVersion: '0.1.0',
  methodVersion: 2,
  audio: withAudio ? { rate: 16000, samples: 16000, bytes: 32000 } : undefined,
  result: {
    cues: { f0MedianHz: 190, f0MedianCi: [184, 196], scale: 1, scaleCi: [0.97, 1.03], f0P90Hz: 260, f0SdSt: 3, f0VoicedSeconds: 25, ceilingHz: 5000, vowelTokens: 50 },
    passage: { durationS: 60, wordsInScript: 100, wordsFound: 100, garbageFrac: 0, creakFrac: 0, vowelConfMean: 0.9, vowelIntervals: 60, vowelTokens: 50, snrDb: 30, clipFrac: 0 },
    checks: { findings: [] },
    flags: [],
  },
});

async function seed(page: Page, rows: ReturnType<typeof sessionOf>[]) {
  await page.evaluate(async (sessions) => {
    const open = indexedDB.open('vocalotl');
    const db = await new Promise<IDBDatabase>((ok, fail) => {
      open.onsuccess = () => ok(open.result);
      open.onerror = () => fail(open.error);
    });
    const tx = db.transaction(['sessions', 'audio'], 'readwrite');
    for (const s of sessions) {
      tx.objectStore('sessions').put(s);
      if (s.audio) tx.objectStore('audio').put({ id: s.id, rate: 16000, pcm: new Int16Array(16000).map((_, i) => (i % 100) - 50) });
    }
    await new Promise((ok) => (tx.oncomplete = ok));
    db.close();
  }, rows);
}
const dbCount = (page: Page, store: 'sessions' | 'audio') =>
  page.evaluate(
    (name) =>
      new Promise<number>((ok, fail) => {
        const open = indexedDB.open('vocalotl');
        open.onerror = () => fail(open.error);
        open.onsuccess = () => {
          const c = open.result.transaction(name).objectStore(name).count();
          c.onsuccess = () => {
            open.result.close();
            ok(c.result);
          };
        };
      }),
    store,
  );
const patchRow = (page: Page, id: string, patch: Record<string, unknown>) =>
  page.evaluate(
    async ([rid, p]) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok) => (open.onsuccess = () => ok(open.result)));
      const tx = db.transaction('sessions', 'readwrite');
      const st = tx.objectStore('sessions');
      const row = await new Promise<Record<string, unknown>>((ok) => {
        const r = st.get(rid as string);
        r.onsuccess = () => ok(r.result);
      });
      st.put({ ...row, ...(p as object) });
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    [id, patch] as const,
  );

/// A context-wide guard: every CSP violation of every page is collected (none is expected).
async function watchCsp(context: BrowserContext) {
  await context.addInitScript(() => {
    const w = window as unknown as { __csp: string[] };
    w.__csp = [];
    document.addEventListener('securitypolicyviolation', (e) => w.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));
  });
}
const violations = (page: Page) => page.evaluate(() => (window as unknown as { __csp: string[] }).__csp);

let m: GoogleMock;
test.beforeEach(async ({ context }) => {
  m = await mockGoogle(context, ORIGIN);
  await watchCsp(context);
});

const sync = (page: Page) => page.getByTestId('sync-row');
const title = (page: Page) => page.getByTestId('sync-title');
const toast = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text });
const driveFiles = (kind?: string, deleted?: boolean) => m.g.drive('A').count(kind, deleted);
const stateOf = (page: Page) => page.evaluate(() => JSON.parse(localStorage.getItem('vocalotl-drive') ?? 'null'));

async function openSettings(page: Page) {
  await page.goto('./#/settings');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Settings');
}
/// Open the app, put sessions in the database, open Settings and sign in with the button of the Drive row.
async function signInOnSettings(page: Page, rows: ReturnType<typeof sessionOf>[] = []) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await seed(page, rows);
  await openSettings(page);
  await page.getByTestId('sign-in-drive').click();
  await expect(page.getByTestId('drive-group')).toBeVisible();
  await expect(page.getByTestId('sync-now')).toHaveText('Sync now'); // the first sync has finished
}

test.describe('privacy: nothing is asked of Google before the person asks', () => {
  test('a fresh visit and a visit to Settings make no Google request and do not load the sign-in script', async ({ page }) => {
    await page.goto('./');
    await expect(page.getByTestId('start-mic')).toBeVisible();
    await openSettings(page);
    await expect(page.getByTestId('sign-in-drive')).toBeVisible();
    await page.goto('./#/progress');
    await page.waitForTimeout(500);
    expect(m.google).toEqual([]);
    expect(m.gisLoads()).toBe(0);
    expect(m.stray).toEqual([]);
    expect(await page.locator('script[src*="google"]').count()).toBe(0);
    expect(await page.evaluate(() => 'google' in window)).toBe(false);
    expect(await stateOf(page)).toBeNull(); // nothing remembered about Google
    expect(await violations(page)).toEqual([]);
  });

  test('the script loads on the click of Sign in, from accounts.google.com/gsi/client only', async ({ page }) => {
    await page.goto('./');
    await openSettings(page);
    expect(m.gisLoads()).toBe(0);
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('drive-group')).toBeVisible();
    expect(m.gisLoads()).toBe(1);
    expect(m.google[0]).toBe('GET https://accounts.google.com/gsi/client');
    expect(m.google.every((r) => /^(GET|POST|PATCH|PUT|DELETE) https:\/\/(accounts\.google\.com\/gsi\/client|www\.googleapis\.com\/)/.test(r))).toBe(true);
    expect(m.stray).toEqual([]);
  });

  test('the CSP names only the Google hosts the design lists, and blocks any other host', async ({ page }) => {
    await page.goto('./');
    const csp = await page.locator('meta[http-equiv="Content-Security-Policy"]').getAttribute('content');
    expect(csp).toContain("script-src 'self' 'wasm-unsafe-eval' https://accounts.google.com/gsi/client");
    expect(csp).toContain("connect-src 'self' https://www.googleapis.com https://accounts.google.com/gsi/");
    expect(csp).toContain('frame-src https://accounts.google.com/gsi/');
    expect(csp).toContain("style-src 'self' https://accounts.google.com/gsi/style");
    expect(csp).not.toMatch(/\*|(?<!wasm-)unsafe-eval|script-src[^;]*unsafe-inline/);
    // the meta policy is the first element after the charset
    expect(await page.evaluate(() => document.head.children[1].getAttribute('http-equiv'))).toBe('Content-Security-Policy');
    const blocked = await page.evaluate(async () => {
      try {
        await fetch('https://example.com/x');
        return 'allowed';
      } catch {
        return 'blocked';
      }
    });
    expect(blocked).toBe('blocked');
    expect(await violations(page)).toEqual([expect.stringContaining('connect-src https://example.com')]);
    expect(m.stray).toEqual([]);
  });
});

test.describe('connect and sync', () => {
  test('sign in, first sync, reload, quiet reconnect: no popup on load, then the list matches', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('a', 3), sessionOf('b', 2)]);
    // first sign-in shows the account chooser and asks for the one scope
    const reqs = await page.evaluate(() => (window as never as { __fakeGoogle: { requests: object[] } }).__fakeGoogle.requests);
    expect(reqs).toEqual([
      expect.objectContaining({ prompt: 'select_account', scope: 'https://www.googleapis.com/auth/drive.appdata', include_granted_scopes: false, client_id: '649540462469-jja9onkioqa2cqa9qk4omqvpetltdve5.apps.googleusercontent.com' }),
    ]);
    // data from before Drive was chosen is not uploaded until the person moves it
    await expect(page.getByTestId('move-row')).toContainText('Move 2 sessions to Google Drive');
    expect(driveFiles('progress', false)).toBe(0);
    await expect(title(page)).toHaveText('Up to date');
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    expect(driveFiles('progress', false)).toBe(2);
    expect(driveFiles('store')).toBe(1);
    await expect(title(page)).toHaveText('Up to date');
    await expect(page.getByTestId('sync-detail')).toContainText('Last synced today at');
    // the token is in memory only
    const token = 'tok:A:1';
    expect(await page.evaluate((t) => JSON.stringify({ ...localStorage }).includes(t) || JSON.stringify({ ...sessionStorage }).includes(t) || location.href.includes(t), token)).toBe(false);
    // every Drive call carried it, none went anywhere else
    expect(m.stray).toEqual([]);

    // reload: no popup, no Google request, "sign in again"
    const before = m.google.length;
    await page.reload();
    await expect(page.getByTestId('drive-group')).toBeVisible();
    await expect(title(page)).toHaveText('Sign in again to continue');
    await page.waitForTimeout(400);
    expect(m.google.length).toBe(before);
    // one click: a quiet reconnect (prompt '') and the sync runs
    await page.getByTestId('sync-signin').click();
    await expect(title(page)).toHaveText('Up to date');
    const reqs2 = await page.evaluate(() => (window as never as { __fakeGoogle: { requests: { prompt: string }[] } }).__fakeGoogle.requests.map((r) => r.prompt));
    expect(reqs2).toEqual(['']);
    await page.getByTestId('drive-view').click();
    await expect(page.getByTestId('drive-item')).toHaveCount(2);
    expect(await violations(page)).toEqual([]);
  });

  test('a new take waits on this device with Drive chosen, uploads at sign-in, and the recording moves to Drive', async ({ page, context }) => {
    test.setTimeout(240_000);
    await context.clearCookies();
    await page.addInitScript(() => localStorage.getItem('vocalotl-storage') === null || localStorage.setItem('vocalotl-storage', JSON.stringify({ keepRecordings: true, keepProgress: true, destinationId: 'drive', introduced: true })));
    await page.goto('./');
    await page.evaluate(() => localStorage.setItem('vocalotl-storage', JSON.stringify({ keepRecordings: true, keepProgress: true, destinationId: 'drive', introduced: true })));
    await page.reload();
    const t0 = Date.now();
    await page.getByTestId('start-mic').click();
    await expect(page.getByTestId('check-result')).toBeVisible({ timeout: 30_000 });
    await page.getByTestId('continue').click();
    await page.getByTestId('start-reading').click();
    await page.waitForTimeout(Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()));
    await page.getByTestId('stop-reading').click();
    await expect(page.getByTestId('session-title')).toHaveText('Your result today', { timeout: 90_000 });
    // not signed in: nothing left the device, and the line says so
    await expect(page.getByTestId('storage-status')).toContainText('Waiting to upload to Google Drive.');
    expect(m.google).toEqual([]);
    expect(await dbCount(page, 'audio')).toBe(1);
    const sessionHash = await page.evaluate(() => location.hash);
    await openSettings(page);
    await page.getByTestId('sign-in-drive').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(1);
    expect(driveFiles('recording', false)).toBe(1);
    expect(await dbCount(page, 'audio')).toBe(0); // the one copy is in Drive
    await page.goto(`./${sessionHash}`);
    await expect(page.getByTestId('waveform')).toBeVisible({ timeout: 15_000 }); // fetched from Drive on demand
    expect(m.g.log.some((l) => l.startsWith('GET /drive/v3/files/'))).toBe(true);
    expect(await violations(page)).toEqual([]);
  });

  test('the sync row has its five states, each with the approved button', async ({ page, context }) => {
    await signInOnSettings(page, []);
    await expect(sync(page)).toHaveAttribute('data-sync', 'ok');
    await expect(page.getByTestId('sync-now')).toHaveText('Sync now');
    // pending: a change made here and not yet synced
    await seed(page, [sessionOf('p1', 1)]);
    await page.evaluate(() => {
      const raw = JSON.parse(localStorage.getItem('vocalotl-drive')!);
      raw.items['progress/p1'] = { kind: 'progress', id: 'p1', rev: 0, hash: '' };
      localStorage.setItem('vocalotl-drive', JSON.stringify(raw));
    });
    await openSettings(page);
    await page.reload();
    await page.getByTestId('sync-signin').click();
    await expect(title(page)).toHaveText('Up to date'); // reconnected and synced
    // failed: storage full
    m.g.fail({ when: (r) => r.method === 'POST', status: 403, reason: 'storageQuotaExceeded', times: Infinity });
    await seed(page, [sessionOf('p2', 1)]);
    await page.evaluate(() => {
      const raw = JSON.parse(localStorage.getItem('vocalotl-drive')!);
      raw.items['progress/p2'] = { kind: 'progress', id: 'p2', rev: 0, hash: '' };
      localStorage.setItem('vocalotl-drive', JSON.stringify(raw));
    });
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Last sync failed');
    await expect(page.getByTestId('sync-detail')).toContainText('Your Google storage is full.');
    await expect(page.getByTestId('sync-now')).toHaveText('Retry');
    await page.getByTestId('sync-details').click();
    await expect(page.getByTestId('sync-detail-more')).toContainText('Nothing lost');
    const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze();
    expect(axe.violations.map((v) => v.id)).toEqual([]);
    m.g.faults = [];
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(2);
    // offline
    await context.setOffline(true);
    await expect(title(page)).toHaveText('You are offline');
    await expect(page.getByTestId('sync-detail')).toHaveText('Uploads continue when you are online.');
    await context.setOffline(false);
    await expect(title(page)).toHaveText('Up to date');
    expect(await violations(page)).toEqual([]);
  });

  test('offline: Sync now waits, and the change uploads when the network is back', async ({ page, context }) => {
    await signInOnSettings(page, []);
    await seed(page, [sessionOf('o1', 1)]);
    await page.evaluate(() => {
      const raw = JSON.parse(localStorage.getItem('vocalotl-drive')!);
      raw.items['progress/o1'] = { kind: 'progress', id: 'o1', rev: 0, hash: '' };
      localStorage.setItem('vocalotl-drive', JSON.stringify(raw));
    });
    await context.setOffline(true);
    await openSettings(page).catch(() => {});
    await page.evaluate(() => dispatchEvent(new Event('offline')));
    await expect(title(page)).toHaveText('You are offline');
    const n = m.google.length;
    await page.getByTestId('sync-now').click();
    expect(m.google.length).toBe(n); // no request while offline
    expect(driveFiles('progress', false)).toBe(0);
    await context.setOffline(false);
    await page.evaluate(() => dispatchEvent(new Event('online')));
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(1);
  });

  test('an expired token mid-use asks to sign in again, keeps the queue, and finishes after reconnecting', async ({ page }) => {
    await signInOnSettings(page, []);
    await seed(page, [sessionOf('e1', 1)]);
    await page.evaluate(() => {
      const raw = JSON.parse(localStorage.getItem('vocalotl-drive')!);
      raw.items['progress/e1'] = { kind: 'progress', id: 'e1', rev: 0, hash: '' };
      localStorage.setItem('vocalotl-drive', JSON.stringify(raw));
    });
    m.g.expireTokens();
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Sign in again to continue');
    expect(driveFiles('progress', false)).toBe(0);
    await page.getByTestId('sync-signin').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(1);
  });

  test('a blocked pop-up says to allow pop-ups; a closed one changes nothing; an unticked permission says why', async ({ page }) => {
    await page.goto('./');
    await openSettings(page);
    // the fake script reads its settings from window.__fakeGoogle when it loads
    await page.evaluate(() => ((window as never as { __fakeGoogle: object }).__fakeGoogle = { popup: 'blocked' }));
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('sign-in-error')).toHaveText('Allow pop-ups for this site, then try again.');
    await expect(page.getByTestId('drive-group')).toHaveCount(0);
    await page.evaluate(() => ((window as never as { __fakeGoogle: { popup: string } }).__fakeGoogle.popup = 'closed'));
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('sign-in-error')).toHaveText('Sign-in was closed.');
    await page.evaluate(() => {
      const c = (window as never as { __fakeGoogle: { popup: string; noScope: boolean } }).__fakeGoogle;
      c.popup = 'ok';
      c.noScope = true;
    });
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('sign-in-error')).toHaveText('Vocalotl needs access to its Drive folder to save there.');
    await expect(page.getByTestId('drive-group')).toHaveCount(0);
    expect(driveFiles()).toBe(0);
  });
});

test.describe('conflicts, a second device, a different account', () => {
  test('both sides changed: the Drive copy is kept and the row says so; a delete elsewhere removes it here', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('c1', 2), sessionOf('c2', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    // changed here
    await patchRow(page, 'c1', { fileName: 'here.wav' });
    // changed there
    const f = m.g.drive('A').props('progress', 'c1')!;
    const row = JSON.parse(new TextDecoder().decode(f.bytes));
    f.bytes = new TextEncoder().encode(JSON.stringify({ ...row, fileName: 'there.wav' }));
    f.appProperties = { ...f.appProperties, rev: '2' };
    // deleted there
    const g2 = m.g.drive('A').props('progress', 'c2')!;
    g2.bytes = new TextEncoder().encode('{"deleted":true}');
    g2.appProperties = { ...g2.appProperties, rev: '2', deleted: '1' };
    await page.getByTestId('sync-now').click();
    const note = page.getByTestId('drive-conflict');
    await expect(note).toContainText('1 changed on two devices');
    await expect(note).toContainText('Drive copy kept');
    await note.getByRole('button', { name: 'Got it' }).click();
    await expect(note).toHaveCount(0);
    expect(await dbCount(page, 'sessions')).toBe(1);
    const name = await page.evaluate(
      () => new Promise<string>((ok) => {
        const o = indexedDB.open('vocalotl');
        o.onsuccess = () => {
          const r = o.result.transaction('sessions').objectStore('sessions').get('c1');
          r.onsuccess = () => ok(r.result.fileName);
        };
      }),
    );
    expect(name).toBe('there.wav');
  });

  test('the goal syncs: it goes to Drive with the first sync, a second device gets it, a later edit follows', async ({ page, browser }) => {
    const goal = { v: 1, id: 'g1', name: 'Brighter', start: 'higher', baseId: null, obj: { f0: { o: 'raise' }, p90: { o: 'ignore' }, var: { o: 'ignore' }, sc: { o: 'raise' } }, favs: [], updatedAt: Date.now() };
    await page.goto('./');
    await expect(page.getByTestId('start-mic')).toBeVisible();
    await seed(page, [sessionOf('g1s', 2)]);
    await page.evaluate((g) => localStorage.setItem('vocalotl-goal', JSON.stringify(g)), goal);
    await page.reload();
    await openSettings(page);
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('sync-now')).toHaveText('Sync now');
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('goal', false)).toBe(1);
    const ctx2 = await browser.newContext({ storageState: driveSettings(), permissions: ['microphone'] });
    await mockGoogle(ctx2, ORIGIN, m.g);
    const p2 = await ctx2.newPage();
    await p2.goto('./');
    await openSettings(p2);
    await p2.getByTestId('sign-in-drive').click();
    await expect(p2.getByTestId('sync-now')).toHaveText('Sync now');
    await expect(title(p2)).toHaveText('Up to date');
    await expect.poll(() => p2.evaluate(() => JSON.parse(localStorage.getItem('vocalotl-goal') ?? 'null')?.name)).toBe('Brighter');
    // the goal page on the second device shows it
    await p2.goto('./#/goal/edit');
    await expect(p2.getByTestId('goal-name')).toHaveValue('Brighter');
    // an edit there reaches Drive at once (the save syncs when Drive is connected)
    await p2.getByTestId('goal-name').fill('Brighter still');
    await p2.getByTestId('goal-save').click();
    await expect.poll(() => m.g.drive('A').count('goal', false)).toBe(1);
    await expect
      .poll(() => [...m.g.drive('A').files.values()].some((f) => f.appProperties?.kind === 'goal' && new TextDecoder().decode(f.bytes).includes('Brighter still')))
      .toBe(true);
    await ctx2.close();
  });

  test('a second device (a new browser context, same Google account) sees the first one\'s items', async ({ page, browser }) => {
    await signInOnSettings(page, [sessionOf('d1', 2), sessionOf('d2', 1, true)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    expect(driveFiles('recording', false)).toBe(1);
    const ctx2 = await browser.newContext({ storageState: driveSettings(), permissions: ['microphone'] });
    await mockGoogle(ctx2, ORIGIN, m.g); // the same fake Google
    const p2 = await ctx2.newPage();
    await p2.goto('./');
    await openSettings(p2);
    await p2.getByTestId('sign-in-drive').click();
    await expect(p2.getByTestId('drive-group')).toBeVisible();
    await expect(p2.getByTestId('sync-now')).toHaveText('Sync now');
    await expect(title(p2)).toHaveText('Up to date');
    await expect.poll(() => dbCount(p2, 'sessions')).toBe(2);
    expect(await dbCount(p2, 'audio')).toBe(0); // the recording stays in Drive until played
    await p2.getByTestId('drive-view').click();
    await expect(p2.getByTestId('drive-item')).toHaveCount(3);
    await ctx2.close();
  });

  test('a Drive-list delete reaches the other device: it keeps its local copy, stops syncing it and does not upload it again', async ({ page, browser }) => {
    await signInOnSettings(page, [sessionOf('t1', 2), sessionOf('t2', 1, true)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    const ctx2 = await browser.newContext({ storageState: driveSettings(), permissions: ['microphone'] });
    await mockGoogle(ctx2, ORIGIN, m.g);
    const p2 = await ctx2.newPage();
    await p2.goto('./');
    await openSettings(p2);
    await p2.getByTestId('sign-in-drive').click();
    await expect(p2.getByTestId('sync-now')).toHaveText('Sync now');
    await expect(title(p2)).toHaveText('Up to date');
    await expect.poll(() => dbCount(p2, 'sessions')).toBe(2);
    // device 1 deletes the session t1 and the Drive-only recording t2 from the Drive list
    await page.getByTestId('drive-view').click();
    const items = page.getByTestId('drive-item');
    await expect(items).toHaveCount(3);
    await items.filter({ hasText: 'Session' }).first().getByRole('button', { name: /Delete/ }).click();
    await page.getByTestId('confirm-delete-drive-item').getByRole('button', { name: 'Delete' }).click();
    await expect(items).toHaveCount(2);
    await items.filter({ hasText: 'Recording' }).getByRole('button', { name: /Delete/ }).click();
    await page.getByTestId('confirm-delete-drive-item').getByRole('button', { name: 'Delete' }).click();
    await expect(items).toHaveCount(1);
    expect(driveFiles('progress', false)).toBe(1);
    expect(driveFiles('progress', true)).toBe(1); // a marker, not a missing file
    await expect.poll(() => dbCount(page, 'sessions')).toBe(2); // device 1 keeps both sessions
    // device 2 syncs: nothing is deleted or uploaded again; it stops syncing the deleted items
    await p2.getByTestId('sync-now').click();
    await expect(title(p2)).toHaveText('Up to date');
    await expect.poll(() => dbCount(p2, 'sessions')).toBe(2);
    expect(driveFiles('progress', false)).toBe(1);
    expect(driveFiles('recording', false)).toBe(0);
    await expect.poll(async () => Object.keys((await stateOf(p2)).items).sort()).toEqual([expect.stringMatching(/^progress\//)]);
    // the recording lived only in Drive: neither device points at it any more
    const audioOf = (pg: Page) =>
      pg.evaluate(() => new Promise<unknown[]>((ok) => {
        const o = indexedDB.open('vocalotl');
        o.onsuccess = () => {
          const r = o.result.transaction('sessions').objectStore('sessions').getAll();
          r.onsuccess = () => ok((r.result as { id: string; audio?: unknown }[]).map((x) => x.audio ?? null));
        };
      }));
    expect((await audioOf(p2)).every((a) => a === null)).toBe(true);
    // a later sync on device 1 changes nothing either
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(1);
    await expect.poll(() => dbCount(page, 'sessions')).toBe(2);
    await ctx2.close();
  });

  test('a different Google account is not uploaded to until the person signs out and chooses it', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('x1', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    // another account that already has a Vocalotl folder of its own
    m.g.drive('B').files.set('b1', { id: 'b1', name: 'store.json', appProperties: { kind: 'store', id: 'store', rev: '1', storeId: 'someone-else' }, bytes: new Uint8Array() });
    await page.evaluate(() => ((window as never as { __fakeGoogle: { account: string } }).__fakeGoogle.account = 'B'));
    m.g.expireTokens();
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Sign in again to continue');
    await page.getByTestId('sync-signin').click();
    // refused: the sign-in worked (a token is held) but the sync stopped with the reason
    await expect(title(page)).toHaveText('Last sync failed');
    await expect(page.getByTestId('sync-detail')).toContainText('different Google account');
    expect(m.g.drive('B').count('progress')).toBe(0);
    await page.getByTestId('sign-out').click();
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('drive-group')).toBeVisible();
    // "Up to date" can still be the old row while the sync to B runs: wait for the upload itself
    await expect.poll(() => m.g.drive('B').count('progress', false)).toBe(1);
    await expect(title(page)).toHaveText('Up to date');
  });
});

test.describe('view, delete, sign out, reset', () => {
  test('View lists what Drive holds; Download gives a file; Delete removes only the Drive copy (a Drive-only recording asks first)', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('v1', 2, true), sessionOf('v2', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    await page.getByTestId('drive-view').click();
    const items = page.getByTestId('drive-item');
    await expect(items).toHaveCount(3);
    const [dl] = await Promise.all([page.waitForEvent('download'), items.filter({ hasText: 'Recording' }).getByRole('button', { name: /Download/ }).click()]);
    expect(dl.suggestedFilename()).toMatch(/^vocalotl-recording-.*\.wav$/);
    const [dl2] = await Promise.all([page.waitForEvent('download'), items.filter({ hasText: 'Session' }).first().getByRole('button', { name: /Download/ }).click()]);
    expect(dl2.suggestedFilename()).toMatch(/^vocalotl-session-.*\.json$/);
    // Delete in the list removes the Drive copy only. The recording lives only in Drive (moved): asks first, "gone for good".
    await items.filter({ hasText: 'Recording' }).getByRole('button', { name: /Delete/ }).click();
    const dlg = page.getByTestId('confirm-delete-drive-item');
    await expect(dlg).toContainText('Gone for good');
    await dlg.getByRole('button', { name: 'Cancel' }).click();
    expect(driveFiles('recording', false)).toBe(1); // cancel changes nothing
    await items.filter({ hasText: 'Recording' }).getByRole('button', { name: /Delete/ }).click();
    await dlg.getByRole('button', { name: 'Delete' }).click();
    await expect(items).toHaveCount(2);
    expect(driveFiles('recording', false)).toBe(0);
    expect(driveFiles('progress', false)).toBe(2); // the sessions stay
    // a session: the dialog says it stays on this device; the Drive copy goes
    await items.filter({ hasText: 'Session' }).first().getByRole('button', { name: /Delete/ }).click();
    await expect(dlg).toContainText('Stays on this device.');
    await dlg.getByRole('button', { name: 'Delete' }).click();
    await expect(items).toHaveCount(1);
    expect(driveFiles('progress', false)).toBe(1);
    expect(await dbCount(page, 'sessions')).toBe(2);
    // and a sync does not bring it back or remove the local one
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(1);
    expect(await dbCount(page, 'sessions')).toBe(2);
  });

  test('Delete in the list for a recording that is also on this device says it stays, and keeps the local audio', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('k1', 1, true)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    await seed(page, [sessionOf('k1', 1, true)]); // the audio is on this device again
    expect(await dbCount(page, 'audio')).toBe(1);
    await page.getByTestId('drive-view').click();
    const items = page.getByTestId('drive-item');
    await items.filter({ hasText: 'Recording' }).getByRole('button', { name: /Delete/ }).click();
    await expect(page.getByTestId('confirm-delete-drive-item')).toContainText('Stays on this device.');
    await page.getByTestId('confirm-delete-drive-item').getByRole('button', { name: 'Delete' }).click();
    await expect(items).toHaveCount(1); // the session item remains
    expect(driveFiles('recording', false)).toBe(0);
    expect(await dbCount(page, 'audio')).toBe(1);
    expect(await dbCount(page, 'sessions')).toBe(1);
  });

  test('"Recordings in Google Drive": Delete removes them from Drive and keeps the results', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('r1', 2, true), sessionOf('r2', 1, true)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    expect(driveFiles('recording', false)).toBe(2);
    await page.getByTestId('delete-cloud-recordings').click();
    await page.getByTestId('confirm-delete-cloud').getByRole('button', { name: 'Delete' }).click();
    await expect(toast(page, 'Deleted 2 recordings from Google Drive.')).toBeVisible();
    expect(driveFiles('recording', false)).toBe(0);
    expect(driveFiles('progress', false)).toBe(2);
    expect(await dbCount(page, 'sessions')).toBe(2);
  });

  test('Keep here leaves the old data on this device and never uploads it', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('k1', 1, true)]);
    await page.getByTestId('keep-here').click();
    await expect(page.getByTestId('move-row')).toHaveCount(0);
    await page.getByTestId('sync-now').click();
    await expect(title(page)).toHaveText('Up to date');
    expect(driveFiles('progress', false)).toBe(0);
    expect(driveFiles('recording')).toBe(0);
  });

  test('Sign out revokes the token, hides the Drive group, and leaves what is in Drive alone', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('s1', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    await page.getByTestId('sign-out').click();
    await expect(toast(page, 'Signed out.')).toBeVisible();
    await expect(page.getByTestId('drive-group')).toHaveCount(0);
    await expect(page.getByTestId('sign-in-drive')).toBeVisible();
    expect(await page.evaluate(() => (window as never as { __fakeGoogle: { revoked: string[] } }).__fakeGoogle.revoked)).toEqual(['tok:A:1']);
    expect(driveFiles('progress', false)).toBe(1); // nothing deleted in Drive
    expect(await dbCount(page, 'sessions')).toBe(1);
    expect(await stateOf(page)).toMatchObject({ linked: false, signedOut: true });
    // the next sign-in shows the account chooser again
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('drive-group')).toBeVisible();
    const prompts = await page.evaluate(() => (window as never as { __fakeGoogle: { requests: { prompt: string }[] } }).__fakeGoogle.requests.map((r) => r.prompt));
    expect(prompts).toEqual(['select_account', 'select_account']);
  });

  test('Delete everything with Drive connected: Drive empty, access revoked, this browser reset', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('z1', 2, true), sessionOf('z2', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    expect(m.g.drive('A').files.size).toBeGreaterThan(0);
    await page.getByTestId('delete-everything').click();
    const dialog = page.getByTestId('confirm-wipe');
    await expect(dialog).toContainText('Google Drive');
    await expect(dialog).toContainText('This device: 2 sessions, 1 recording');
    await page.getByTestId('confirm-wipe-type').fill('DELETE');
    await page.getByTestId('confirm-wipe-yes').click();
    await expect(toast(page, /Deleted 2 sessions/)).toBeVisible();
    expect(m.g.drive('A').files.size).toBe(0);
    expect(await page.evaluate(() => (window as never as { __fakeGoogle: { revoked: string[] } }).__fakeGoogle.revoked)).toEqual(['tok:A:1']);
    expect(await stateOf(page)).toBeNull();
    expect(await dbCount(page, 'sessions')).toBe(0);
    await expect(page.getByTestId('drive-group')).toHaveCount(0);
  });

  test('Delete everything without a token signs in first; if Google cannot be reached nothing is deleted', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('w1', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    await page.reload(); // the token is gone
    await expect(title(page)).toHaveText('Sign in again to continue');
    await page.evaluate(() => ((window as never as { __fakeGoogle?: { popup: string } }).__fakeGoogle = { popup: 'closed' } as never));
    await page.getByTestId('delete-everything').click();
    await page.getByTestId('confirm-wipe-type').fill('DELETE');
    await page.getByTestId('confirm-wipe-yes').click();
    await expect(toast(page, 'Sign in with Google to delete your cloud data too. Nothing was deleted.')).toBeVisible();
    expect(await dbCount(page, 'sessions')).toBe(1);
    expect(m.g.drive('A').files.size).toBeGreaterThan(0);
    // now it can sign in: everything goes
    await page.evaluate(() => ((window as never as { __fakeGoogle: { popup: string } }).__fakeGoogle.popup = 'ok'));
    await page.getByTestId('delete-everything').click();
    await page.getByTestId('confirm-wipe-type').fill('DELETE');
    await page.getByTestId('confirm-wipe-yes').click();
    await expect(toast(page, /Deleted 1 session/)).toBeVisible();
    expect(m.g.drive('A').files.size).toBe(0);
    expect(await dbCount(page, 'sessions')).toBe(0);
  });

  test('a failed delete in Drive keeps the link and says how many files are left; no revoke', async ({ page }) => {
    await signInOnSettings(page, [sessionOf('f1', 1)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    m.g.fail({ when: 'DELETE', status: 403, times: Infinity });
    await page.getByTestId('delete-everything').click();
    await page.getByTestId('confirm-wipe-type').fill('DELETE');
    await page.getByTestId('confirm-wipe-yes').click();
    await expect(toast(page, /Some files were not deleted/)).toBeVisible();
    expect(await page.evaluate(() => (window as never as { __fakeGoogle: { revoked: string[] } }).__fakeGoogle.revoked)).toEqual([]);
    expect((await stateOf(page)).linked).toBe(true);
  });
});

test.describe('safety', () => {
  test('inside a frame Sign in is off', async ({ page }) => {
    // a page that frames Vocalotl (no policy of its own, as a hostile site would have)
    await page.route(`${ORIGIN}/__parent`, (r) =>
      r.fulfill({ contentType: 'text/html', body: `<iframe id="f" src="${ORIGIN}/#/settings" style="width:1000px;height:900px"></iframe>` }),
    );
    await page.goto(`${ORIGIN}/__parent`);
    const frame = page.frameLocator('#f');
    await expect(frame.getByTestId('sign-in-drive')).toBeDisabled();
    await expect(frame.getByText('Open Vocalotl in its own tab to sign in.')).toBeVisible();
    expect(m.gisLoads()).toBe(0);
  });

  test('the Drive states pass the accessibility check, with the Drive group and the sign-in row', async ({ page }) => {
    await page.goto('./');
    await openSettings(page);
    const check = async (where: string) => {
      const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze();
      expect(r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([]);
    };
    await check('signed out');
    await page.getByTestId('sign-in-drive').click();
    await expect(page.getByTestId('drive-group')).toBeVisible();
    await check('signed in');
    await page.getByTestId('drive-view').click();
    await expect(page.getByTestId('drive-empty')).toBeVisible();
    await check('view empty');
    for (const w of [390, 1440]) {
      await page.setViewportSize({ width: w, height: 900 });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, `overflow at ${w}`).toBeLessThanOrEqual(0);
    }
  });
});

// ---- Drive card states (docs/design/mockups/settings-drive.html, trimmed) and immediate sync (owner round 2)
const SHOTS = process.env.CLAIMS_SHOTS;
async function a11y(page: Page, where: string) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze();
  expect(r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([]);
  const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(over, `${where}: overflow`).toBeLessThanOrEqual(0);
}
async function snap(page: Page, name: string, w: number, scheme: string) {
  if (SHOTS && w === 390 && scheme === 'light') {
    mkdirSync(SHOTS, { recursive: true });
    await page.screenshot({ path: `${SHOTS}/drive-${name}-390.png`, fullPage: true });
  }
}

test.describe('Drive card states', () => {
  for (const w of [390, 1440]) {
    for (const scheme of ['light', 'dark'] as const) {
      test(`states at ${w} px, ${scheme}`, async ({ page }) => {
        test.setTimeout(240_000);
        await page.setViewportSize({ width: w, height: 900 });
        await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
        const rows = Array.from({ length: 8 }, (_, i) => sessionOf(`d${i}`, 8 - i, i === 0));
        await signInOnSettings(page, rows);
        await page.getByTestId('move').click();
        await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();

        // list: newest first, count and size, 6 shown and "Show 3 more" (8 sessions + 1 recording)
        await page.getByTestId('drive-view').click();
        await expect(page.getByTestId('drive-item')).toHaveCount(6);
        await expect(page.getByTestId('drive-list-head')).toContainText('9 ·');
        await expect(page.getByTestId('drive-more')).toHaveText('Show 3 more');
        await expect(page.getByTestId('drive-item').first()).toContainText('Session');
        await a11y(page, 'list');
        await snap(page, 'list', w, scheme);
        await page.getByTestId('drive-more').click();
        await expect(page.getByTestId('drive-item')).toHaveCount(9);

        // delete confirm: short, says the copy stays
        await page.getByTestId('drive-item').first().getByRole('button', { name: /Delete/ }).click();
        const dlg = page.getByTestId('confirm-delete-drive-item');
        await expect(dlg).toContainText('Delete from Drive?');
        await expect(dlg).toContainText('Stays on this device.');
        await a11y(page, 'confirm');
        await snap(page, 'confirm', w, scheme);
        await dlg.getByRole('button', { name: 'Cancel' }).click();
        expect(driveFiles('progress', false)).toBe(8);

        // loading
        await page.route('https://www.googleapis.com/**', async (r) => {
          await new Promise((ok) => setTimeout(ok, 1500));
          await r.fallback();
        });
        await page.getByTestId('drive-refresh').click();
        await expect(page.getByTestId('drive-loading')).toBeVisible();
        await a11y(page, 'loading');
        await snap(page, 'loading', w, scheme);
        await expect(page.getByTestId('drive-loading')).toHaveCount(0);
        await page.unroute('https://www.googleapis.com/**');

        // error with Retry
        m.g.fail({ when: 'GET', status: 403, reason: 'forbidden', times: 50 });
        await page.getByTestId('drive-refresh').click();
        await expect(page.getByTestId('drive-error')).toBeVisible();
        await a11y(page, 'error');
        await snap(page, 'error', w, scheme);
        m.g.faults.length = 0;
        await page.getByTestId('drive-retry').click();
        await expect(page.getByTestId('drive-item').first()).toBeVisible();
        await page.getByTestId('drive-view').click(); // Hide

        // conflict notice: names the item, Got it
        await patchRow(page, 'd1', { fileName: 'here.wav' });
        const f = m.g.drive('A').props('progress', 'd1')!;
        const row = JSON.parse(new TextDecoder().decode(f.bytes));
        f.bytes = new TextEncoder().encode(JSON.stringify({ ...row, fileName: 'there.wav' }));
        f.appProperties = { ...f.appProperties, rev: '2' };
        await page.getByTestId('sync-now').click();
        const note = page.getByTestId('drive-conflict');
        await expect(note).toContainText('1 changed on two devices');
        await expect(note).toContainText('Session');
        await a11y(page, 'conflict');
        await snap(page, 'conflict', w, scheme);
        await note.getByRole('button', { name: 'Got it' }).click();
        await expect(note).toHaveCount(0);

        // a change waits on this device; after a reload this page holds no token: the chip, then sign-out with items waiting
        await patchRow(page, 'd2', { fileName: 'waiting.wav' });
        await page.reload();
        await expect(page.getByTestId('tap-sync')).toBeVisible();
        await a11y(page, 'chip');
        await snap(page, 'chip', w, scheme);
        await page.getByTestId('sign-out').click();
        const out = page.getByTestId('confirm-sign-out');
        await expect(out).toContainText('1 session waiting');
        await expect(out).toContainText('Stays on this device.');
        await expect(out.getByTestId('so-sync')).toBeVisible();
        await a11y(page, 'sign-out');
        await snap(page, 'signout', w, scheme);
        await out.getByRole('button', { name: 'Cancel' }).click();

        // signed out card
        await page.getByTestId('sign-out').click();
        await page.getByTestId('so-out').click();
        await expect(page.getByTestId('drive-signedout')).toBeVisible();
        await expect(page.getByTestId('signedout-waiting')).toContainText('1 session waiting');
        await a11y(page, 'signed out');
        await snap(page, 'signedout', w, scheme);
      });

      test(`empty at ${w} px, ${scheme}`, async ({ page }) => {
        await page.setViewportSize({ width: w, height: 900 });
        await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
        await signInOnSettings(page, []);
        await page.getByTestId('drive-view').click();
        await expect(page.getByTestId('drive-empty')).toBeVisible();
        await a11y(page, 'empty');
        await snap(page, 'empty', w, scheme);
      });
    }
  }
});

test.describe('immediate sync', () => {
  test('after a reload nothing opens by itself: one chip, a tap signs in and syncs; then visible and online events sync without a tap', async ({ page }) => {
    test.setTimeout(120_000);
    await signInOnSettings(page, [sessionOf('i1', 2)]);
    await page.getByTestId('move').click();
    await expect(toast(page, 'Moved to Google Drive.')).toBeVisible();
    await page.goto('./');
    await page.reload();
    await expect(page.getByTestId('tap-sync')).toBeVisible();
    const before = m.google.length;
    await page.waitForTimeout(600);
    expect(m.google.length).toBe(before); // no popup, no request
    const reqs0 = await page.evaluate(() => (window as never as { __fakeGoogle?: { requests: unknown[] } }).__fakeGoogle?.requests.length ?? 0);
    expect(reqs0).toBe(0);
    await page.getByTestId('tap-sync').click();
    await expect(page.getByTestId('tap-sync')).toHaveCount(0);
    const synced = m.g.log.length;
    // a change made on another device is pulled when the page is visible again (after the 10 s gap) and when online returns
    await page.waitForTimeout(10_500);
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await expect.poll(() => m.g.log.length).toBeGreaterThan(synced);
    const afterVisible = m.g.log.length;
    await page.waitForTimeout(10_500);
    await page.evaluate(() => window.dispatchEvent(new Event('online')));
    await expect.poll(() => m.g.log.length).toBeGreaterThan(afterVisible);
    expect(m.stray).toEqual([]);
  });
});
