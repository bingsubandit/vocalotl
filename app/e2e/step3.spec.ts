import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');

// Home (both states), the result screen with the checks chip open, and the microphone screens, at both sizes and in
// both themes: no WCAG A/AA violations, and no horizontal overflow.
for (const width of [390, 1280]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`step 3 screens at ${width} px, ${scheme}: axe clean, no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.emulateMedia({ colorScheme: scheme });
      const scan = async (where: string) => {
        const r = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
        expect(
          r.violations.map(
            (v) =>
              `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
          ),
        ).toEqual([]);
        const overflow = await page.evaluate(
          () =>
            document.documentElement.scrollWidth -
            document.documentElement.clientWidth,
        );
        expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
      };
      await page.goto('./');
      await expect(
        page.getByRole('heading', { level: 1, name: 'Measure your voice' }),
      ).toBeVisible();
      await expect(page.locator('svg[data-pose="waving"]')).toBeVisible();
      await scan('home-empty');

      await page.goto('./#/progress');
      await expect(page.getByTestId('no-sessions')).toBeVisible();
      await scan('progress-empty');

      await page.goto('./#/');
      await page.getByTestId('file-input').setInputFiles(fixture);
      await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 90_000 });
      await page.getByTestId('checks-chip').click();
      await expect(page.getByTestId('checks-chip')).toHaveAttribute(
        'aria-expanded',
        'true',
      );
      await scan('results');

      await page.reload();
      await expect(page.getByTestId('home-pitch')).toBeVisible();
      await expect(page.getByTestId('change')).toContainText(
        'Record again on another day',
      );
      await expect(page.getByTestId('sparkline')).toBeVisible();
      await scan('home-session');

      await page.getByTestId('start-mic').click();
      await page.getByTestId('run-check').click();
      await expect(
        page.getByRole('meter', { name: 'Input level' }),
      ).toBeVisible();
      await scan('sound-check');
    });
  }
}

test('the banner chip shows on Home only and is dismissed for good', async ({ page }) => {
  await page.goto('./');
  await expect(page.getByTestId('banner')).toBeVisible();
  await page.goto('./#/map');
  await expect(page.getByTestId('banner')).toHaveCount(0);
  await page.goto('./#/');
  await page.getByRole('button', { name: 'Dismiss this note' }).click();
  await expect(page.getByTestId('banner')).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page.getByTestId('banner')).toHaveCount(0);
});

test('a played clip fills its ring in step with the audio', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 90_000 });
  const first = page
    .getByRole('region', { name: 'Voices near you' })
    .getByRole('button')
    .first();
  await first.click();
  await expect(first).toHaveAttribute('data-state', 'playing', {
    timeout: 20_000,
  });
  // the ring fills while the clip plays (the 5% agreement with currentTime is a component test, clips.test.ts)
  await expect
    .poll(async () => Number(await first.getAttribute('data-progress')))
    .toBeGreaterThan(0);
  await first.click();
  await expect(first).toHaveAttribute('data-state', 'idle');
});
