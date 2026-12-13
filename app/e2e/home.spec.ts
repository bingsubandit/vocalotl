import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Home, both states (docs/design/mockups/home-first.html, home-returning.html): first visit and returning with seven
// sessions over eight weeks, six of them measured with an older method (so the update banner shows).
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
const tone = (n: number) =>
  Array.from({ length: 16000 * n }, (_, i) =>
    Math.round(14000 * Math.sin(i / 11) * (0.5 + 0.5 * Math.sin(i / 4000))),
  );

async function seed(page: Page, old: boolean) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  const data = WEEKS.map(([d, f0, sc], i) => ({
    d,
    i,
    f0,
    sc,
    pcm: old && i < 6 ? tone(1) : null,
  }));
  await page.evaluate(
    async ({ data, DAY, old }) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok, fail) => {
        open.onsuccess = () => ok(open.result);
        open.onerror = () => fail(open.error);
      });
      const tx = db.transaction(['sessions', 'audio'], 'readwrite');
      for (const { d, i, f0, sc, pcm } of data) {
        const id = `h${i}`;
        tx.objectStore('sessions').put({
          id,
          createdAt: new Date(Date.now() - d * DAY).toISOString(),
          source: 'file',
          device: { userAgent: 'seed', sampleRate: 16000 },
          appVersion: '0.1.0',
          methodVersion: old && i < 6 ? 0 : undefined,
          audio: pcm
            ? { rate: 16000, samples: pcm.length, bytes: pcm.length * 2 }
            : undefined,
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
        if (pcm)
          tx.objectStore('audio').put({
            id,
            rate: 16000,
            pcm: Int16Array.from(pcm),
          });
      }
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    { data, DAY, old },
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
      await seed(page, true);
      await expect(page.getByTestId('recompute-notice')).toBeVisible();
      await axe(page, 'returning');
    });
  }
}

test('first visit: hero, notice, steps, coming later; no sessions claims', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('./');
  await expect(
    page.getByRole('heading', { level: 1, name: 'See where your voice sits.' }),
  ).toBeVisible();
  await expect(page.getByTestId('banner')).toContainText(
    'Stays in this browser',
  );
  await expect(page.getByText('Read aloud')).toBeVisible();
  await expect(
    page.getByRole('heading', { name: 'Coming later' }),
  ).toBeVisible();
  await expect(page.getByTestId('change')).toHaveCount(0);
  await expect(page.getByTestId('recompute-notice')).toHaveCount(0);
});

test('returning: check-in card, Latest, Since you started, update banner with Later, Open session', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await seed(page, true);
  await expect(
    page.getByRole('heading', { level: 1, name: /Ready for today/ }),
  ).toBeVisible();
  const rec = page.getByRole('button', { name: 'New recording' });
  await expect(rec).toHaveAttribute(
    'title',
    'Start a new session; this one stays saved',
  );
  await expect(page.getByTestId('home-pitch')).toContainText('193');
  await expect(page.getByTestId('home-resonance')).toContainText('0.99');
  await expect(page.getByTestId('dist-strip')).toHaveCount(2);
  await expect(page.getByTestId('change-pitch')).toContainText('Pitch +25 Hz');
  await expect(page.getByTestId('change')).toContainText(
    'no reliable change yet',
  );
  await expect(page.getByTestId('calendar')).toContainText(
    'Last 9 weeks: 7 sessions',
  );
  await expect(page.getByText('Practice is coming')).toBeVisible();
  const notice = page.getByTestId('recompute-notice');
  await expect(notice).toContainText('Update 6 older sessions');
  await notice.getByRole('button', { name: 'Later' }).click();
  await expect(notice).toHaveCount(0);
  // the whole Latest card opens the session (its Open session button covers the card)
  const box = await page
    .getByRole('heading', { name: /^Latest/ })
    .boundingBox();
  await page.mouse.click(box!.x + 20, box!.y + box!.height / 2);
  await expect(page.getByTestId('pitch')).toBeVisible();
});

test('returning: Update recomputes the older sessions from their recordings', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await seed(page, true);
  await page.getByTestId('recompute').click();
  await expect(page.getByTestId('recompute-done')).toBeVisible({
    timeout: 60_000,
  });
});

test('the sidebar background spans the whole page on a long page', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 500 });
  await page.goto('./#/gallery');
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
