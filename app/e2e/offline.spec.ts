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

// iOS Safari: a context made outside a tap starts suspended and the page may hold only a few. The recorder's spare context
// is resumed inside the tap, and every context no longer used is closed.
test('audio contexts: resumed inside the tap, never more than 2 open over 10 mic sessions', async ({ page }) => {
  test.setTimeout(240_000);
  await page.addInitScript(() => {
    const w = window as unknown as {
      __ctx: { open: number; max: number; resumes: { active: boolean; state: string }[]; created: { sticky: boolean; state: string }[] };
    };
    w.__ctx = { open: 0, max: 0, resumes: [], created: [] };
    const Orig = window.AudioContext;
    window.AudioContext = class extends Orig {
      constructor(...a: ConstructorParameters<typeof Orig>) {
        super(...a);
        w.__ctx.created.push({ sticky: navigator.userActivation.hasBeenActive, state: this.state });
        w.__ctx.max = Math.max(w.__ctx.max, ++w.__ctx.open);
      }
      close() {
        if (this.state !== 'closed') w.__ctx.open--;
        return super.close();
      }
      resume() {
        w.__ctx.resumes.push({ active: navigator.userActivation.isActive, state: this.state });
        return super.resume();
      }
    } as typeof AudioContext;
  });
  await page.goto('./');
  await page.waitForFunction(() => (window as unknown as { __preload?: unknown }).__preload);
  for (let i = 0; i < 5; i++) {
    // recording: open the mic, leave the sound check
    await page.goto('./#/');
    await page.getByTestId('start-mic').click();
    await expect(page.getByTestId('phase')).toBeVisible();
    await page.getByTestId('focus-close').click();
    const leave = page.getByRole('button', { name: 'Delete and leave' });
    if (await leave.isVisible().catch(() => false)) await leave.click();
    // practice live
    await page.goto('./#/practice/live');
    await page.getByTestId('live-start').click();
    await expect(page.getByTestId('live-state')).toHaveText('Listening');
    await page.getByTestId('live-stop').click();
    await page.getByRole('button', { name: 'Close' }).click();
  }
  // Contexts close asynchronously, and under load the last close can land late: poll for the final count (the limit itself is
  // not relaxed); `max` and `resumes` only grow, so they are read once the count has settled.
  type Ctx = { open: number; max: number; resumes: { active: boolean; state: string }[]; created: { sticky: boolean; state: string }[] };
  const read = () => page.evaluate(() => (window as unknown as { __ctx: Ctx }).__ctx);
  await expect.poll(async () => (await read()).open, { timeout: 15_000 }).toBeLessThanOrEqual(1);
  const c = await read();
  console.log(`contexts: max open ${c.max}, open now ${c.open}, resumes ${c.resumes.length}, states ${c.resumes.map((r) => r.state[0] + (r.active ? '+' : '-')).join(' ')}`);
  expect(c.max).toBeLessThanOrEqual(2);
  expect(c.open).toBeLessThanOrEqual(1);
  expect(c.resumes.length).toBeGreaterThanOrEqual(10);
  // the first resume of each open happens while the tap's activation is live (the spare starts suspended)
  expect(c.resumes.filter((r) => r.active).length).toBeGreaterThanOrEqual(10);
  // A context made before the page has had any tap starts suspended (Chromium); when the page was activated earlier (under
  // load the preload can come after other input) it starts running, and there is nothing suspended to resume.
  if (c.created.some((x) => !x.sticky)) expect(c.resumes.some((r) => r.state === 'suspended')).toBe(true);
});
