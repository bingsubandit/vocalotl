import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// M4b Goals: every screen and state at 390 and 1440 px, light and dark; axe, no sideways scrolling, the goal kept on the device
// and in the export, live practice reading it, and the five layout items of the round 1 self-critique. Synthetic data only.
// 390 px screenshots go to SHOTS (set GOAL_SHOTS to change the folder).
const SHOTS = process.env.GOAL_SHOTS ?? '/tmp/claude-0/s/887215258692/scratchpad/goals';
const DAY = 86_400_000;
const CUES = { f0P90Hz: 260, f0SdSt: 3, f0VoicedSeconds: 25, ceilingHz: 5000, vowelTokens: 50 };

interface Seed {
  id: string;
  daysAgo: number;
  f0: number;
  scale: number;
}
const session = (s: Seed) => ({
  id: s.id,
  createdAt: new Date(Date.now() - s.daysAgo * DAY).toISOString(),
  source: 'file',
  device: { userAgent: 'seed', sampleRate: 16000 },
  appVersion: '0.1.0',
  methodVersion: 2,
  result: {
    cues: { ...CUES, f0MedianHz: s.f0, f0MedianCi: [s.f0 * 0.97, s.f0 * 1.03], scale: s.scale, scaleCi: [s.scale - 0.025, s.scale + 0.025] },
    passage: { durationS: 60, wordsInScript: 100, wordsFound: 100, garbageFrac: 0, creakFrac: 0, vowelConfMean: 0.9, vowelIntervals: 60, vowelTokens: 50, snrDb: 30, clipFrac: 0 },
    checks: { findings: [] },
    flags: [],
  },
});
const SIX: Seed[] = [
  { id: 'a', daysAgo: 42, f0: 190, scale: 0.96 },
  { id: 'b', daysAgo: 35, f0: 195, scale: 0.99 },
  { id: 'c', daysAgo: 28, f0: 192, scale: 1.02 },
  { id: 'd', daysAgo: 20, f0: 240, scale: 1.08 },
  { id: 'e', daysAgo: 9, f0: 198, scale: 1.1 },
  { id: 'f', daysAgo: 2, f0: 200, scale: 1.15 },
];

async function seed(page: Page, list: Seed[] = SIX) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.evaluate(async (sessions) => {
    const open = indexedDB.open('vocalotl');
    const db = await new Promise<IDBDatabase>((ok, fail) => {
      open.onsuccess = () => ok(open.result);
      open.onerror = () => fail(open.error);
    });
    const tx = db.transaction(['sessions'], 'readwrite');
    for (const s of sessions) tx.objectStore('sessions').put(s);
    await new Promise((ok) => (tx.oncomplete = ok));
    db.close();
  }, list.map(session));
}

type Obj = { o: 'ignore' | 'keep' | 'raise' | 'lower' } | { o: 'target'; lo: number; hi: number };
const IGN: Obj = { o: 'ignore' };
function goalOf(start: string, obj: Record<string, Obj> | null, favs: string[] = [], baseId: string | null = null) {
  return {
    v: 1,
    id: 'g1',
    name: start === 'mix' ? 'My mix' : 'My goal',
    start,
    baseId,
    obj: obj && { f0: IGN, p90: IGN, var: IGN, sc: IGN, ...obj },
    favs,
    updatedAt: Date.now(),
  };
}
const HIGHER = goalOf('higher', { f0: { o: 'raise' }, p90: { o: 'raise' }, sc: { o: 'raise' } });
const MIX = (favs: string[] = []) =>
  goalOf('mix', { f0: { o: 'target', lo: 185, hi: 215 }, var: { o: 'keep' }, sc: { o: 'target', lo: 1.1, hi: 1.2 } }, favs);
const EXPLORE = goalOf('explore', null);

async function setGoal(page: Page, g: unknown) {
  await page.evaluate((x) => localStorage.setItem('vocalotl-goal', JSON.stringify(x)), g);
  await page.reload(); // the app reads the stored goal when it starts
}
async function noOverflow(page: Page, where: string) {
  const o = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(o, `${where}: sideways scroll`).toBeLessThanOrEqual(0);
}
async function axe(page: Page, where: string) {
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => null))));
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([]);
}
/// The screen in both colour schemes: axe, no sideways scroll, a screenshot at 390.
async function inBoth(page: Page, name: string) {
  const w = page.viewportSize()!.width;
  for (const scheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    await page.waitForTimeout(350);
    const where = `${name} ${w} ${scheme}`;
    await noOverflow(page, where);
    await axe(page, where);
    if (w === 390 || scheme === 'light') await page.screenshot({ path: `${SHOTS}/${name}-${w}-${scheme}.png`, fullPage: true });
  }
}

const SIZES = [
  { w: 390, h: 844 },
  { w: 1440, h: 900 },
];

for (const { w, h } of SIZES) {
  test.describe(`${w} px`, () => {
    test.use({ viewport: { width: w, height: h } });

    test('goal start: five cards, one short line', async ({ page }) => {
      await seed(page);
      await page.goto('./#/goal');
      await expect(page.getByTestId('goal-start')).toBeVisible();
      for (const id of ['higher', 'lower', 'mix', 'custom', 'explore']) await expect(page.getByTestId(`start-${id}`)).toBeVisible();
      await inBoth(page, 'goal-start');
    });

    for (const [id, name] of [['higher', 'goal-edit-higher'], ['lower', 'goal-edit-lower'], ['mix', 'goal-edit-mix'], ['custom', 'goal-edit-custom']] as const) {
      test(`goal edit from "${id}"`, async ({ page }) => {
        await seed(page);
        await page.goto('./#/goal');
        await page.getByTestId(`start-${id}`).click();
        await page.getByTestId('goal-continue').click();
        await expect(page.getByTestId('goal-edit')).toBeVisible();
        if (id === 'custom') {
          await page.getByTestId('aim-f0-target').click();
          await page.getByTestId('num-f0-lo').focus();
        }
        await inBoth(page, name);
      });
    }

    test('goal edit when saved: name, remove, sessions as start point', async ({ page }) => {
      await seed(page);
      await setGoal(page, MIX());
      await page.goto('./#/goal/edit');
      await expect(page.getByTestId('goal-name')).toHaveValue('My mix');
      await page.getByTestId('goal-base-change').click();
      await expect(page.getByTestId('base-c')).toBeVisible();
      await inBoth(page, 'goal-base-sheet');
      await page.getByTestId('base-c').click();
      await expect(page.getByTestId('base-c')).toHaveCount(0);
      await page.getByTestId('goal-remove').click();
      await expect(page.getByTestId('goal-remove-dialog')).toBeVisible();
      await inBoth(page, 'goal-remove');
    });

    test('compare voices', async ({ page }) => {
      await seed(page);
      await setGoal(page, MIX(['x']));
      await page.goto('./#/goal/compare');
      await expect(page.getByTestId('compare')).toBeVisible();
      await expect(page.locator('[data-testid^="voice-"]').first()).toBeVisible();
      await inBoth(page, 'goal-compare');
    });

    for (const [name, g] of [['mix', MIX()], ['higher', HIGHER], ['explore', EXPLORE]] as const) {
      test(`home with a ${name} goal`, async ({ page }) => {
        await seed(page);
        await setGoal(page, g);
        await page.goto('./');
        await expect(page.getByTestId('goal-card')).toBeVisible();
        if (name === 'explore') await expect(page.getByTestId('goal-row-f0')).toBeVisible();
        if (name === 'mix') await expect(page.getByTestId('goal-row-f0')).toContainText('target');
        await inBoth(page, `home-goal-${name}`);
      });
    }

    test('home without a goal offers one', async ({ page }) => {
      await seed(page);
      await page.goto('./');
      await expect(page.getByTestId('goal-card')).toHaveCount(0);
      await expect(page.getByTestId('set-goal')).toHaveAttribute('href', '#/goal');
    });

    test('map with a goal: target, start, favourites; labels off; list', async ({ page }) => {
      await seed(page);
      await setGoal(page, MIX());
      await page.goto('./#/map');
      await expect(page.getByTestId('plot')).toBeVisible();
      await expect(page.getByTestId('map-target')).toHaveCount(1);
      await expect(page.getByTestId('map-start')).toHaveCount(1);
      await inBoth(page, 'map-goal');
      await page.getByRole('button', { name: 'Gender labels' }).click();
      await expect(page.getByTestId('labels-note')).toHaveCount(0);
      await inBoth(page, 'map-nolabels');
      await page.getByRole('button', { name: 'List', exact: true }).click();
      await expect(page.getByTestId('map-list')).toBeVisible();
      await inBoth(page, 'map-list');
    });

    test('progress with a goal', async ({ page }) => {
      await seed(page);
      await setGoal(page, MIX());
      await page.goto('./#/progress');
      await expect(page.getByTestId('target-scale')).toBeVisible();
      await inBoth(page, 'progress-goal');
    });
  });
}

// ---- the goal is kept, exported, and read by live practice

test('a goal is kept over a reload, written to the export, and removed with the confirmation', async ({ page }) => {
  await seed(page);
  await page.goto('./#/goal');
  await page.getByTestId('start-higher').click();
  await page.getByTestId('goal-continue').click();
  await page.getByTestId('goal-name').fill('Brighter');
  await page.getByTestId('goal-save').click();
  await page.reload();
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem('vocalotl-goal')!).name)).toBe('Brighter');
  await page.goto('./#/goal/edit');
  await expect(page.getByTestId('goal-name')).toHaveValue('Brighter');
  // the export file carries it
  await page.goto('./#/settings');
  const dl = page.waitForEvent('download');
  await page.getByRole('button', { name: /Export/ }).first().click();
  const path = await (await dl).path();
  const text = (await import('node:fs')).readFileSync(path!, 'utf8');
  expect(JSON.parse(text).goal.name).toBe('Brighter');
  // remove it
  await page.goto('./#/goal/edit');
  await page.getByTestId('goal-remove').click();
  await page.getByTestId('goal-remove-dialog').getByRole('button', { name: /Remove/ }).click();
  expect(await page.evaluate(() => localStorage.getItem('vocalotl-goal'))).toBeNull();
});

test('Explore saves at once and goes Home; no target is drawn', async ({ page }) => {
  await seed(page);
  await page.goto('./#/goal');
  await page.getByTestId('start-explore').click();
  await page.getByTestId('goal-continue').click();
  await expect(page.getByTestId('goal-card')).toBeVisible();
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem('vocalotl-goal')!).obj)).toBeNull();
  await page.goto('./#/progress');
  await expect(page.getByTestId('target-scale')).toHaveCount(0);
});

test('live practice reads the goal: a pitch target is its range, no goal is Explore', async ({ page }) => {
  await seed(page);
  await page.goto('./#/practice/live');
  await expect(page.getByText('Explore: no range')).toBeVisible();
  await setGoal(page, MIX());
  await page.goto('./#/practice/live');
  await expect(page.getByText('Aim: Keep in range')).toBeVisible();
});

// ---- the five layout items from the round 1 self-critique, each by measuring the screen

const boxes = async (page: Page, a: string, b: string) => {
  const [p, q] = await Promise.all([page.locator(a).first().boundingBox(), page.locator(b).first().boundingBox()]);
  return [p!, q!] as const;
};
const apart = (p: { x: number; y: number; width: number; height: number }, q: typeof p) =>
  p.x + p.width <= q.x || q.x + q.width <= p.x || p.y + p.height <= q.y || q.y + q.height <= p.y;

test.describe('critique items, 390 px', () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test('1 the Start label never touches a slider thumb (goal edit)', async ({ page }) => {
    await seed(page);
    // a band right around the start pitch (190 Hz): the worst case
    await setGoal(page, goalOf('custom', { f0: { o: 'target', lo: 188, hi: 192 } }));
    await page.goto('./#/goal/edit');
    const strip = page.getByTestId('strip-f0');
    await expect(strip.getByTestId('strip-start-label')).toBeVisible();
    for (const k of ['lo', 'hi']) {
      const [lab, thumb] = await boxes(page, '[data-testid=strip-f0] [data-testid=strip-start-label]', `[data-testid=thumb-f0-${k}]`);
      expect(apart(lab, thumb), `Start label vs ${k} thumb`).toBe(true);
    }
    await strip.scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/critique-1-start-label-390.png` });
  });

  test('2 compare strips have tick labels', async ({ page }) => {
    await seed(page);
    await setGoal(page, MIX());
    await page.goto('./#/goal/compare');
    const ids = await page.locator('[data-testid^="voice-"]').evaluateAll((els) => els.map((e) => e.getAttribute('data-testid')!.slice(6)));
    await page.getByTestId(`star-${ids[0]}`).click();
    await page.getByTestId(`star-${ids[4]}`).click();
    for (const n of ['pitch', 'resonance']) {
      const strip = page.getByTestId(`fav-${n}`);
      await expect(strip).toBeVisible();
      expect(await strip.locator('text').count(), `${n} tick labels`).toBeGreaterThanOrEqual(3);
    }
    await page.getByTestId('fav-pitch').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/critique-2-compare-ticks-390.png` });
  });

  test('3 a star is drawn over the selected voice on the map', async ({ page }) => {
    await seed(page);
    await setGoal(page, MIX());
    await page.goto('./#/map');
    await expect(page.getByTestId('plot')).toBeVisible();
    // star the first voice with a clip via the keyboard selection, which keeps it selected
    await page.getByTestId('plot').focus();
    for (let i = 0; i < 60 && !(await page.getByTestId('inspector-fav').count()); i++) await page.keyboard.press('Shift+ArrowRight');
    const fav = page.getByTestId('inspector-fav');
    await expect(fav).toBeVisible();
    await fav.click();
    await expect(page.getByTestId('map-fav')).toHaveCount(1);
    await expect(page.getByTestId('selected-mark')).toHaveCount(1);
    const after = await page.evaluate(() => {
      const s = document.querySelector('[data-testid=selected-mark]')!;
      const f = document.querySelector('[data-testid=map-fav]')!;
      return !!(s.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING);
    });
    expect(after, 'star after (above) the selected ring in paint order').toBe(true);
    await page.screenshot({ path: `${SHOTS}/critique-3-star-over-selected-390.png`, fullPage: true });
  });

  test('4 Progress: Target and Start labels never overlap, even when the target sits on the start value', async ({ page }) => {
    await seed(page);
    for (const [name, lo, hi] of [['near', 1.0, 1.04], ['top', 1.14, 1.4], ['apart', 1.2, 1.3]] as const) {
      await setGoal(page, goalOf('custom', { sc: { o: 'target', lo, hi } }, [], 'f')); // start = latest: 1.15
      await page.goto('./#/progress');
      await expect(page.getByTestId('lab-target-scale')).toBeVisible();
      await expect
        .poll(async () => {
          const [s, t] = await boxes(page, '[data-testid=lab-start-scale]', '[data-testid=lab-target-scale]');
          return apart(s, t);
        }, { message: `${name}: Start and Target labels` })
        .toBe(true);
    }
    for (const [lo, hi] of [[185, 195], [230, 250]]) {
      await setGoal(page, goalOf('custom', { f0: { o: 'target', lo, hi } }, [], 'a'));
      await expect(page.getByTestId('lab-target-pitch')).toBeVisible();
      await expect
        .poll(async () => {
          const [s, t] = await boxes(page, '[data-testid=lab-start-pitch]', '[data-testid=lab-target-pitch]');
          return apart(s, t);
        }, { message: `pitch ${lo}-${hi}: Start and Target labels` })
        .toBe(true);
    }
    await setGoal(page, goalOf('custom', { sc: { o: 'target', lo: 1.14, hi: 1.16 } }, [], 'f'));
    await page.getByTestId('chart-scale').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/critique-4-progress-labels-390.png` });
  });

  test('5 the compare map legend names the dashed area around You', async ({ page }) => {
    await seed(page);
    await setGoal(page, MIX());
    await page.goto('./#/goal/compare');
    await expect(page.getByText('Your 95% range').first()).toBeVisible();
    await page.getByTestId('goal-map').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/critique-5-legend-390.png` });
  });
});
