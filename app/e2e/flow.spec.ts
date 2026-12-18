import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const fixtureSeconds = (readFileSync(fixture).length - 44) / 32000; // 16 kHz, 16 bit, mono

async function expectResults(page: import('@playwright/test').Page) {
  // the recording is saved and its page is the result: "Your result today" with its storage status line
  await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 90_000 });
  await expect(page).toHaveURL(/#\/session\//);
  await expect(page.getByTestId('session-title')).toHaveText(
    'Your result today',
  );
  await expect(page.getByTestId('storage-status')).toContainText(
    'Recording and results saved to this browser.',
  );
  const hz = Number(
    await page.getByTestId('pitch').locator('.val').textContent(),
  );
  expect(hz).toBeGreaterThan(100);
  expect(hz).toBeLessThan(300);
  await expect(page.getByTestId('resonance')).toContainText(
    /\d+–\d+ %/,
  );
  await expect(page.getByTestId('prediction')).toContainText(
    /not available yet/i,
  );
}

test('uploading a recording gives results, a map and a saved session', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expectResults(page);
  await page.getByTestId('checks-chip').click();
  await expect(page.getByTestId('check-level')).toBeVisible();
  await page.getByTestId('how-measured').locator('summary').click();
  await expect(page.getByText(/still being tested/).first()).toBeVisible();
  // the page has a map preview; the interactive map is one click away, focused on this session
  await expect(
    page.getByRole('img', { name: /Pitch and resonance map/ }),
  ).toBeVisible();
  await page.getByTestId('explore-map').click();
  await expect(page).toHaveURL(/#\/map\?session=/);
  await expect(
    page.getByRole('application', { name: /Pitch and resonance map/ }),
  ).toBeVisible();
  await expect(page.getByTestId('you')).toHaveCount(1);
  await expect(page.getByRole('button', { name: /^LibriSpeech \d/ })).toBeVisible();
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

  // the session is stored, exported, deleted and imported back
  await page.getByRole('link', { name: 'Progress' }).click();
  await expect(page.getByTestId('sessions').locator('li')).toHaveCount(1);
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    (async () => {
      await page.getByRole('link', { name: 'Settings' }).click();
      await page.getByTestId('export').click();
    })(),
  ]);
  await expect(
    page.getByRole('status').filter({ hasText: 'Exported 1 session' }),
  ).toBeVisible();
  await page.getByRole('link', { name: 'Progress' }).first().click();
  const exported = resolve(import.meta.dirname, '../test-results/export.json');
  await download.saveAs(exported);
  await page.getByTestId('row-menu').click();
  await page.getByTestId('delete-session').click();
  await page.getByTestId('confirm-row-yes').click();
  await expect(page.getByTestId('no-sessions')).toBeVisible();
  // import lives on the Settings page
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.getByTestId('import-input').setInputFiles(exported);
  await expect(
    page.getByRole('status').filter({ hasText: 'Imported 1 new session' }),
  ).toBeVisible();
  await page.getByRole('link', { name: 'Progress' }).first().click();
  await expect(page.getByTestId('sessions').locator('li')).toHaveCount(1);
});

test('reference voices play: a dot, then the nearest-voices list, one at a time', async ({ page }) => {
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expectResults(page);
  const near = page.getByRole('region', { name: 'Voices near you' });
  await near.locator('summary').click(); // the list is a closed disclosure
  const buttons = near.getByRole('button', { name: /^Play voice/ });
  await expect(buttons).toHaveCount(5);

  // a clip loads only when played: no clip request before the first play
  const clipRequests: string[] = [];
  page.on(
    'request',
    (r) => /\/clips\//.test(r.url()) && clipRequests.push(r.url()),
  );
  expect(clipRequests).toEqual([]);

  // the list on the page: play the first, then the second: the first stops
  const first = near.getByRole('button').nth(0);
  const second = near.getByRole('button').nth(1);
  await first.click();
  await expect(first).toHaveAttribute('data-state', 'playing', {
    timeout: 20_000,
  });
  await second.click();
  await expect(second).toHaveAttribute('data-state', 'playing', {
    timeout: 20_000,
  });
  await expect(first).toHaveAttribute('data-state', 'idle');
  await expect(page.getByRole('alert')).toHaveCount(0);
  // the map, opened from the page: keyboard: step to a voice with Shift+arrow (until one has a clip), play it with Enter; the panel shows its button
  await page.getByTestId('explore-map').click();
  await page.getByRole('application').focus();
  const tip = page.getByRole('complementary', { name: 'Selected voice' });
  for (
    let i = 0;
    i < 40 && !(await tip.getByRole('button', { name: /^Play voice/ }).count());
    i++
  )
    await page.keyboard.press('Shift+ArrowRight');
  await expect(
    tip.getByRole('button', { name: /^Play voice/ }).first(),
  ).toBeVisible();
  const reply = page.waitForResponse((r) =>
    /\/clips\/(webm|m4a)\/.+\.(webm|m4a)$/.test(r.url()),
  );
  await page.keyboard.press('Enter');
  expect([200, 206]).toContain((await reply).status());
  await expect(
    tip.getByRole('button', { name: /voice:/ }).first(),
  ).toHaveAttribute('data-state', 'playing');
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(
    tip.getByRole('button', { name: /^Stop voice/ }).first(),
  ).toBeVisible();

  expect(problems).toEqual([]);
});

test('microphone flow: sound check, reading, results (fake device plays the fixture)', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const t0 = Date.now(); // the fake device starts the file when the microphone opens
  await expect(page.getByTestId('phase')).toBeVisible();
  await expect(
    page.getByTestId('check-result'),
  ).toBeVisible({ timeout: 30_000 });
  // The fixture is 16 kHz: above 8 kHz the capture is empty, which the band-limit check must report, and nothing else.
  await expect(page.getByTestId('problems').locator('li')).toHaveCount(1);
  await expect(page.getByTestId('problems')).toContainText(
    'does not pick up high sounds',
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
