import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Design v3 step 5, the Map screen: filters, zoom and picking close points, the inspector (side panel and phone sheet),
// the trail as links, "Show on map" from the session page, axe with the inspector open.
const DAY = 86_400_000;
const full = (id: string, daysAgo: number, f0: number, scale: number) => ({
  id,
  createdAt: new Date(Date.now() - daysAgo * DAY).toISOString(),
  source: 'file',
  device: { userAgent: 'seed', sampleRate: 16000 },
  appVersion: '0.1.0',
  result: {
    cues: {
      f0MedianHz: f0,
      f0MedianCi: [f0 * 0.97, f0 * 1.03],
      f0P90Hz: 260,
      f0SdSt: 3,
      f0VoicedSeconds: 25,
      scale,
      scaleCi: [scale - 0.025, scale + 0.025],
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
const SESSIONS = [
  full('s1', 30, 180, 0.95),
  full('s2', 20, 185, 0.96),
  full('s3', 10, 188, 0.97),
  full('s4', 1, 193, 0.99),
];
async function seed(page: Page) {
  await page.goto('./');
  await page.evaluate(async (items) => {
    const open = indexedDB.open('vocalotl', 2);
    open.onupgradeneeded = () => {
      const d = open.result;
      if (!d.objectStoreNames.contains('sessions'))
        d.createObjectStore('sessions', { keyPath: 'id' }).createIndex(
          'by-date',
          'createdAt',
        );
      if (!d.objectStoreNames.contains('audio'))
        d.createObjectStore('audio', { keyPath: 'id' });
    };
    const db: IDBDatabase = await new Promise((res, rej) => {
      open.onsuccess = () => res(open.result);
      open.onerror = () => rej(open.error);
    });
    await new Promise<void>((res, rej) => {
      const tx = db.transaction('sessions', 'readwrite');
      for (const s of items) tx.objectStore('sessions').put(s);
      tx.oncomplete = () => res();
      tx.onerror = () => rej(tx.error);
    });
    db.close();
  }, SESSIONS);
}
const kOf = async (page: Page) =>
  Number(await page.getByTestId('plot').getAttribute('data-k'));
const inView = async (page: Page) =>
  Number(
    (await page.getByTestId('inview').innerText())
      .match(/^([\d,]+) of/)![1]
      .replace(/,/g, ''),
  );
const inspector = (page: Page) =>
  page.getByRole('complementary', { name: 'Selected voice' });
async function openMap(page: Page, hash = '#/map') {
  await page.goto(`./${hash}`);
  await expect(page.getByTestId('plot')).toBeVisible();
}
async function selectByKeyboard(page: Page) {
  await page.getByTestId('plot').focus();
  await page.keyboard.press('Shift+ArrowRight');
  await expect(page.getByRole('button', { name: 'Close' })).toBeVisible();
}

test.describe('desktop 1440', () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test('filters change what is in view, and the toolbar zooms and resets', async ({ page }) => {
    await seed(page);
    await openMap(page);
    const all = await inView(page);
    expect(all).toBeGreaterThan(1000);
    await page.getByRole('button', { name: /^LibriSpeech \d/ }).click();
    expect(await inView(page)).toBeLessThan(all);
    await page.getByRole('button', { name: /^LibriSpeech \d/ }).click();
    expect(await inView(page)).toBe(all);
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await expect.poll(() => kOf(page)).toBeCloseTo(1.6, 1);
    expect(await inView(page)).toBeLessThan(all);
    await expect(page.getByTestId('zoom-badge')).toContainText('1.6');
    await page.getByRole('button', { name: 'Reset view' }).click();
    await expect.poll(() => kOf(page)).toBe(1);
    expect(await inView(page)).toBe(all);
  });

  test('the inspector is a 360 px side panel: opens on selection, closes with its button and with Escape, focus returns to the map', async ({ page }) => {
    await seed(page);
    await openMap(page);
    await expect(inspector(page)).toContainText('Select a voice');
    await selectByKeyboard(page);
    const b = (await inspector(page).boundingBox())!;
    expect(b.width).toBe(360);
    expect(b.x + b.width).toBe(1440);
    await expect(inspector(page)).toContainText(/(Female|Male) voice/);
    await expect(
      inspector(page).getByRole('region', { name: 'Compared with you' }),
    ).toBeVisible();
    await expect(
      inspector(page).getByRole('region', { name: 'Near this voice' }),
    ).toBeVisible();
    await inspector(page).getByRole('button', { name: 'Close' }).click();
    await expect(inspector(page)).toContainText('Select a voice');
    await expect(page.getByTestId('plot')).toBeFocused();
    await selectByKeyboard(page);
    await page.keyboard.press('Escape');
    await expect(inspector(page)).toContainText('Select a voice');
    // You: your session, with a link to its page
    await page.keyboard.press('Home');
    await expect(inspector(page)).toContainText('Your session');
    await inspector(page).getByRole('link', { name: 'Open session' }).click();
    await expect(page).toHaveURL(/#\/session\/s4$/);
  });

  test('the earlier sessions are links: Tab reaches them, hover and focus show the card, Enter opens the session', async ({ page }) => {
    await seed(page);
    await openMap(page);
    const link = page.getByRole('link', {
      name: /Your session of .* Open session/,
    });
    await expect(link).toHaveCount(3);
    // the three earlier sessions lie almost on top of each other at full view: zoom to you first
    await page.getByRole('button', { name: 'Find me' }).click();
    await expect.poll(() => kOf(page)).toBeGreaterThanOrEqual(4);
    await page.waitForTimeout(600);
    await link.first().hover();
    await expect(page.getByTestId('pastcard')).toContainText('Open session');
    await page.mouse.move(5, 5);
    await expect(page.getByTestId('pastcard')).toHaveCount(0);
    await link.nth(1).focus();
    await expect(page.getByTestId('pastcard')).toBeVisible();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/#\/session\/s2$/);
  });

  test('zoom in on two overlapping voices, then pick the second one directly (no chooser)', async ({ page }) => {
    let w = 600;
    const mk = () => {
      const L = Math.log((300 * 1.08) / (100 * 0.92));
      const f0b = 180 * Math.exp((3 * L) / (w - 78));
      const f0 = [180, f0b, 100, 300, 130, 250];
      return {
        n: 6,
        f0,
        scale: [1.1, 1.1, 0.9, 1.3, 1.0, 1.2],
        lo: f0.map(() => 0),
        hi: f0.map(() => 0),
        label: ['F', 'F', 'M', 'F', 'M', 'F'],
        corpus: [
          'LibriSpeech',
          'VCTK',
          'VCTK',
          'LibriSpeech',
          'VCTK',
          'LibriSpeech',
        ],
        clip: ['a', 'b', 'c', '', 'e', ''],
      };
    };
    await page.route('**/data/reference.json', (r) =>
      r.fulfill({ json: mk() }),
    );
    await openMap(page);
    w = Number(await page.getByTestId('plot').getAttribute('width'));
    await page.reload();
    await expect(page.getByTestId('plot')).toBeVisible();
    const dotsAt = () =>
      page.evaluate(() => {
        const q = document.querySelector<SVGPathElement>(
          'g.dots path[stroke="var(--female)"]',
        )!;
        return [
          ...q.getAttribute('d')!.matchAll(/M([\d.-]+) ([\d.-]+)h0/g),
        ].map((m) => {
          const p = new DOMPoint(
            parseFloat(m[1]),
            parseFloat(m[2]),
          ).matrixTransform(q.getScreenCTM()!);
          return { x: p.x, y: p.y };
        });
      });
    const [a0, b0] = await dotsAt();
    expect(Math.abs(b0.x - a0.x)).toBeLessThan(4);
    // wheel on them: they stay under the pointer while the map zooms
    await page.mouse.move(a0.x, a0.y);
    await page.mouse.wheel(0, -900);
    await expect.poll(() => kOf(page)).toBeGreaterThan(3.3);
    await page.waitForTimeout(500);
    const dots = await dotsAt();
    const near = dots
      .filter((d) => Math.abs(d.y - a0.y) < 6 && Math.abs(d.x - a0.x) < 80)
      .sort((p, q) => p.x - q.x);
    expect(near.length).toBe(2);
    expect(near[1].x - near[0].x).toBeGreaterThan(8);
    await page.mouse.click(near[1].x, near[1].y);
    await expect(
      page.getByRole('group', { name: /voices at this spot/ }),
    ).toHaveCount(0);
    await expect(inspector(page)).toContainText('VCTK');
  });

  test('"Show on map" in the nearest voices of a session opens the map with that voice selected and centred', async ({ page }) => {
    await seed(page);
    await page.goto('./#/session/s4');
    const near = page.getByRole('region', { name: /Voices near/ });
    await near.locator('summary').click(); // the list is a closed disclosure
    const locate = near.getByRole('link', { name: /on the map$/ }).first();
    await expect(locate).toBeVisible();
    const href = await locate.getAttribute('href');
    expect(href).toMatch(/^#\/map\?voice=[^&]+&session=s4$/);
    await locate.click();
    await expect(page).toHaveURL(/#\/map\?voice=/);
    await expect(page.getByTestId('plot')).toBeVisible();
    await expect(inspector(page)).toContainText(/(Female|Male) voice/);
    await expect.poll(() => kOf(page)).toBeGreaterThanOrEqual(4);
    await page.waitForTimeout(600);
    const plot = (await page.getByTestId('plot').boundingBox())!;
    const sel = (await page.getByTestId('selected-mark').boundingBox())!;
    expect(
      Math.abs(sel.x + sel.width / 2 - (plot.x + plot.width / 2 + 25)),
    ).toBeLessThan(plot.width * 0.1);
    expect(
      Math.abs(sel.y + sel.height / 2 - (plot.y + plot.height / 2 - 20)),
    ).toBeLessThan(plot.height * 0.1);
    // the same voice is the one in the address
    const clip = new URLSearchParams(href!.split('?')[1]).get('voice')!;
    expect(clip).toMatch(/^(librispeech|vctk)-/i);
  });

  test('"Show on map" inside the inspector centres a neighbouring voice', async ({ page }) => {
    await seed(page);
    await openMap(page);
    await selectByKeyboard(page);
    const before = await inspector(page).innerText();
    await inspector(page)
      .getByRole('button', { name: /on the map$/ })
      .first()
      .click();
    await expect.poll(() => kOf(page)).toBeGreaterThanOrEqual(4);
    expect(await inspector(page).innerText()).not.toBe(before);
  });
});

test.describe('phone 390', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
  test('the sheet opens on selection and closes; the map stays usable under it', async ({ page }) => {
    await seed(page);
    await openMap(page);
    const sheet = inspector(page);
    await expect(sheet).toBeHidden();
    await selectByKeyboard(page);
    await expect(sheet).toBeVisible();
    await expect(sheet).toContainText(/vs you/);
    const sb = (await sheet.boundingBox())!;
    expect(sb.width).toBe(390);
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await expect.poll(() => kOf(page)).toBeGreaterThan(1.5);
    await expect(sheet).toBeVisible();
    await sheet.getByRole('button', { name: 'Close' }).click();
    await expect(sheet).toBeHidden();
  });
});

for (const [name, width, height] of [
  ['390', 390, 844],
  ['800', 800, 900],
  ['1440', 1440, 900],
] as const) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`axe: no violations on the map with the inspector open at ${name} px, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ colorScheme: scheme });
      await seed(page);
      await openMap(page);
      await selectByKeyboard(page);
      await page.mouse.move(2, 2);
      await page.waitForTimeout(500);
      const r = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(
        r.violations.map(
          (v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
        ),
      ).toEqual([]);
      // and the list view (on the medium layout the inspector overlays the switch: close it first)
      await page.getByRole('button', { name: 'Close' }).click();
      await page.getByRole('button', { name: 'List', exact: true }).click();
      const t = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(t.violations.map((v) => v.id)).toEqual([]);
    });
  }
}
