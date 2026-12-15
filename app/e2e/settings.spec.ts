import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

// Settings (design v3 step 7): theme, what is stored, export and import, delete recordings only, delete everything.
const DAY = 86_400_000;
const sessionOf = (id: string, daysAgo: number, withAudio: boolean) => ({
  id,
  createdAt: new Date(Date.now() - daysAgo * DAY).toISOString(),
  source: 'file',
  device: { userAgent: 'seed', sampleRate: 16000 },
  appVersion: '0.1.0',
  methodVersion: 2,
  scaleCriterion: 'fuse',
  audio: withAudio ? { rate: 16000, samples: 16000, bytes: 32000 } : undefined,
  result: {
    cues: {
      f0MedianHz: 190,
      f0MedianCi: [184, 196],
      scale: 1,
      scaleCi: [0.97, 1.03],
      f0P90Hz: 260,
      f0SdSt: 3,
      f0VoicedSeconds: 25,
      ceilingHz: 5000,
      vowelTokens: 50,
    },
    passage: {
      durationS: 60,
      wordsInScript: 100,
      wordsFound: 100,
      garbageFrac: 0,
      creakFrac: 0,
      vowelConfMean: 0.9,
      vowelIntervals: 60,
      vowelTokens: 50,
      snrDb: 30,
      clipFrac: 0,
    },
    checks: { findings: [] },
    flags: [],
  },
});

/// Two sessions with a recording, one without, in the app's own database; then the Settings page.
async function seedThree(page: Page) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.evaluate(
    async (sessions) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok, fail) => {
        open.onsuccess = () => ok(open.result);
        open.onerror = () => fail(open.error);
      });
      const tx = db.transaction(['sessions', 'audio'], 'readwrite');
      for (const s of sessions) {
        tx.objectStore('sessions').put(s);
        if (s.audio)
          tx.objectStore('audio').put({
            id: s.id,
            rate: 16000,
            pcm: new Int16Array(16000),
          });
      }
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    [
      sessionOf('a', 3, true),
      sessionOf('b', 2, true),
      sessionOf('c', 1, false),
    ],
  );
  await page.goto('./#/settings');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Settings');
}
const summary = (page: Page) => page.getByTestId('storage-summary');
const toast = (page: Page, text: string) =>
  page.getByRole('status').filter({ hasText: text });
const themeButton = (page: Page, name: string) =>
  page.getByRole('group', { name: 'Theme' }).getByRole('button', { name });

test('theme: Dark and Light apply at once, are remembered, System follows the device', async ({ page }) => {
  await page.goto('./#/settings');
  await expect(themeButton(page, 'System')).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await themeButton(page, 'Dark').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.getByText('Always dark')).toBeVisible();
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(themeButton(page, 'Dark')).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await themeButton(page, 'Light').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await themeButton(page, 'System').click();
  await expect(page.locator('html')).not.toHaveAttribute('data-theme');
  await expect(page.getByText('Same as your device')).toBeVisible();
});

test('delete choices: the recording count and size come from what is stored', async ({ page }) => {
  await seedThree(page);
  await expect(summary(page)).toContainText(/2 recordings,\s+6\d KB/); // 2 x 32 000 bytes
  await expect(page.getByTestId('method-ok')).toBeVisible();
});

test('export: with and without recordings; nothing to export says so', async ({ page }) => {
  await page.goto('./#/settings');
  await expect(summary(page)).toContainText('0 recordings');
  await page.getByTestId('export').click();
  await expect(
    toast(page, 'There are no sessions to export yet'),
  ).toBeVisible();

  await seedThree(page);
  const exported = async (withRecordings: boolean) => {
    const sw = page.getByRole('switch', { name: 'Include recordings' });
    if ((await sw.isChecked()) !== withRecordings) await sw.click();
    const [d] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('export').click(),
    ]);
    expect(d.suggestedFilename()).toMatch(
      /^vocalotl-sessions-\d{4}-\d\d-\d\d\.json$/,
    );
    return JSON.parse(readFileSync(await d.path(), 'utf8')) as {
      sessions: unknown[];
      recordings?: Record<string, unknown>;
    };
  };
  const full = await exported(true);
  expect(full.sessions).toHaveLength(3);
  expect(Object.keys(full.recordings ?? {}).sort()).toEqual(['a', 'b']);
  await expect(
    toast(page, 'Exported 3 sessions with recordings'),
  ).toBeVisible();
  const plain = await exported(false);
  expect(plain.sessions).toHaveLength(3);
  expect(plain.recordings).toBeUndefined();
});

test('delete recordings only: asks first, a cancel changes nothing, the sessions stay', async ({ page }) => {
  await seedThree(page);
  await page.getByTestId('delete-recordings').click();
  const dlg = page.getByTestId('confirm-delete');
  await expect(dlg).toContainText('2 recordings');
  await dlg.getByRole('button', { name: 'Cancel' }).click();
  await expect(dlg).toBeHidden();
  await expect(summary(page)).toContainText('2 recordings');

  await page.getByTestId('delete-recordings').click();
  await page.getByTestId('confirm-delete-yes').click();
  await expect(toast(page, 'Deleted 2 recordings')).toBeVisible();
  await expect(summary(page)).toContainText('0 recordings');
  // the numbers are still there, the recordings are gone
  await page.getByRole('link', { name: 'Progress' }).first().click();
  await expect(page.getByTestId('session-row')).toHaveCount(3);
  await expect(page.getByTestId('has-recording')).toHaveCount(0);
});

test('delete everything: asks first, a cancel changes nothing, then sessions and recordings are gone', async ({ page }) => {
  await seedThree(page);
  await page.getByTestId('delete-everything').click();
  const dlg = page.getByTestId('confirm-wipe');
  await expect(dlg).toContainText('This device: 3 sessions, 2 recordings');
  await dlg.getByRole('button', { name: 'Cancel' }).click();
  await expect(summary(page)).toContainText('2 recordings');

  await page.getByTestId('delete-everything').click();
  await page.getByTestId('confirm-wipe-type').fill('DELETE');
  await page.getByTestId('confirm-wipe-yes').click();
  await expect(
    toast(page, 'Deleted 3 sessions and all recordings'),
  ).toBeVisible();
  await expect(summary(page)).toContainText('0 recordings');
  await page.getByRole('link', { name: 'Progress' }).first().click();
  await expect(page.getByTestId('no-sessions')).toBeVisible();
  await page.reload();
  await expect(page.getByTestId('no-sessions')).toBeVisible(); // gone from the database, not only from the screen
});

test('import: an export file brings the sessions back', async ({ page }) => {
  await seedThree(page);
  await page.getByRole('switch', { name: 'Include recordings' }).click();
  const [d] = await Promise.all([
    page.waitForEvent('download'),
    page.getByTestId('export').click(),
  ]);
  const file = await d.path();
  await page.getByTestId('delete-everything').click();
  await page.getByTestId('confirm-wipe-type').fill('DELETE');
  await page.getByTestId('confirm-wipe-yes').click();
  await expect(summary(page)).toContainText('0 recordings');
  await page.getByTestId('import-input').setInputFiles(file);
  await expect(
    toast(page, 'Imported 3 new sessions with recordings'),
  ).toBeVisible();
  await expect(summary(page)).toContainText('2 recordings');
});

test('measurement: an older session is flagged here, with a way to update it', async ({ page }) => {
  await seedThree(page);
  await page.evaluate(async () => {
    const open = indexedDB.open('vocalotl');
    const db = await new Promise<IDBDatabase>(
      (ok) => (open.onsuccess = () => ok(open.result)),
    );
    const tx = db.transaction('sessions', 'readwrite');
    const st = tx.objectStore('sessions');
    const s = await new Promise<{ methodVersion?: number }>((ok) => {
      const r = st.get('a');
      r.onsuccess = () => ok(r.result);
    });
    st.put({ ...s, methodVersion: 0 });
    await new Promise((ok) => (tx.oncomplete = ok));
    db.close();
  });
  await page.reload();
  await expect(page.getByTestId('method-outdated')).toContainText(
    '1 session on an older version',
  );
  await expect(page.getByTestId('settings-recompute')).toBeVisible();
});

for (const width of [390, 800, 1440]) {
  test(`layout at ${width} px: no horizontal overflow, every control reachable and at least 44 px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await seedThree(page);
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
    for (const t of [
      'export',
      'import',
      'delete-recordings',
      'delete-everything',
    ]) {
      await expect(page.getByTestId(t)).toBeVisible();
      const b = (await page.getByTestId(t).boundingBox())!;
      expect(b.height).toBeGreaterThanOrEqual(43.5);
      expect(b.x + b.width).toBeLessThanOrEqual(width);
    }
  });
}

for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`axe: Settings with data and an open confirmation at ${width} px, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme: scheme });
      await seedThree(page);
      await expect(summary(page)).toContainText('2 recordings');
      const run = () =>
        new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
      expect((await run()).violations.map((v) => v.id)).toEqual([]);
      await page.getByTestId('delete-everything').click();
      await expect(page.getByTestId('confirm-wipe')).toBeVisible();
      // axe reads colours: let the dialog's fade-in finish first
      await page.evaluate(() =>
        Promise.all(
          document.getAnimations().map((a) => a.finished.catch(() => null)),
        ),
      );
      expect((await run()).violations.map((v) => v.id)).toEqual([]);
    });
  }
}

test("delete everything is a full reset: targets, theme, microphone, listening ratings and sessions go, another site's data stays, a second open tab agrees", async ({ page, context }) => {
  await seedThree(page);
  // the rest of what Vocalotl keeps: targets, theme, microphone, listening ratings; and data that is not ours
  await page.evaluate(async () => {
    localStorage.setItem(
      'vocalotl-targets',
      '{"pitch":[160,220],"scale":null}',
    );
    localStorage.setItem('vocalotl-theme', 'dark');
    localStorage.setItem('vocalotl-mic', 'some-device');
    localStorage.setItem('other-site-key', 'keep');
    await new Promise<void>((ok, fail) => {
      const open = indexedDB.open('vocalotl-listening', 1);
      open.onupgradeneeded = () => open.result.createObjectStore('state');
      open.onsuccess = () => {
        const tx = open.result.transaction('state', 'readwrite');
        tx.objectStore('state').put(
          { seed: 1, startedAt: 'x', ratings: {} },
          'v1',
        );
        tx.oncomplete = () => {
          open.result.close();
          ok();
        };
      };
      open.onerror = () => fail();
    });
    await new Promise<void>((ok, fail) => {
      const open = indexedDB.open('other-app', 1);
      open.onupgradeneeded = () => open.result.createObjectStore('kv');
      open.onsuccess = () => {
        const tx = open.result.transaction('kv', 'readwrite');
        tx.objectStore('kv').put('keep', 'k');
        tx.oncomplete = () => {
          open.result.close();
          ok();
        };
      };
      open.onerror = () => fail();
    });
  });
  const second = await context.newPage();
  await second.goto('./#/progress');
  await expect(second.getByTestId('session-row')).toHaveCount(3);

  await page.getByTestId('delete-everything').click();
  await expect(page.getByTestId('confirm-wipe')).toContainText(
    'This device: 3 sessions, 2 recordings',
  );
  await page.getByTestId('confirm-wipe-type').fill('DELETE');
  await page.getByTestId('confirm-wipe-yes').click();
  await expect(toast(page, 'Deleted 3 sessions')).toBeVisible();

  const left = () =>
    page.evaluate(async () => ({
      keys: Object.keys(localStorage).sort(),
      listening: await new Promise<number>((ok) => {
        const open = indexedDB.open('vocalotl-listening');
        open.onsuccess = () => {
          const c = open.result
            .transaction('state')
            .objectStore('state')
            .count();
          c.onsuccess = () => {
            open.result.close();
            ok(c.result);
          };
        };
      }),
      sessions: await new Promise<number>((ok) => {
        const open = indexedDB.open('vocalotl');
        open.onsuccess = () => {
          const t = open.result.transaction(['sessions', 'audio']);
          const a = t.objectStore('sessions').count();
          const b = t.objectStore('audio').count();
          t.oncomplete = () => {
            open.result.close();
            ok(a.result + b.result);
          };
        };
      }),
      other: await new Promise<unknown>((ok) => {
        const open = indexedDB.open('other-app');
        open.onsuccess = () => {
          const g = open.result.transaction('kv').objectStore('kv').get('k');
          g.onsuccess = () => {
            open.result.close();
            ok(g.result);
          };
        };
      }),
    }));
  expect(await left()).toEqual({
    keys: ['other-site-key'],
    listening: 0,
    sessions: 0,
    other: 'keep',
  });
  await expect(page.locator('html')).not.toHaveAttribute('data-theme', 'dark');

  // after a reload, and in the tab that was open all along
  await page.reload();
  expect(await left()).toEqual({
    keys: ['other-site-key'],
    listening: 0,
    sessions: 0,
    other: 'keep',
  });
  await second.reload();
  await expect(second.getByTestId('no-sessions')).toBeVisible();
  await expect(second.locator('html')).not.toHaveAttribute(
    'data-theme',
    'dark',
  );
  await second.close();
});

// Step 3: the three storage decisions in Settings, and the delete choices.
test.describe('Your data: the three decisions', () => {
  test.use({ storageState: { cookies: [], origins: [] } });
  const stored = (page: Page) =>
    page.evaluate(() =>
      JSON.parse(localStorage.getItem('vocalotl-storage') ?? 'null'),
    );

  test('same decisions as first use, with the same defaults, in the same order', async ({ page }) => {
    await page.goto('./#/settings');
    await expect(
      page.getByRole('heading', {
        level: 2,
        name: /^(Keep recordings|Keep progress|Where to store)$/,
      }),
    ).toHaveText(['Keep recordings', 'Keep progress', 'Where to store']);
    await expect(
      page.getByRole('switch', { name: 'Keep recordings' }),
    ).not.toBeChecked();
    await expect(
      page.getByRole('switch', { name: 'Keep progress' }),
    ).toBeChecked();
    await expect(
      page.getByRole('radio', { name: /This browser/ }),
    ).toBeChecked();
    await expect(page.getByText('Cloud storage')).toHaveCount(0); // behind the cloud flag
  });

  test('a switch is stored at once; turning one off says that saved data stays; both off dims the place', async ({ page }) => {
    await page.goto('./#/settings');
    await page.getByRole('switch', { name: 'Keep recordings' }).click();
    expect(await stored(page)).toMatchObject({
      keepRecordings: true,
      keepProgress: true,
    });
    await expect(toast(page, 'Saved recordings stay')).toHaveCount(0);
    await page.getByRole('switch', { name: 'Keep progress' }).click();
    await expect(
      toast(page, 'Saved results stay until you delete them.'),
    ).toBeVisible();
    await page.getByRole('switch', { name: 'Keep recordings' }).click();
    await expect(
      page.getByText('Turn on Keep recordings or Keep progress first.'),
    ).toBeVisible();
    await expect(page.getByTestId('where-card')).toHaveClass(/off/);
    expect(await stored(page)).toMatchObject({
      keepRecordings: false,
      keepProgress: false,
    });
    await page.reload();
    await expect(
      page.getByRole('switch', { name: 'Keep recordings' }),
    ).not.toBeChecked();
    await expect(
      page.getByRole('switch', { name: 'Keep progress' }),
    ).not.toBeChecked();
  });

  test('turning a switch off deletes nothing', async ({ page }) => {
    await seedThree(page);
    await page.getByRole('switch', { name: 'Keep progress' }).click();
    await expect(summary(page)).toContainText('2 recordings');
    await page.getByRole('link', { name: 'Progress' }).first().click();
    await expect(page.getByTestId('session-row')).toHaveCount(3);
  });

  test('Delete everything needs DELETE typed, then removes the settings too', async ({ page }) => {
    await seedThree(page);
    await page.getByRole('switch', { name: 'Keep recordings' }).click();
    await page.getByTestId('delete-everything').click();
    const yes = page.getByTestId('confirm-wipe-yes');
    await expect(yes).toBeDisabled();
    await page.getByTestId('confirm-wipe-type').fill('delete');
    await expect(yes).toBeDisabled();
    await page.getByTestId('confirm-wipe-type').fill('DELETE');
    await expect(yes).toBeEnabled();
    await yes.click();
    await expect(toast(page, 'Deleted 3 sessions')).toBeVisible();
    expect(await stored(page)).toBeNull();
  });

  test('a recording kept without results is counted, exported and deleted with the recordings', async ({ page }) => {
    await seedThree(page);
    await page.evaluate(async () => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>(
        (ok) => (open.onsuccess = () => ok(open.result)),
      );
      const tx = db.transaction(['sessions', 'audio'], 'readwrite');
      tx.objectStore('sessions').put({
        id: 'solo',
        createdAt: new Date().toISOString(),
        source: 'file',
        device: { userAgent: 'seed', sampleRate: 16000 },
        appVersion: '0.1.0',
        recordingOnly: true,
        durationS: 1,
        audio: { rate: 16000, samples: 16000, bytes: 32000 },
      });
      tx.objectStore('audio').put({
        id: 'solo',
        rate: 16000,
        pcm: new Int16Array(16000),
      });
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    });
    await page.reload();
    await expect(summary(page)).toContainText('3 recordings');
    await page.getByRole('switch', { name: 'Include recordings' }).click();
    const [d] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('export').click(),
    ]);
    const out = JSON.parse(readFileSync(await d.path(), 'utf8')) as {
      sessions: unknown[];
      recordingOnly?: { id: string }[];
      recordings?: Record<string, unknown>;
    };
    expect(out.sessions).toHaveLength(3);
    expect(out.recordingOnly?.map((r) => r.id)).toEqual(['solo']);
    expect(Object.keys(out.recordings ?? {}).sort()).toEqual([
      'a',
      'b',
      'solo',
    ]);
    await page.getByTestId('delete-recordings').click();
    await page.getByTestId('confirm-delete-yes').click();
    await expect(toast(page, 'Deleted 3 recordings')).toBeVisible();
    await expect(summary(page)).toContainText('0 recordings');
  });
});
