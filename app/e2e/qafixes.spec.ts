import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { resolve } from 'node:path';

// Release 1 internal QA fixes (docs/qa/release-1-internal-qa.md): the word budget (owner, 2026-12-18: "Don't use too many
// words. Use visual cues."), the error toast, a second tab following the first, a clean timer after a too-short take.

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
/** Words as a reader counts them: a run of letters or digits ("·", "→" and "−" alone are not words). */
const words = (t: string) => t.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;
const BUDGET = 120;

async function scan(page: Page, where: string) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([]);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

test.describe('word budget at 390 px: no more than 120 words before any disclosure is opened', () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test('result page (with the perception invitation), then Settings', async ({ page }) => {
    test.setTimeout(240_000);
    await page.goto('./');
    await page.getByTestId('file-input').setInputFiles(fixture);
    await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 120_000 });
    await expect(page.getByTestId('perception-invite')).toBeVisible();
    await page.waitForTimeout(500);
    const result = await page.locator('main').innerText();
    expect(words(result), result).toBeLessThanOrEqual(BUDGET);
    // one "How this is measured" entry for every measure, and none inside the weight card
    await expect(page.getByRole('button', { name: 'How this is measured' })).toHaveCount(0);
    await expect(page.locator('summary', { hasText: 'How this is measured' })).toHaveCount(1);
    await scan(page, 'result 390');

    await page.goto('./#/settings');
    await expect(page.getByTestId('settings')).toBeVisible();
    const settings = await page.locator('main').innerText();
    expect(words(settings), settings).toBeLessThanOrEqual(BUDGET);
    await scan(page, 'settings 390');
  });

  test('perception estimate shown: a short card', async ({ page }) => {
    test.setTimeout(240_000);
    await page.goto('./');
    await page.getByTestId('file-input').setInputFiles(fixture);
    await expect(page.getByTestId('perception-invite')).toBeVisible({ timeout: 120_000 });
    await page.getByTestId('perception-show').click();
    await expect(page.getByTestId('perception-answer')).toBeVisible({ timeout: 30_000 });
    const card = await page.getByTestId('perception-card').innerText();
    expect(words(card), card).toBeLessThanOrEqual(32);
  });
});

test('a broken import file: the toast has the error icon and style, not the success tick (B5)', async ({ page }) => {
  await page.goto('./#/settings');
  await page.getByTestId('import-input').setInputFiles({
    name: 'broken.json',
    mimeType: 'application/json',
    buffer: Buffer.from('this is not json'),
  });
  const toast = page.locator('.toast.error');
  await expect(toast).toContainText('not a valid export');
  await expect(toast.locator('svg.lucide-circle-alert')).toHaveCount(1);
  await expect(toast.locator('svg.lucide-circle-check')).toHaveCount(0);
});

test('a second tab follows the first: new session in Progress, a switch in Settings (B6)', async ({ page, context }) => {
  test.setTimeout(240_000);
  await page.goto('./#/settings');
  const b = await context.newPage();
  await b.goto('./#/progress');
  await expect(b.getByTestId('no-sessions')).toBeVisible();
  const c = await context.newPage();
  await c.goto('./#/settings');
  const sw = c.getByRole('switch', { name: 'Keep recordings' });
  await expect(sw).toHaveAttribute('aria-checked', 'true');

  // a session saved in tab A (page) shows in tab B's list without a reload
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 120_000 });
  await expect(b.getByTestId('no-sessions')).toHaveCount(0, { timeout: 10_000 });
  await expect(b.locator('a[href^="#/session/"]').first()).toBeVisible();

  // a switch changed in tab A reaches tab C
  await page.goto('./#/settings');
  await page.getByRole('switch', { name: 'Keep recordings' }).click();
  await expect(page.getByRole('switch', { name: 'Keep recordings' })).toHaveAttribute('aria-checked', 'false');
  await expect(sw).toHaveAttribute('aria-checked', 'false', { timeout: 10_000 });
});

test('after a too-short take the timer is back at 0:00 (B9)', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await page.getByTestId('skip-check').click();
  await page.getByTestId('start-reading').click();
  await page.waitForTimeout(2500);
  await page.getByTestId('stop-reading').click();
  await expect(page.getByText(/too short/)).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId('start-reading')).toBeVisible();
  await expect(page.locator('.timer')).toHaveText('0:00');
});
