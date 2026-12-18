import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Map v2: zoom, picking, filters, keyboard, mobile Explore, frame time. The synthetic reference is served through a route so
// positions are known; the real one (about 2000 speakers) is used where the number of dots matters.
const SESSION = (id: string, at: string, f0: number, scale: number) => ({
  id,
  createdAt: at,
  source: 'file',
  device: { userAgent: 'test', sampleRate: 16000 },
  appVersion: 'test',
  result: {
    cues: {
      f0MedianHz: f0,
      f0MedianCi: [f0 - 8, f0 + 8],
      scale,
      scaleCi: [scale - 0.04, scale + 0.04],
    },
  },
});

async function seed(page: Page, sessions: ReturnType<typeof SESSION>[]) {
  await page.goto('./');
  await page.evaluate(async (items) => {
    // the app's own schema (version 2: sessions and audio), in case it has not created the database yet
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
  }, sessions);
}
const YOU = [SESSION('s1', '2026-11-01T10:00:00Z', 170, 1.02)];
const TRAIL = [
  SESSION('s0', '2026-10-01T10:00:00Z', 150, 0.98),
  SESSION('s1', '2026-11-01T10:00:00Z', 160, 1.0),
  SESSION('s2', '2026-12-01T10:00:00Z', 170, 1.02),
];

async function openMap(page: Page) {
  await page.goto('./#/map');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Map');
  // the real ready signal: the loading state is replaced by the plot once the reference voices and your sessions are read
  await expect(page.getByTestId('map-loading')).toHaveCount(0);
  await expect(page.getByTestId('plot')).toBeVisible();
  await expect(page.getByTestId('plot')).not.toHaveAttribute(
    'data-domain',
    /NaN/,
  );
}
const domain = (page: Page) =>
  page.getByTestId('plot').getAttribute('data-domain');
const kOf = async (page: Page) =>
  Number(await page.getByTestId('plot').getAttribute('data-k'));

async function plotCentre(page: Page) {
  const b = (await page.getByTestId('plot').boundingBox())!;
  return { x: b.x + b.width / 2, y: b.y + b.height / 2, b };
}

test.describe('desktop', () => {
  test.use({ viewport: { width: 1280, height: 800 } });

  test('wheel zoom changes the axis domain, buttons and keys zoom within 1x to 12x, reset restores', async ({ page }) => {
    await openMap(page);
    const d0 = await domain(page);
    expect(await kOf(page)).toBe(1);
    const c = await plotCentre(page);
    await page.mouse.move(c.x, c.y);
    await page.mouse.wheel(0, -400);
    await expect.poll(() => kOf(page)).toBeGreaterThan(1.5);
    expect(await domain(page)).not.toBe(d0);
    await page.getByRole('button', { name: 'Reset view' }).click();
    await expect.poll(() => kOf(page)).toBe(1);
    expect(await domain(page)).toBe(d0);
    // keys on the focused plot
    await page.getByTestId('plot').focus();
    for (let i = 0; i < 3; i++) await page.keyboard.press('+');
    await expect.poll(() => kOf(page)).toBeCloseTo(1.6 ** 3, 1);
    await page.keyboard.press('ArrowLeft');
    await page.keyboard.press('0');
    await expect.poll(() => kOf(page)).toBe(1);
    // the ceiling is 12x
    // 1.6x per press: the 6th press reaches the 12x ceiling. Each press waits for the animated zoom to arrive, so the
    // button is still enabled for the next one (a fixed count of fast clicks raced with the animation under load).
    for (let i = 1; i <= 6; i++) {
      await page.getByRole('button', { name: 'Zoom in' }).click();
      await expect
        .poll(() => kOf(page))
        .toBeGreaterThan(Math.min(12, 1.6 ** i) - 0.05);
    }
    await expect.poll(() => kOf(page)).toBeCloseTo(12, 1);
    await expect(page.getByRole('button', { name: 'Zoom in' })).toBeDisabled();
  });

  test('regions at 1 to 2x, full dots above 2x', async ({ page }) => {
    await openMap(page);
    const regions = page.locator('g.regions');
    const dots = page.locator('svg[data-testid="plot"] g.dots');
    await expect(regions).toHaveAttribute('opacity', '1');
    await page.getByTestId('plot').focus();
    for (let i = 0; i < 3; i++) await page.keyboard.press('+');
    await expect.poll(() => kOf(page)).toBeGreaterThan(2.3);
    await expect(regions).toHaveAttribute('opacity', '0');
    expect(Number(await dots.getAttribute('opacity'))).toBeCloseTo(0.55, 2);
  });

  test('"Find me" zooms onto you, and the trail of earlier sessions is drawn', async ({ page }) => {
    await seed(page, TRAIL);
    await openMap(page);
    await expect(page.getByTestId('you')).toHaveCount(1);
    await expect(page.getByTestId('past')).toHaveCount(2);
    await page.getByRole('button', { name: 'Find me' }).click();
    await expect.poll(() => kOf(page)).toBeGreaterThanOrEqual(4);
    const c = await plotCentre(page);
    const you = (await page.getByTestId('you').boundingBox())!;
    expect(Math.abs(you.x + you.width / 2 - c.x)).toBeLessThan(
      c.b.width * 0.12,
    );
  });

  test('filter chips: counts update live, Gender labels switch the colours, the list follows the filters', async ({ page }) => {
    await openMap(page);
    const count = async (name: string) =>
      Number(
        (
          await page
            .getByRole('button', { name: new RegExp(`^${name} \\d`) })
            .innerText()
        )
          .match(/(\d[\d,]*)$/)![1]
          .replace(/,/g, ''),
      );
    const shown = async () =>
      Number(
        (await page.getByTestId('shown').innerText()).match(
          /Showing (\d+) of (\d+)/,
        )![1],
      );
    const total = await shown();
    expect((await count('LibriSpeech')) + (await count('VCTK'))).toBe(total);
    const labels = page.getByRole('button', { name: 'Gender labels' });
    await expect(labels).toHaveAttribute('aria-pressed', 'true');
    await labels.click();
    await expect(labels).toHaveAttribute('aria-pressed', 'false');
    await expect(page.getByTestId('labels-note')).toHaveCount(0);
    await labels.click();
    await page.getByRole('button', { name: /^LibriSpeech \d/ }).click();
    expect(await shown()).toBe(await count('VCTK'));
    await page.getByRole('button', { name: /^Has clip \d/ }).click();
    expect(await shown()).toBeLessThanOrEqual(await count('VCTK'));
    await page.getByRole('button', { name: 'List', exact: true }).click();
    await expect(page.getByTestId('map-list')).toBeVisible();
    expect(await page.getByTestId('list-row').count()).toBeGreaterThan(0);
    await page.getByRole('button', { name: 'Map', exact: true }).click();
    await expect(page.getByTestId('plot')).toBeVisible();
  });

  test('keyboard only: tab to the map, step to a voice, play its clip, zoom, find me, clear', async ({ page }) => {
    await seed(page, YOU);
    await openMap(page);
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press('Tab');
      if (await page.locator('[data-testid="plot"]:focus').count()) break;
    }
    await expect(page.getByTestId('plot')).toBeFocused();
    await page.keyboard.press('Home');
    await expect(
      page.getByRole('complementary', { name: 'Selected voice' }),
    ).toContainText('You');
    await page.keyboard.press('Shift+ArrowRight');
    await expect(
      page.getByRole('complementary', { name: 'Selected voice' }),
    ).toContainText(/(Female|Male) voice/);
    // step until a voice with a clip is selected, then play it with Enter
    for (
      let i = 0;
      i < 40 &&
      !(await page.getByRole('button', { name: /^Play voice/ }).count());
      i++
    )
      await page.keyboard.press('Shift+ArrowRight');
    const req = page.waitForRequest(/clips\/(webm|m4a)\//);
    await page.keyboard.press('Enter');
    await req;
    await page.keyboard.press('+');
    await expect.poll(() => kOf(page)).toBeGreaterThan(1.5);
    await page.keyboard.press('Escape');
    await expect(
      page.getByRole('complementary', { name: 'Selected voice' }),
    ).toContainText('Select a voice');
  });

  test('hover grows the dot and rings it; clicking selects, and the inspector compares it with you in semitones and points', async ({ page }) => {
    await seed(page, YOU);
    await openMap(page);
    await page.getByRole('button', { name: 'Find me' }).click();
    await expect.poll(() => kOf(page)).toBeGreaterThanOrEqual(4);
    await page.waitForTimeout(500);
    // click on the first visible reference dot
    const pos = await page.evaluate(() => {
      const p = document.querySelector(
        'g.dots path[fill="var(--male)"]',
      ) as SVGPathElement | null;
      const f = document.querySelector(
        'g.dots path[stroke="var(--female)"]',
      ) as SVGPathElement | null;
      const q = [p, f].find(
        (e) => e && (e.getAttribute('d') ?? '').length > 5,
      )!;
      const m = /^M([\d.-]+) ([\d.-]+)/.exec(q.getAttribute('d')!)!;
      // path data are in zoomed units under the dots group's translate; map the first dot to the screen
      const pt = new DOMPoint(
        parseFloat(m[1]),
        parseFloat(m[2]) + (q === p ? 3 : 0),
      ).matrixTransform(q.getScreenCTM()!);
      return { x: pt.x, y: pt.y };
    });
    await page.mouse.move(pos.x, pos.y);
    await expect(page.locator('.grow').first()).toBeVisible();
    await page.mouse.click(pos.x, pos.y);
    const panel = page.getByRole('complementary', { name: 'Selected voice' });
    await expect(panel).toContainText(/(Female|Male) voice/);
    const cmp = panel.getByRole('region', { name: 'Compared with you' });
    await expect(cmp.getByTestId('cmp-pitch')).toHaveText(
      /^[+−0][\d.]* st$|^0 st$/,
    );
    await expect(cmp.getByTestId('cmp-res')).toHaveText(/^[+−]?\d+ pts$|^0 pts$/);
  });

  test('axe: no violations with a selection, the chooser open and the list', async ({ page }) => {
    await seed(page, TRAIL);
    await openMap(page);
    await page.getByTestId('plot').focus();
    await page.keyboard.press('Shift+ArrowRight');
    for (const scheme of ['light', 'dark'] as const) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.waitForTimeout(400); // let the colour transitions finish
      const r = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(
        r.violations.map(
          (v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
        ),
      ).toEqual([]);
    }
  });
});

// A reference with two voices 3 px apart.
test('two voices 3 px apart open the chooser; picking one selects it', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  let w = 600;
  const mk = () => {
    const lo = 100;
    const hi = 300;
    const L = Math.log((hi * 1.08) / (lo * 0.92));
    const f0b = 180 * Math.exp((3 * L) / (w - 78)); // 3 px to the right
    const f0 = [180, f0b, lo, hi, 130, 250];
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
  await page.route('**/data/reference.json', (r) => r.fulfill({ json: mk() }));
  await openMap(page);
  w = Number(await page.getByTestId('plot').getAttribute('width'));
  await page.reload();
  await expect(page.getByTestId('plot')).toBeVisible();
  expect(Number(await page.getByTestId('plot').getAttribute('width'))).toBe(w);
  const dots = await page.evaluate(() => {
    const f = document
      .querySelector('g.dots path[stroke="var(--female)"]')!
      .getAttribute('d')!;
    return [...f.matchAll(/M([\d.-]+) ([\d.-]+)h0/g)].map((m) => [
      parseFloat(m[1]),
      parseFloat(m[2]),
    ]);
  });
  const [a, b] = [dots[0], dots[1]];
  expect(Math.abs(b[0] - a[0])).toBeGreaterThan(2.4);
  expect(Math.abs(b[0] - a[0])).toBeLessThan(3.6);
  const box = (await page.getByTestId('plot').boundingBox())!;
  await page.mouse.move(box.x + a[0] + 1.5, box.y + a[1]);
  await expect(page.getByTestId('hovercard')).toContainText(
    '2 voices at this spot',
  );
  await expect(page.getByTestId('hovercard')).toContainText('Click to select');
  await page.mouse.click(box.x + a[0] + 1.5, box.y + a[1]);
  const chooser = page.getByRole('group', { name: '2 voices at this spot' });
  await expect(chooser).toBeVisible();
  await chooser.getByRole('button', { name: /VCTK/ }).click();
  await expect(chooser).toBeHidden();
  await expect(
    page.getByRole('complementary', { name: 'Selected voice' }),
  ).toContainText('VCTK');
});

test('pinch (two touches) zooms, a drag pans, a one-finger drag does not scroll the map away', async ({ browser }) => {
  const ctx = await browser.newContext({
    viewport: { width: 1000, height: 800 },
    hasTouch: true,
  });
  const page = await ctx.newPage();
  await openMap(page);
  const cdp = await ctx.newCDPSession(page);
  const c = await plotCentre(page);
  const d0 = await domain(page);
  const touch = (
    type: 'touchStart' | 'touchMove' | 'touchEnd',
    pts: { x: number; y: number }[],
  ) =>
    cdp.send('Input.dispatchTouchEvent', {
      type,
      touchPoints: pts.map((p, id) => ({ ...p, id })),
    });
  await touch('touchStart', [
    { x: c.x - 40, y: c.y },
    { x: c.x + 40, y: c.y },
  ]);
  for (let s = 1; s <= 10; s++)
    await touch('touchMove', [
      { x: c.x - 40 - s * 8, y: c.y },
      { x: c.x + 40 + s * 8, y: c.y },
    ]);
  await touch('touchEnd', []);
  await expect.poll(() => kOf(page)).toBeGreaterThan(2);
  expect(await domain(page)).not.toBe(d0);
  const before = await domain(page);
  await touch('touchStart', [{ x: c.x, y: c.y }]);
  for (let s = 1; s <= 8; s++)
    await touch('touchMove', [{ x: c.x - s * 12, y: c.y }]);
  await touch('touchEnd', []);
  await expect.poll(() => domain(page)).not.toBe(before);
  await ctx.close();
});

test.describe('phone', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });

  test('the phone map is interactive (zoom buttons, no page scroll under a finger) and a tapped voice opens the bottom sheet above the tab bar', async ({ page }) => {
    await seed(page, YOU);
    await openMap(page);
    const plot = page.getByTestId('plot');
    expect(await plot.evaluate((e) => getComputedStyle(e).touchAction)).toBe(
      'none',
    );
    await expect(page.getByRole('group', { name: 'Zoom' })).toBeVisible();
    // axis labels are at least 12 px on screen
    expect(
      await page
        .locator('.tick')
        .first()
        .evaluate((e) => parseFloat(getComputedStyle(e).fontSize)),
    ).toBeGreaterThanOrEqual(12);
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await expect.poll(() => kOf(page)).toBeGreaterThan(1.5);
    // tap a voice: the sheet appears at the bottom, above the tab bar
    await page.getByRole('button', { name: 'Find me' }).click();
    await expect.poll(() => kOf(page)).toBeGreaterThanOrEqual(4);
    await page.waitForTimeout(500);
    const sheet = page.getByRole('complementary', { name: 'Selected voice' });
    await expect(sheet).toBeHidden();
    await plot.focus();
    await page.keyboard.press('Shift+ArrowRight');
    await expect(sheet).toBeVisible();
    await page.waitForTimeout(600); // the sheet slides up
    const tabs = (await page.locator('nav.tabbar').boundingBox())!;
    const sb = (await sheet.boundingBox())!;
    expect(sb.y + sb.height).toBeLessThanOrEqual(tabs.y + 2);
    await sheet.getByRole('button', { name: 'Close' }).click();
    await expect(sheet).toBeHidden();
    await expect(plot).toBeVisible();
  });
});

test('frame time while panning and zooming with 4x CPU throttle stays under 16 ms', async ({ browser }) => {
  const ctx = await browser.newContext({
    viewport: { width: 1280, height: 800 },
  });
  const page = await ctx.newPage();
  await page.addInitScript(
    () => ((window as unknown as { __mapPerf: number[] }).__mapPerf = []),
  );
  await seed(page, YOU);
  await openMap(page);
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  const c = await plotCentre(page);
  await page.mouse.move(c.x, c.y);
  // 2.56x: the worst case, every dot of a quarter of the map is on screen
  await page.getByTestId('plot').focus();
  await page.keyboard.press('+');
  await page.keyboard.press('+');
  await expect.poll(() => kOf(page)).toBeCloseTo(2.56, 1);
  await page.waitForTimeout(500);
  await page.evaluate(() => {
    (window as unknown as { __mapPerf: number[] }).__mapPerf.length = 0;
    (window as unknown as { __frames: number[] }).__frames = [];
    let last = performance.now();
    const loop = () => {
      const t = performance.now();
      (window as unknown as { __frames: number[] }).__frames.push(t - last);
      last = t;
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  });
  await page.mouse.down();
  // one pointer move per displayed frame (60 Hz input): wait two animation frames between moves
  for (let i = 0; i < 120; i++) {
    await page.mouse.move(
      c.x + 160 * Math.sin(i / 9),
      c.y + 90 * Math.cos(i / 9),
    );
    await page.evaluate(
      () =>
        new Promise((r) =>
          requestAnimationFrame(() => requestAnimationFrame(r)),
        ),
    );
  }
  await page.mouse.up();
  const { work, frames } = await page.evaluate(() => ({
    work: (window as unknown as { __mapPerf: number[] }).__mapPerf,
    frames: (window as unknown as { __frames: number[] }).__frames,
  }));
  const q = (v: number[], p: number) =>
    [...v].sort((a, b) => a - b)[
      Math.min(v.length - 1, Math.floor(p * v.length))
    ];
  console.log(
    `map perf (4x throttle): ${work.length} renders, work p50 ${q(work, 0.5).toFixed(2)} ms, p95 ${q(work, 0.95).toFixed(2)} ms, max ${Math.max(...work).toFixed(2)} ms; rAF interval p50 ${q(frames, 0.5).toFixed(1)} ms, p90 ${q(frames, 0.9).toFixed(1)} ms (60 Hz = 16.7)`,
  );
  expect(work.length).toBeGreaterThan(60);
  expect(q(work, 0.95)).toBeLessThan(16);
  expect(q(frames.slice(5), 0.5)).toBeLessThan(20); // frames are delivered at the display rate, not dropped
  await ctx.close();
});
