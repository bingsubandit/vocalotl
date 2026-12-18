// Offline core use after assets load (docs/plan.md; QA B1). The page is loaded, the preload has finished, the network is
// cut, and only then is anything recorded: no earlier analysis warms the worker.
import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { installFakeVoice } from './support/fakeVoice';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const fixtureSeconds = (readFileSync(fixture).length - 44) / 32000;

function watch(context: BrowserContext) {
  const seen: { url: URL; method: string }[] = [];
  context.on('request', (r) => {
    if (/^https?:/.test(r.url())) seen.push({ url: new URL(r.url()), method: r.method() });
  });
  return seen;
}

async function preloaded(page: Page) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.waitForFunction(
    () => (window as unknown as { __preload?: unknown }).__preload,
    null,
    { timeout: 30_000 },
  );
  const r = await page.evaluate(
    () => (window as unknown as { __preload: { bytes: number; ready: boolean } }).__preload,
  );
  console.log(`preloaded: ${r.bytes} bytes (${(r.bytes / 1e6).toFixed(2)} MB)`);
  expect(r.ready).toBe(true);
  expect(r.bytes).toBeGreaterThan(1_000_000);
  expect(r.bytes).toBeLessThan(5_000_000); // phones: the whole preload stays a few MB
  return r;
}

test('after the preload, offline: record with the microphone and get a full result, no request', async ({
  page,
  context,
}) => {
  test.setTimeout(240_000);
  const seen = watch(context);
  await preloaded(page);
  await context.setOffline(true);
  const mark = seen.length;

  await page.getByTestId('start-mic').click();
  const t0 = Date.now();
  await expect(page.getByTestId('check-result')).toBeVisible({ timeout: 30_000 });
  await page.getByTestId('continue').click();
  await page.getByTestId('start-reading').click();
  await page.waitForTimeout(Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()));
  await page.getByTestId('stop-reading').click();
  await expect(page.getByTestId('session-title')).toHaveText('Your result today', { timeout: 90_000 });
  await expect(page.getByTestId('pitch')).toBeVisible();
  await expect(page.getByText(/could not start/i)).toHaveCount(0);

  // a second recording in the same visit works offline too
  await page.goto('./#/');
  await page.getByTestId('start-mic').click();
  await expect(
    page.getByTestId('check-result').or(page.getByTestId('start-reading')),
  ).toBeVisible({ timeout: 30_000 });

  expect(seen.slice(mark).map((r) => `${r.method} ${r.url}`)).toEqual([]);
});

test('after the preload, offline: a chosen file is analysed, no request', async ({ page, context }) => {
  test.setTimeout(240_000);
  const seen = watch(context);
  await preloaded(page);
  await context.setOffline(true);
  const mark = seen.length;
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 90_000 });
  expect(seen.slice(mark).map((r) => `${r.method} ${r.url}`)).toEqual([]);
});

test('after the preload, offline: live pitch practice reads the voice, no request', async ({ page, context }) => {
  const seen = watch(context);
  const voice = await installFakeVoice(page);
  await preloaded(page);
  await context.setOffline(true);
  const mark = seen.length;
  await page.goto('./#/practice/live');
  await expect(page.getByTestId('live-start')).toBeVisible();
  await page.getByTestId('live-start').click();
  await voice.set(190);
  await expect(page.getByTestId('voiced-on')).toBeVisible({ timeout: 10_000 });
  await expect
    .poll(async () => Number((await page.getByTestId('pitch-hz').innerText()).replace(/[^\d]/g, '') || 0), {
      timeout: 5000,
    })
    .toBeGreaterThan(186);
  await page.getByTestId('live-stop').click();
  expect(seen.slice(mark).map((r) => `${r.method} ${r.url}`)).toEqual([]);
});
