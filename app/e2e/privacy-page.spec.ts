import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

// The static privacy page (public/privacy.html): no script, no third-party request, one h1, reachable from Settings.

test('privacy.html loads with no external requests and no console errors, and has one h1 "Privacy"', async ({
  page,
  baseURL,
}) => {
  const requests: string[] = [];
  const problems: string[] = [];
  page.on('request', (r) => {
    if (/^https?:/.test(r.url())) requests.push(r.url());
  });
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') problems.push(m.text());
  });
  page.on('pageerror', (e) => problems.push(e.message));
  const response = await page.goto('./privacy.html');
  expect(response?.status()).toBe(200);
  await page.waitForLoadState('networkidle');
  await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1);
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Privacy');
  await expect(page.getByText('Last updated 15 December 2026')).toBeVisible();

  const origin = new URL(baseURL!).origin;
  expect(requests.length).toBeGreaterThan(0);
  for (const u of requests) expect(new URL(u).origin, u).toBe(origin);
  expect(problems).toEqual([]);

  // static: no script element, no inline handler, and the stylesheet and the display font did load
  expect(await page.locator('script').count()).toBe(0);
  expect(await page.locator('[onclick],[onload]').count()).toBe(0);
  expect(await page.evaluate(() => document.fonts.check('600 16px "Outfit Variable"'))).toBe(true);

  // links: the project's real pages, same tab; "Back to the app" goes to the app
  for (const a of await page.locator('a[href^="http"]').all())
    await expect(a).not.toHaveAttribute('target', /.+/);
  await expect(page.getByRole('link', { name: 'github.com/vocalotl/vocalotl' })).toHaveAttribute(
    'href',
    'https://github.com/vocalotl/vocalotl',
  );
  await expect(page.getByRole('link', { name: 'm.coox@outlook.com' })).toHaveAttribute(
    'href',
    'mailto:m.coox@outlook.com',
  );
  await expect(page.getByRole('link', { name: 'Back to the app' })).toHaveAttribute('href', './');
});

test('the Settings "Privacy" link opens the page in the same tab, and "Back to the app" returns', async ({ page }) => {
  await page.goto('./#/settings');
  const link = page.getByTestId('privacy-link');
  await link.scrollIntoViewIfNeeded();
  await expect(link).toHaveText('Privacy');
  await expect(link).not.toHaveAttribute('target', /.+/);
  await link.click();
  await expect(page).toHaveURL(/\/privacy\.html$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Privacy' })).toBeVisible();
  await page.getByRole('link', { name: 'Back to the app' }).click();
  await expect(page.getByTestId('start-mic')).toBeVisible();
});

for (const width of [390, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`axe: privacy.html at ${width} px, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto('./privacy.html');
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'])
        .analyze();
      expect(results.violations.map((v) => v.id)).toEqual([]);
      // no sideways scroll on a phone
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    });
  }
}
