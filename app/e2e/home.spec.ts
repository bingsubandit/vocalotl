import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Home, both states (docs/design/mockups/home-first.html, home-returning.html): first visit and returning with seven
// sessions over eight weeks.
const DAY = 86400000;
const WEEKS = [
  [56, 168, 0.94],
  [49, 172, 0.95],
  [42, 176, 0.93],
  [35, 181, 0.96],
  [22, 186, 0.95],
  [8, 190, 0.98],
  [1, 193, 0.99],
];

async function seed(page: Page) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  const data = WEEKS.map(([d, f0, sc], i) => ({ d, i, f0, sc }));
  await page.evaluate(
    async ({ data, DAY }) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok, fail) => {
        open.onsuccess = () => ok(open.result);
        open.onerror = () => fail(open.error);
      });
      const tx = db.transaction('sessions', 'readwrite');
      for (const { d, i, f0, sc } of data) {
        const id = `h${i}`;
        tx.objectStore('sessions').put({
          id,
          createdAt: new Date(Date.now() - d * DAY).toISOString(),
          source: 'file',
          device: { userAgent: 'seed', sampleRate: 16000 },
          appVersion: '0.1.0',
          methodVersion: 2,
          result: {
            cues: {
              f0MedianHz: f0,
              f0MedianCi: [f0 - 10, f0 + 11],
              f0P90Hz: f0 * 1.3,
              f0SdSt: 3,
              f0VoicedSeconds: 25,
              scale: sc,
              scaleCi: [sc - 0.04, sc + 0.04],
              ceilingHz: 5000,
              vowelTokens: 50,
            },
            passage: {
              durationS: 60,
              wordsInScript: 100,
              wordsFound: 100,
              garbageFrac: 0,
              creakFrac: 0,
              vowelConfMean: 0.9,
              vowelIntervals: 60,
              vowelTokens: 50,
              snrDb: 30,
              clipFrac: 0,
            },
            checks: { findings: [] },
            flags: [],
          },
        });
      }
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    { data, DAY },
  );
  await page.reload();
  await expect(page.getByTestId('home-pitch')).toBeVisible();
}

async function axe(page: Page, where: string) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    r.violations.map(
      (v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
    ),
  ).toEqual([]);
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`Home at ${width} px, ${scheme}: first visit and returning are axe clean`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto('./');
      await expect(page.getByTestId('banner')).toBeVisible();
      await axe(page, 'first');
      await seed(page);
      await expect(page.getByTestId('home-pitch')).toBeVisible();
      await axe(page, 'returning');
    });
  }
}

test('first visit: hero, notice, steps, coming later; no sessions claims', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('./');
  await expect(
    page.getByRole('heading', {
      level: 1,
      name: 'See how your voice compares.',
    }),
  ).toBeVisible();
  await expect(page.getByTestId('banner')).toContainText(
    'Saved only on this device',
  );
  await expect(page.getByText('Read aloud')).toBeVisible();
  await expect(
    page.getByRole('heading', { name: 'Not available yet' }),
  ).toBeVisible();
  await expect(page.getByTestId('change')).toHaveCount(0);
});

test('returning: check-in card, Latest, Since you started, Open session', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await seed(page);
  await expect(
    page.getByRole('heading', { level: 1, name: /Record today/ }),
  ).toBeVisible();
  const rec = page.getByRole('button', { name: 'New recording' });
  await expect(rec).toHaveAttribute(
    'title',
    'Start a new session; this one stays saved',
  );
  await expect(page.getByTestId('home-pitch')).toContainText('193');
  await expect(page.getByTestId('home-resonance')).toContainText('99 %');
  await expect(page.getByTestId('dist-strip')).toHaveCount(2);
  await expect(page.getByTestId('change-pitch')).toContainText('168 → 193 Hz · +2.4 st');
  await expect(page.getByTestId('change-pitch')).toContainText('Pitch: no clear change');
  await expect(page.getByTestId('change-scale')).toContainText('Resonance: no clear change');
  await expect(page.getByTestId('calendar')).toContainText(
    '7 sessions in 9 weeks',
  );
  await expect(page.getByText('Practice is not available yet')).toBeVisible();
  // the whole Latest card opens the session (its Open session button covers the card)
  const box = await page
    .getByRole('heading', { name: /^Latest/ })
    .boundingBox();
  await page.mouse.click(box!.x + 20, box!.y + box!.height / 2);
  await expect(page.getByTestId('pitch')).toBeVisible();
});
