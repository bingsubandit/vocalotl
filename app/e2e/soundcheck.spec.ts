import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// The sound check starts at once, takes about 5 s and can be skipped (owner, 2026-12-18). The fake microphone plays the
// fixture file.

async function axe(page: Page, where: string) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`),
  ).toEqual([]);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

// The fake device plays the fixture from the moment the microphone opens (t0); reading ends with it.
const fixtureSeconds = 44;
/** Read the passage until the fixture ends and stop; the result page opens. */
async function readAndStop(page: Page, t0: number) {
  await page.getByTestId('start-reading').click();
  await page.waitForTimeout(Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()));
  await page.getByTestId('stop-reading').click();
  await expect(page.getByTestId('session-title')).toHaveText('Your result today', { timeout: 90_000 });
}

test('check, then the passage: no intro, about 5 s, the result is a short state', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const t0 = Date.now();
  await expect(page.getByTestId('phase')).toBeVisible(); // the check is already running
  await expect(page.getByRole('meter', { name: 'Input level' })).toBeVisible();
  await expect(page.getByTestId('check-result')).toBeVisible({ timeout: 15_000 });
  const took = (Date.now() - t0) / 1000;
  expect(took).toBeGreaterThan(4.5);
  expect(took).toBeLessThan(9); // it was 9 s plus the intro
  const words = (await page.getByTestId('check-result').innerText()).trim().split(/\s+/);
  expect(words.length).toBeLessThanOrEqual(3);
  await page.getByTestId('continue').click();
  await expect(page.getByTestId('start-reading')).toBeVisible();
});

test('skip: straight to the passage, the result says noise not checked, the next recording checks again', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const t0 = Date.now();
  await expect(page.getByTestId('skip-check')).toBeVisible(); // from the first moment
  await page.getByTestId('skip-check').click();
  await expect(page.getByTestId('start-reading')).toBeVisible();
  await expect(page.getByTestId('check-result')).toHaveCount(0);
  await readAndStop(page, t0);
  // no sound check is stored, and the Recording checks card says so
  await page.getByTestId('checks').locator('summary').first().click();
  await expect(page.getByTestId('check-noise')).toContainText('Noise');
  await expect(page.getByTestId('check-noise')).toContainText('not checked');
  await expect(page.getByTestId('check-noise')).toHaveClass(/skip/);
  // nothing is remembered: the next recording starts the check again
  await page.getByTestId('new-recording').click();
  await expect(page.getByTestId('phase')).toBeVisible();
  await expect(page.getByTestId('skip-check')).toBeVisible();
});

test('a completed check shows the noise result on the card', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const t0 = Date.now();
  await expect(page.getByTestId('check-result')).toBeVisible({ timeout: 15_000 });
  await page.getByTestId('continue').click();
  await readAndStop(page, t0);
  await page.getByTestId('checks').locator('summary').first().click();
  await expect(page.getByTestId('check-noise')).not.toContainText('not checked');
});

test('a microphone checked earlier in this visit goes straight to the passage', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await expect(page.getByTestId('check-result')).toBeVisible({ timeout: 15_000 });
  await page.getByTestId('continue').click();
  await expect(page.getByTestId('start-reading')).toBeVisible();
  // leave, and record again with the same microphone
  await page.getByTestId('focus-close').click();
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.getByTestId('start-mic').click();
  await expect(page.getByTestId('start-reading')).toBeVisible();
  await expect(page.getByTestId('phase')).toHaveCount(0);
  // a reload is a new visit: checked again
  await page.reload();
  await page.getByTestId('start-mic').click();
  await expect(page.getByTestId('phase')).toBeVisible();
});

for (const width of [390, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`check and result at ${width} px, ${scheme}: Skip in view, axe clean, no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto('./');
      await page.getByTestId('start-mic').click();
      const skip = page.getByTestId('skip-check');
      await expect(skip).toBeVisible();
      await expect(skip).toBeInViewport();
      await axe(page, 'check-live');
      if (width === 390 && scheme === 'light')
        await page.screenshot({
          path: '/tmp/claude-0/s/887215258692/scratchpad/soundcheck/check-390.png',
        });
      await expect(page.getByTestId('check-result')).toBeVisible({ timeout: 15_000 });
      await axe(page, 'check-result');
      if (width === 390 && scheme === 'light')
        await page.screenshot({
          path: '/tmp/claude-0/s/887215258692/scratchpad/soundcheck/result-390.png',
        });
    });
  }
}
