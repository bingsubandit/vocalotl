import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// Storage settings, step 1 (docs/design/storage-architecture.md): "Before you record" on the first visit, the one-time
// the save rules (no audio is written unless Keep recordings is on).
// These specs start from an empty browser, not the seeded settings of playwright.config.ts.
test.use({ storageState: { cookies: [], origins: [] } });

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const fixtureSeconds = (readFileSync(fixture).length - 44) / 32000;

async function axe(page: Page, where: string) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'])
    .analyze();
  expect(
    r.violations.map(
      (v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
    ),
  ).toEqual([]);
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

const count = (page: Page, store: 'sessions' | 'audio') =>
  page.evaluate(
    (name) =>
      new Promise<number>((ok, fail) => {
        const open = indexedDB.open('vocalotl');
        open.onerror = () => fail(open.error);
        open.onsuccess = () => {
          const db = open.result;
          if (!db.objectStoreNames.contains(name)) {
            db.close();
            return ok(0);
          }
          const c = db.transaction(name).objectStore(name).count();
          c.onsuccess = () => {
            db.close();
            ok(c.result);
          };
        };
      }),
    store,
  );

const settingsOf = (page: Page) =>
  page.evaluate(() =>
    JSON.parse(localStorage.getItem('vocalotl-storage') ?? 'null'),
  );

/// Press Record on Home and land on "Before you record".
async function openFirstUse(page: Page) {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await expect(
    page.getByRole('heading', { level: 1, name: 'Before you record' }),
  ).toBeVisible();
}

async function takeAndAnalyse(page: Page, passed?: { t0: number }) {
  const t0 = passed?.t0 ?? Date.now();
  if (!passed) {
    await expect(
      page.getByTestId('check-result'),
    ).toBeVisible({
      timeout: 30_000,
    });
    await page.getByTestId('continue').click();
  }
  await page.getByTestId('start-reading').click();
  await page.waitForTimeout(
    Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()),
  );
  await page.getByTestId('stop-reading').click();
  await expect(page.getByTestId('session-title')).toHaveText(
    'Your result today',
    {
      timeout: 90_000,
    },
  );
}

test.describe('first use: Before you record', () => {
  test('comes before the sound check, with the defaults and the stepper of its mockup', async ({ page }) => {
    await openFirstUse(page);
    const steps = page.getByRole('list', { name: 'Steps' });
    await expect(steps.locator('li.st')).toHaveText([
      /Before you start/,
      /Sound check/,
      /Read/,
    ]);
    await expect(steps.locator('[aria-current="step"]')).toContainText(
      'Before you start',
    );
    await expect(
      page.getByText('Analysis happens on this device.'),
    ).toBeVisible();
    await expect(
      page.getByText('The microphone is used only while you record.'),
    ).toBeVisible();
    await expect(page.getByRole('heading', { level: 2 })).toHaveText([
      'Keep recordings',
      'Keep progress',
      'Where to store',
    ]);
    await expect(
      page.getByRole('switch', { name: 'Keep recordings' }),
    ).not.toBeChecked();
    await expect(
      page.getByRole('switch', { name: 'Keep progress' }),
    ).toBeChecked();
    await expect(
      page.getByRole('radio', { name: /This browser/ }),
    ).toBeChecked();
    await expect(page.getByText('Cloud storage')).toHaveCount(0); // Drive is behind a flag, off in this build
    await expect(page.getByRole('link', { name: 'Settings' })).toBeVisible();
    expect(await settingsOf(page)).toBeNull(); // nothing is stored until Continue
  });

  test('the place is dimmed, with its reason, only while both switches are off', async ({ page }) => {
    await openFirstUse(page);
    const card = page.getByTestId('where-card');
    const radio = page.getByRole('radio', { name: /This browser/ });
    await expect(radio).toBeEnabled();
    await page.getByRole('switch', { name: 'Keep progress' }).click();
    await expect(
      page.getByText('Turn on Keep recordings or Keep progress first.'),
    ).toBeVisible();
    await expect(card).toHaveClass(/off/);
    await expect(radio).toBeDisabled();
    await page.getByRole('switch', { name: 'Keep recordings' }).click();
    await expect(card).not.toHaveClass(/off/);
    await expect(radio).toBeEnabled();
  });

  test('Continue stores the choices, opens the sound check and never shows the screen again', async ({ page }) => {
    await openFirstUse(page);
    await page.getByRole('switch', { name: 'Keep recordings' }).click();
    await page.getByTestId('first-use-continue').click();
    await expect(page.getByTestId('phase')).toBeVisible();
    expect(await settingsOf(page)).toEqual({
      keepRecordings: true,
      keepProgress: true,
      destinationId: 'browser',
      introduced: true,
    });
    await page.reload();
    await page.getByTestId('start-mic').click();
    await expect(page.getByTestId('phase')).toBeVisible(); // straight to the sound check
  });

  test('Back returns to Home without asking for the microphone', async ({ page }) => {
    await openFirstUse(page);
    await page.getByRole('button', { name: 'Back' }).click();
    await expect(page.getByTestId('start-mic')).toBeVisible();
    expect(await settingsOf(page)).toBeNull();
  });

  for (const [name, width, height] of [
    ['1440', 1440, 900],
    ['390', 390, 844],
  ] as const)
    for (const scheme of ['light', 'dark'] as const)
      test(`axe clean at ${name} px, ${scheme}, with the switches on and off`, async ({ page }) => {
        await page.setViewportSize({ width, height });
        await page.emulateMedia({ colorScheme: scheme });
        await openFirstUse(page);
        await axe(page, `first use ${name} ${scheme}`);
        await page.getByRole('switch', { name: 'Keep progress' }).click();
        await axe(page, `first use dimmed ${name} ${scheme}`);
      });
});

test.describe('what a take stores', () => {
  test('with Keep recordings off, no audio is written; the result is still saved', async ({ page }) => {
    test.setTimeout(300_000);
    await openFirstUse(page); // defaults: recordings off, progress on
    await page.getByTestId('first-use-continue').click();
    await takeAndAnalyse(page);
    expect(await count(page, 'sessions')).toBe(1);
    expect(await count(page, 'audio')).toBe(0);
  });

  test('with Keep recordings on, the recording is stored with the result', async ({ page }) => {
    test.setTimeout(300_000);
    await openFirstUse(page);
    await page.getByRole('switch', { name: 'Keep recordings' }).click();
    await page.getByTestId('first-use-continue').click();
    await takeAndAnalyse(page);
    expect(await count(page, 'sessions')).toBe(1);
    expect(await count(page, 'audio')).toBe(1);
  });

  test('with Keep progress off too, nothing is written; the result lives in memory and is gone after a reload', async ({ page }) => {
    test.setTimeout(300_000);
    await openFirstUse(page);
    await page.getByRole('switch', { name: 'Keep progress' }).click();
    await page.getByTestId('first-use-continue').click();
    await takeAndAnalyse(page);
    await expect(page.getByTestId('storage-status')).toContainText(
      'Nothing from this session is saved.',
    );
    expect(await count(page, 'sessions')).toBe(0);
    expect(await count(page, 'audio')).toBe(0);
    await page.reload();
    await expect(page.getByTestId('start-mic')).toBeVisible();
    expect(await count(page, 'sessions')).toBe(0);
  });
});

// Step 2: the sound-check switch "Save this session" and the status line on the result, with Delete and Undo.
async function withSettings(
  page: Page,
  keepRecordings: boolean,
  keepProgress: boolean,
) {
  await page.goto('./');
  await page.evaluate(
    (s) => localStorage.setItem('vocalotl-storage', JSON.stringify(s)),
    {
      keepRecordings,
      keepProgress,
      destinationId: 'browser',
      introduced: true,
    },
  );
  await page.reload();
  await expect(page.getByTestId('start-mic')).toBeVisible();
}
async function uploadFixture(page: Page) {
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('session-title')).toHaveText(
    'Your result today',
    {
      timeout: 90_000,
    },
  );
}
const status = (page: Page) => page.getByTestId('storage-status');
/** The switch is on the passage screen: skip the sound check to get there. */
async function toPassage(page: Page) {
  await page.getByTestId('skip-check').click();
  await expect(page.getByTestId('start-reading')).toBeVisible();
}
const saveSwitch = (page: Page) =>
  page.getByRole('switch', { name: 'Save this session' });

test.describe('Save this session (passage screen)', () => {
  test('is on by default, and locked with its reason when both settings are off', async ({ page }) => {
    await withSettings(page, false, true);
    await page.getByTestId('start-mic').click();
    await toPassage(page);
    await expect(saveSwitch(page)).toBeChecked();
    await expect(saveSwitch(page)).toBeEnabled();
    await page.getByTestId('focus-close').click();
    await withSettings(page, false, false);
    await page.getByTestId('start-mic').click();
    await toPassage(page);
    await expect(saveSwitch(page)).not.toBeChecked();
    await expect(saveSwitch(page)).toBeDisabled();
    await expect(
      page.getByText('Turn on Keep recordings or Keep progress in Settings.'),
    ).toBeVisible();
  });

  test('off: nothing of the take is written, and the result says so', async ({ page }) => {
    test.setTimeout(300_000);
    await withSettings(page, true, true);
    const t0 = Date.now();
    await page.getByTestId('start-mic').click();
    await toPassage(page);
    await saveSwitch(page).click();
    await expect(saveSwitch(page)).not.toBeChecked();
    await takeAndAnalyse(page, { t0 });
    await expect(status(page)).toContainText(
      'Nothing from this session is saved.',
    );
    await expect(page.getByTestId('status-delete')).toHaveCount(0);
    await expect(page.getByTestId('waveform')).toBeVisible(); // plays from memory
    await expect(page.getByTestId('wave-time')).toContainText('temporary copy');
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [0, 0],
    );
    await page.reload();
    await expect(page.getByTestId('start-mic')).toBeVisible();
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [0, 0],
    );
  });

  test('is on again at the next recording', async ({ page }) => {
    await withSettings(page, true, true);
    await page.getByTestId('start-mic').click();
    await toPassage(page);
    await saveSwitch(page).click();
    await page.getByTestId('focus-close').click(); // before Start nothing is lost, so no question
    await expect(page.getByTestId('start-mic')).toBeVisible();
    await page.getByTestId('start-mic').click();
    await toPassage(page); // the skipped check is not remembered
    await expect(saveSwitch(page)).toBeChecked();
  });

  for (const [name, width, height] of [
    ['1440', 1440, 900],
    ['390', 390, 844],
  ] as const)
    for (const scheme of ['light', 'dark'] as const)
      test(`axe clean at ${name} px, ${scheme}: switch on, off and locked`, async ({ page }) => {
        await page.setViewportSize({ width, height });
        await page.emulateMedia({ colorScheme: scheme });
        await withSettings(page, false, true);
        await page.getByTestId('start-mic').click();
        await toPassage(page);
        await axe(page, `passage on ${name} ${scheme}`);
        await saveSwitch(page).click();
        await axe(page, `passage off ${name} ${scheme}`);
        await page.getByTestId('focus-close').click();
        await withSettings(page, false, false);
        await page.getByTestId('start-mic').click();
        await toPassage(page);
        await axe(page, `passage locked ${name} ${scheme}`);
      });
});

test.describe('status line on the result', () => {
  test('results only: "Results saved to this browser." with a temporary copy of the recording', async ({ page }) => {
    test.setTimeout(200_000);
    await withSettings(page, false, true);
    await uploadFixture(page);
    await expect(status(page)).toContainText('Results saved to this browser.');
    await expect(page.getByTestId('status-delete')).toBeVisible();
    await expect(page.getByTestId('wave-time')).toContainText('temporary copy');
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [1, 0],
    );
  });

  test('recording and results: stored, with Delete; Undo keeps everything; the delete waits for the toast', async ({ page }) => {
    test.setTimeout(200_000);
    await withSettings(page, true, true);
    await uploadFixture(page);
    await expect(status(page)).toContainText(
      'Recording and results saved to this browser.',
    );
    await expect(page.getByTestId('wave-time')).not.toContainText(
      'temporary copy',
    );
    await page.getByTestId('status-delete').click();
    const toast = page
      .getByRole('status')
      .filter({ hasText: 'Session deleted' });
    await expect(toast).toBeVisible();
    await expect(toast.getByRole('button', { name: 'Undo' })).toBeVisible();
    await expect(status(page)).toContainText(
      'Nothing from this session is saved.',
    );
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [1, 1],
    ); // nothing destroyed yet
    await toast.getByRole('button', { name: 'Undo' }).click();
    await expect(toast).toHaveCount(0);
    await expect(status(page)).toContainText(
      'Recording and results saved to this browser.',
    );
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [1, 1],
    );
    // Delete again and let the toast close: now it is gone, and the result stays on screen from memory
    await page.getByTestId('status-delete').click();
    await expect(toast).toBeVisible();
    await expect(toast).toHaveCount(0, { timeout: 15_000 });
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [0, 0],
    );
    await expect(page.getByTestId('pitch')).toBeVisible();
    await expect(status(page)).toContainText(
      'Nothing from this session is saved.',
    );
    await expect(page.getByTestId('waveform')).toBeVisible();
  });

  test('leaving the page right after Delete carries the delete out', async ({ page }) => {
    test.setTimeout(200_000);
    await withSettings(page, true, true);
    await uploadFixture(page);
    await page.getByTestId('status-delete').click();
    await page.getByRole('link', { name: 'Progress' }).first().click();
    await expect(page).toHaveURL(/#\/progress$/);
    await expect.poll(() => count(page, 'sessions')).toBe(0);
    expect(await count(page, 'audio')).toBe(0);
  });

  test('a recording kept without results is a minimal row, listed apart and deletable', async ({ page }) => {
    test.setTimeout(200_000);
    await withSettings(page, true, false);
    await uploadFixture(page);
    await expect(status(page)).toContainText(
      'Recording saved to this browser.',
    );
    await expect(page.getByTestId('wave-time')).not.toContainText(
      'temporary copy',
    );
    expect([await count(page, 'sessions'), await count(page, 'audio')]).toEqual(
      [1, 1],
    );
    const row = await page.evaluate(
      () =>
        new Promise<Record<string, unknown>>((ok) => {
          const open = indexedDB.open('vocalotl');
          open.onsuccess = () => {
            const g = open.result
              .transaction('sessions')
              .objectStore('sessions')
              .getAll();
            g.onsuccess = () => {
              open.result.close();
              ok(g.result[0]);
            };
          };
        }),
    );
    expect(row.recordingOnly).toBe(true);
    expect(row.result).toBeUndefined();
    await page.getByTestId('status-delete').click();
    await page.getByRole('link', { name: 'Progress' }).first().click();
    await expect.poll(() => count(page, 'sessions')).toBe(0);
    expect(await count(page, 'audio')).toBe(0);
  });

  test('"Use a file" before first use shows Before you record first, then analyses the file', async ({ page }) => {
    test.setTimeout(200_000);
    await page.goto('./');
    await page.getByTestId('file-input').setInputFiles(fixture);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Before you record' }),
    ).toBeVisible();
    expect(await count(page, 'sessions')).toBe(0);
    await page.getByTestId('first-use-continue').click();
    await expect(page.getByTestId('session-title')).toHaveText(
      'Your result today',
      {
        timeout: 90_000,
      },
    );
    await expect(status(page)).toContainText('Results saved to this browser.');
    expect(await count(page, 'audio')).toBe(0);
  });

  for (const [name, width, height] of [
    ['1440', 1440, 900],
    ['390', 390, 844],
  ] as const)
    for (const scheme of ['light', 'dark'] as const)
      test(`axe clean at ${name} px, ${scheme}: saved, and after Delete`, async ({ page }) => {
        test.setTimeout(200_000);
        await page.setViewportSize({ width, height });
        await page.emulateMedia({ colorScheme: scheme });
        await withSettings(page, true, true);
        await uploadFixture(page);
        await axe(page, `status saved ${name} ${scheme}`);
        await page.getByTestId('status-delete').click();
        await expect(
          page.getByRole('status').filter({ hasText: 'Session deleted' }),
        ).toBeVisible();
        await page.evaluate(() =>
          Promise.all(document.getAnimations().map((a) => a.finished)),
        ); // axe reads the settled colours
        await axe(page, `status deleted ${name} ${scheme}`);
      });
});
