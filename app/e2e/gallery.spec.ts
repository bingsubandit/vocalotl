import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

// The component gallery (#/gallery) is a development tool: it is not in the production build, so these tests run
// against the dev server (Playwright project "dev"). The production build must show Home instead (privacy.spec.ts).

test('the sidebar background spans the whole page on a long page', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 500 });
  await page.goto('./#/gallery');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible({ timeout: 30_000 }); // the gallery loads on demand (the first dev-server compile is slow)
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  const nav = await page.locator('.sidebar').boundingBox();
  expect(nav!.y).toBeCloseTo(0, 0);
  expect(nav!.height).toBeCloseTo(500, 0);
  const cell = await page.evaluate(() => {
    const app = document.querySelector('.app')!;
    const s = getComputedStyle(app, '::before');
    return { bg: s.backgroundColor, h: app.getBoundingClientRect().height };
  });
  expect(cell.bg).not.toBe('rgba(0, 0, 0, 0)');
  expect(cell.h).toBeGreaterThan(900);
});

for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`axe: no WCAG A/AA violations on the gallery at ${width} px, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto('./#/gallery');
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      const r = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(
        r.violations.map(
          (v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
        ),
      ).toEqual([]);
    });
  }
}
