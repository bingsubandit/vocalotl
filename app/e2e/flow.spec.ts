import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const fixtureSeconds = (readFileSync(fixture).length - 44) / 32000; // 16 kHz, 16 bit, mono

async function expectResults(page: import('@playwright/test').Page) {
  const pitch = page.getByTestId('pitch');
  await expect(pitch).toBeVisible({ timeout: 90_000 });
  const hz = Number(
    (await pitch.locator('.num').innerText()).match(/^(\d+) Hz/)![1],
  );
  expect(hz).toBeGreaterThan(100);
  expect(hz).toBeLessThan(300);
  await expect(page.getByTestId('resonance')).toContainText(
    /95% range \d\.\d\d to \d\.\d\d/,
  );
  await expect(page.getByTestId('prediction')).toContainText(/coming soon/i);
}

test('uploading a recording gives results, a map and a saved session', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expectResults(page);
  await page.getByRole('tab', { name: 'Map' }).click();
  await expect(
    page.getByRole('application', { name: /Pitch and resonance map/ }),
  ).toBeVisible();
  await expect(page.getByTestId('you')).toHaveCount(1);
  await expect(page.getByText(/Labelled female \(\d+\)/)).toBeVisible();
  await page.getByRole('application').focus();
  await page.keyboard.press('Home');
  await expect(
    page.getByRole('status').filter({ hasText: 'You:' }),
  ).toContainText('95% range');
  for (const scheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await page.screenshot({
      path: `test-results/map-${scheme}.png`,
      fullPage: true,
    });
  }
  await page.screenshot({ path: 'test-results/upload-map.png' });
  await page.getByRole('tab', { name: /Recording checks/ }).click();
  await expect(page.getByText(/provisional/).first()).toBeVisible();

  // the session is stored, exported, deleted and imported back
  await page.getByRole('button', { name: 'Your sessions' }).click();
  await expect(page.getByTestId('sessions').locator('li')).toHaveCount(1);
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: /Export sessions/ }).click(),
  ]);
  const exported = resolve(import.meta.dirname, '../test-results/export.json');
  await download.saveAs(exported);
  await page.getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByTestId('no-sessions')).toBeVisible();
  await page.getByTestId('import-input').setInputFiles(exported);
  await expect(page.getByTestId('sessions').locator('li')).toHaveCount(1);
  await expect(
    page.getByRole('status').filter({ hasText: 'Imported 1 new session' }),
  ).toBeVisible();
});

test('microphone flow: sound check, reading, results (fake device plays the fixture)', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const t0 = Date.now(); // the fake device starts the file when the microphone opens
  await page.getByTestId('run-check').click();
  await expect(page.getByTestId('phase')).toBeVisible();
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
  // The fixture is 16 kHz: above 8 kHz the capture is empty, which the band-limit check must report, and nothing else.
  await expect(page.getByTestId('problems').locator('li')).toHaveCount(1);
  await expect(page.getByTestId('problems')).toContainText(
    'cuts off high sounds',
  );
  await page.getByTestId('continue').click();
  await expect(page.getByTestId('passage')).toContainText(
    'When the sunlight strikes raindrops',
  );
  await page.getByTestId('start-reading').click();
  await page.waitForTimeout(
    Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()),
  );
  await page.getByTestId('stop-reading').click();
  await expectResults(page);
  await page.screenshot({ path: 'test-results/mic-results.png' });
});
