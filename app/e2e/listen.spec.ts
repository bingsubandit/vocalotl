import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// Blinded listening audit (#/listen): rate, pause, resume, export. The page reads listening/listening.json and the clips of the site;
// both are served here by the test (a short fixture clip), so the spec runs the same on the local preview and on the deployed site.
const wav = readFileSync(
  resolve(import.meta.dirname, '../tests/fixtures/fixture.wav'),
);
const ITEMS = [
  { id: 'aaa', audio: 'x1' },
  { id: 'bbb', audio: 'x2' },
  { id: 'ccc', audio: 'x3' },
  { id: 'ddd', audio: 'x1' }, // a repeat of aaa
  { id: 'eee', audio: 'x4' },
];

async function serve(page: Page) {
  await page.route('**/listening/listening.json', (r) =>
    r.fulfill({ json: { schema: 'vocalotl-listening/1', items: ITEMS } }),
  );
  await page.route(/\/listening\/(webm|m4a)\//, (r) =>
    r.fulfill({ body: wav, contentType: 'audio/wav' }),
  );
}
const progress = (page: Page) => page.getByTestId('progress-text');

test('rate with the keys, pause, resume after a reload and export', async ({ page }) => {
  await serve(page);
  await page.goto('./#/listen');
  await expect(
    page.getByRole('heading', { level: 1, name: 'Listening audit' }),
  ).toBeVisible();
  await expect(progress(page)).toHaveText('0 of 5 rated');
  // not in the navigation
  await expect(page.getByRole('link', { name: /listening/i })).toHaveCount(0);

  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await expect(progress(page)).toHaveText('1 of 5');
  // labels, speaker ids and corpus are never shown
  await expect(page.locator('main')).not.toContainText(
    /librispeech|vctk|speaker/i,
  );
  await page.keyboard.press('2'); // masculine
  await expect(progress(page)).toHaveText('2 of 5');
  await page.getByTestId('rate-3').click(); // very feminine, by click
  await expect(progress(page)).toHaveText('3 of 5');
  await page.keyboard.press('8'); // can't tell
  await expect(progress(page)).toHaveText('4 of 5');

  await page.getByTestId('pause').click();
  await expect(progress(page)).toHaveText('3 of 5 rated');

  // a new sitting: reload, the progress is still there
  await page.reload();
  await expect(progress(page)).toHaveText('3 of 5 rated');
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(progress(page)).toHaveText('4 of 5');
  await page.keyboard.press('9'); // more than one voice
  await expect(progress(page)).toHaveText('5 of 5');
  await page.keyboard.press('7');
  await expect(progress(page)).toHaveText('All 5 voices are rated. Thank you.');

  const [dl] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: 'Export ratings' }).click(),
  ]);
  const j = JSON.parse(readFileSync((await dl.path())!, 'utf8'));
  expect(j.schema).toBe('vocalotl-listening-ratings/1');
  expect(j.total).toBe(5);
  expect(j.ratings).toHaveLength(5);
  expect(new Set(j.ratings.map((r: { item: string }) => r.item))).toEqual(
    new Set(ITEMS.map((i) => i.id)),
  );
  const values = j.ratings.map((r: { rating: unknown }) => r.rating);
  expect(values).toContain('unsure');
  expect(values).toContain('multi');
  expect(values.filter((v: unknown) => typeof v === 'number').sort()).toEqual([
    -2, 3, 3,
  ]);
  for (const r of j.ratings) expect(Date.parse(r.at)).toBeGreaterThan(0);
});

test('undo takes the last rating back', async ({ page }) => {
  await serve(page);
  await page.goto('./#/listen');
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await expect(progress(page)).toHaveText('1 of 5');
  await page.keyboard.press('1');
  await expect(progress(page)).toHaveText('2 of 5');
  await page.getByRole('button', { name: 'Undo last rating' }).click();
  await expect(progress(page)).toHaveText('1 of 5');
});

for (const width of [390, 1280])
  for (const scheme of ['light', 'dark'] as const)
    test(`axe: listening page at ${width} px, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme: scheme });
      await serve(page);
      await page.goto('./#/listen');
      await expect(
        page.getByRole('button', { name: 'Start', exact: true }),
      ).toBeVisible();
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page.getByRole('button', { name: 'Start', exact: true }).click();
      await expect(page.getByTestId('rate-0')).toBeVisible();
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    });
