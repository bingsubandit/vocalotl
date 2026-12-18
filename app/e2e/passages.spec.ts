import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

// Texts to read (docs/design/passages-review-1.md, approved 2026-12-18): the picker on the Read step, the mark on the result,
// "Not compared · Different text", the text control on Progress, and the offline core with a text other than Rainbow.
const DAY = 86400000;
const TEXTS = {
  rainbow: ['Rainbow', 'When the sunlight strikes raindrops'],
  wind: ['North Wind', 'The North Wind and the Sun disputed'],
  bakery: ['Bakery', 'Every Sunday morning we walk'],
  storm: ['Storm', 'Last summer a sudden storm'],
} as const;
type Id = keyof typeof TEXTS;

/** Sessions oldest first: [days ago, passage, pitch Hz, resonance]. Same device for all (the text is the only difference). */
async function seed(page: Page, rows: [number, Id | undefined, number, number][]) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.evaluate(
    async ({ rows, DAY }) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok, fail) => {
        open.onsuccess = () => ok(open.result);
        open.onerror = () => fail(open.error);
      });
      const tx = db.transaction('sessions', 'readwrite');
      rows.forEach(([d, passage, f0, sc], i) => {
        tx.objectStore('sessions').put({
          id: `p${i}`,
          createdAt: new Date(Date.now() - d * DAY).toISOString(),
          source: 'file',
          ...(passage ? { passage } : {}),
          device: { userAgent: 'seed', sampleRate: 16000 },
          appVersion: '0.1.0',
          methodVersion: 2,
          result: {
            cues: {
              f0MedianHz: f0,
              f0MedianCi: [f0 - 4, f0 + 4],
              f0P90Hz: f0 * 1.3,
              f0SdSt: 3,
              f0VoicedSeconds: 25,
              scale: sc,
              scaleCi: [sc - 0.01, sc + 0.01],
              ceilingHz: 5000,
              vowelTokens: 50,
            },
            passage: { durationS: 60, wordsInScript: 100, wordsFound: 100, garbageFrac: 0, creakFrac: 0, vowelConfMean: 0.9, vowelIntervals: 60, vowelTokens: 50, snrDb: 30, clipFrac: 0 },
            checks: { findings: [] },
            flags: [],
          },
        });
      });
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    { rows, DAY },
  );
  await page.reload();
  await expect(page.getByTestId('start-mic')).toBeVisible();
}

// seven Rainbow sessions (one without the field: the old kind) and two North Wind ones, the last of them the newest
const MIXED: [number, Id | undefined, number, number][] = [
  [60, undefined, 168, 0.94],
  [52, 'rainbow', 171, 0.95],
  [44, 'rainbow', 176, 0.93],
  [36, 'rainbow', 181, 0.96],
  [28, 'rainbow', 186, 0.95],
  [20, 'rainbow', 190, 0.98],
  [12, 'wind', 186, 0.9],
  [6, 'rainbow', 193, 0.99],
  [1, 'wind', 191, 0.91],
];

async function toRead(page: Page) {
  await page.getByTestId('start-mic').click();
  await page.getByTestId('skip-check').click();
  await expect(page.getByTestId('start-reading')).toBeVisible();
}
/** PASSAGE_SHOTS=dir: also write screenshots of the three screens (for the build report). */
const shot = (page: Page, name: string) =>
  process.env.PASSAGE_SHOTS ? page.screenshot({ path: join(process.env.PASSAGE_SHOTS, `${name}.png`) }) : undefined;
const tile = (page: Page, id: Id) => page.getByTestId(`pick-${id}`);

async function clean(page: Page, where: string) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze();
  expect(r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([]);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

test.describe('the picker on the Read step', () => {
  test('four tiles, Rainbow first; each one shows its own text', async ({ page }) => {
    await page.goto('./');
    await toRead(page);
    const group = page.getByRole('radiogroup', { name: 'Text to read' });
    await expect(group.getByRole('radio')).toHaveCount(4);
    await expect(tile(page, 'rainbow')).toHaveAttribute('aria-checked', 'true');
    for (const id of Object.keys(TEXTS) as Id[]) {
      await tile(page, id).click();
      await expect(tile(page, id)).toHaveAttribute('aria-checked', 'true');
      await expect(page.getByTestId('passage')).toContainText(TEXTS[id][1]);
      await expect(page.getByTestId('compared-only')).toHaveCount(0); // no sessions yet: nothing to say
    }
    await page.keyboard.press('Tab'); // the group is one tab stop; arrows move inside it
  });

  test('arrow keys move the choice', async ({ page }) => {
    await page.goto('./');
    await toRead(page);
    await tile(page, 'rainbow').focus();
    await page.keyboard.press('ArrowRight');
    await expect(tile(page, 'wind')).toHaveAttribute('aria-checked', 'true');
    await expect(tile(page, 'wind')).toBeFocused();
  });

  test('the dots count your sessions, and a text other than the usual one says once that it is compared only with itself', async ({ page }) => {
    await seed(page, MIXED);
    await toRead(page);
    // the usual text is the one of the last session: North Wind
    await expect(tile(page, 'wind')).toHaveAttribute('aria-checked', 'true');
    await expect(tile(page, 'rainbow')).toHaveAccessibleName('Rainbow, 7 of your sessions');
    await expect(tile(page, 'wind')).toHaveAccessibleName('North Wind, 2 of your sessions');
    await expect(tile(page, 'bakery')).toHaveAccessibleName('Bakery, 0 of your sessions');
    await expect(page.getByTestId('compared-only')).toHaveCount(0);
    await tile(page, 'bakery').click();
    await expect(page.getByTestId('compared-only')).toHaveText(/Compared only with Bakery/);
    await tile(page, 'wind').click();
    await expect(page.getByTestId('compared-only')).toHaveCount(0);
  });

  test('the next recording starts on the text you used last, and there is no setting for it', async ({ page }) => {
    await page.goto('./');
    await page.evaluate(() => localStorage.setItem('vocalotl-passage', 'storm'));
    await page.reload();
    await toRead(page);
    await expect(tile(page, 'storm')).toHaveAttribute('aria-checked', 'true');
    await expect(page.getByTestId('passage')).toContainText(TEXTS.storm[1]);
    await page.goto('./#/settings');
    await expect(page.getByRole('heading', { name: 'Settings' }).first()).toBeVisible();
    await expect(page.getByText(/Which text|Reading text|Passage/i)).toHaveCount(0);
  });
});

test.describe('the result', () => {
  test('the session names its text; a change between two texts is "Not compared · Different text"', async ({ page }) => {
    await seed(page, MIXED);
    await page.goto('./#/session/p8');
    await expect(page.getByTestId('session-passage')).toContainText('North Wind');
    const cmp = page.getByTestId('compare');
    await expect(page.getByTestId('compare-nocomp')).toBeVisible(); // the session before it was Rainbow
    await expect(cmp).toContainText('Not compared');
    await expect(cmp).toContainText('Different text');
    await expect(cmp).not.toContainText('Different mic');
    await page.goto('./#/session/p5');
    await expect(page.getByTestId('session-passage')).toContainText('Rainbow');
    await page.goto('./#/session/p7');
    await expect(page.getByTestId('session-passage')).toContainText('Rainbow'); // a session without the field is Rainbow too
    await page.goto('./#/session/p0');
    await expect(page.getByTestId('session-passage')).toContainText('Rainbow');
  });

  test('Home compares the latest session with the first earlier one of the same text', async ({ page }) => {
    await seed(page, MIXED);
    await page.goto('./');
    await expect(page.getByTestId('change-nocomp')).toHaveCount(0);
    await expect(page.getByTestId('change-pitch')).toBeVisible();
  });

  test('Home says "Not compared · Different text" only when there is no earlier session of the text', async ({ page }) => {
    await seed(page, [
      [12, 'rainbow', 186, 0.9],
      [1, 'wind', 191, 0.91],
    ]);
    await page.goto('./');
    await expect(page.getByTestId('change-nocomp')).toContainText('Not compared');
    await expect(page.getByTestId('change-nocomp')).toContainText('Different text');
  });

  test('two sessions of the same text are compared as before', async ({ page }) => {
    await seed(page, [
      [12, 'wind', 186, 0.9],
      [1, 'wind', 191, 0.91],
    ]);
    await page.goto('./#/session/p1');
    await expect(page.getByTestId('compare-nocomp')).toHaveCount(0);
    await expect(page.getByTestId('compare-pitch')).toBeVisible();
  });
});

test.describe('Progress, one text at a time', () => {
  test('the control lists the texts you have, starts on the latest text and switches the charts', async ({ page }) => {
    await seed(page, MIXED);
    await page.goto('./#/progress');
    const filter = page.getByTestId('passage-filter');
    await expect(filter.getByRole('button')).toHaveCount(2);
    await expect(page.getByTestId('filter-wind')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('filter-rainbow')).toContainText('7');
    await expect(page.getByTestId('filter-wind')).toContainText('2');
    // North Wind: its 2 sessions are the points, the 7 Rainbow sessions are faint squares, never joined or opened
    await expect(page.getByTestId('pt-pitch')).toHaveCount(2);
    await expect(page.getByTestId('faint-pitch')).toHaveCount(7);
    await expect(page.getByTestId('legend-faint')).toContainText('Rainbow');
    await expect(page.getByTestId('legend-faint')).toContainText('not compared');
    await page.getByTestId('filter-rainbow').click();
    await expect(page.getByTestId('filter-rainbow')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('pt-pitch')).toHaveCount(7);
    await expect(page.getByTestId('faint-pitch')).toHaveCount(2);
    await expect(page.getByTestId('legend-faint')).toContainText('North Wind');
    // the trend uses Rainbow alone: first 168 Hz to its latest 193 Hz (not the 191 Hz of the newest session, a North Wind one)
    await expect(page.getByTestId('trend-pitch')).toContainText('168 → 193 Hz');
    await expect(page.getByTestId('trend-nocomp')).toHaveCount(0);
  });

  test('with one text there is no control and no faint squares', async ({ page }) => {
    await seed(page, [
      [30, 'rainbow', 168, 0.94],
      [1, undefined, 175, 0.95],
    ]);
    await page.goto('./#/progress');
    await expect(page.getByTestId('pt-pitch')).toHaveCount(2);
    await expect(page.getByTestId('passage-filter')).toHaveCount(0);
    await expect(page.getByTestId('faint-pitch')).toHaveCount(0);
  });

  test('a text with one session so far asks for the second', async ({ page }) => {
    await seed(page, [
      [30, 'rainbow', 168, 0.94],
      [20, 'rainbow', 170, 0.94],
      [1, 'storm', 175, 0.95],
    ]);
    await page.goto('./#/progress');
    await expect(page.getByTestId('filter-storm')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('one-session')).toContainText('One session of this text');
    await page.getByTestId('filter-rainbow').click();
    await expect(page.getByTestId('pt-pitch')).toHaveCount(2);
  });
});

for (const [width, height] of [
  [390, 844],
  [1440, 900],
] as const)
  for (const scheme of ['light', 'dark'] as const)
    test(`axe clean, no overflow at ${width} px, ${scheme}: picker, result, Progress`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ colorScheme: scheme });
      await seed(page, MIXED);
      await toRead(page);
      await tile(page, 'bakery').click();
      await expect(page.getByTestId('compared-only')).toBeVisible();
      await clean(page, `picker ${width} ${scheme}`);
      await shot(page, `passage-pick-wind-${width}-${scheme}`);
      await page.goto('./#/session/p8');
      await expect(page.getByTestId('compare-nocomp')).toBeVisible();
      await clean(page, `result ${width} ${scheme}`);
      await shot(page, `passage-result-${width}-${scheme}`);
      await page.goto('./#/progress');
      await expect(page.getByTestId('faint-pitch').first()).toBeVisible();
      await clean(page, `progress ${width} ${scheme}`);
      await shot(page, `passage-progress-${width}-${scheme}`);
    });

// Offline, with a text other than Rainbow: the page loads and preloads, the network is cut, a Bakery reading (espeak-ng, a
// synthetic voice; made here, not committed) is analysed on its own graph and the Bakery result is a full one.
const espeak = spawnSync('espeak-ng', ['--version']).status === 0;
test('after the preload, offline: a Bakery reading is analysed on the Bakery graph, no request, and the session is Bakery', async ({ page, context }) => {
  test.skip(!espeak, 'espeak-ng is not installed');
  test.setTimeout(240_000);
  const wav = join(mkdtempSync(join(tmpdir(), 'vocalotl-bakery-')), 'bakery.wav');
  const text = readFileSync(resolve(import.meta.dirname, '../../crates/align/data/bakery.txt'), 'utf8');
  execFileSync('espeak-ng', ['-v', 'en-us', '-s', '160', '-w', wav, text]);
  const seen: string[] = [];
  context.on('request', (r) => {
    if (/^https?:/.test(r.url())) seen.push(`${r.method()} ${r.url()}`);
  });
  await page.goto('./');
  await page.evaluate(() => localStorage.setItem('vocalotl-passage', 'bakery'));
  await page.reload();
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.waitForFunction(() => (window as unknown as { __preload?: unknown }).__preload, null, { timeout: 30_000 });
  const pre = await page.evaluate(() => (window as unknown as { __preload: { bytes: number; ready: boolean } }).__preload);
  expect(pre.ready).toBe(true);
  // every passage's text and graph was fetched by the preload
  const files = await page.evaluate(() => performance.getEntriesByType('resource').map((r) => new URL(r.name).pathname));
  for (const f of ['rainbow', 'wind', 'bakery', 'storm']) {
    expect(files.some((p) => p.endsWith(`/data/${f}.txt`)), `${f}.txt`).toBe(true);
  }
  await context.setOffline(true);
  const mark = seen.length;
  await page.getByTestId('file-input').setInputFiles(wav);
  await expect(page.getByTestId('session-title')).toHaveText('Your result today', { timeout: 90_000 });
  await expect(page.getByTestId('pitch')).toBeVisible();
  await expect(page.getByTestId('session-passage')).toContainText('Bakery');
  expect(seen.slice(mark)).toEqual([]);
  const stored = await page.evaluate(
    () =>
      new Promise<string[]>((ok) => {
        const o = indexedDB.open('vocalotl');
        o.onsuccess = () => {
          const g = o.result.transaction('sessions').objectStore('sessions').getAll();
          g.onsuccess = () => ok(g.result.map((s: { passage?: string }) => s.passage ?? ''));
        };
      }),
  );
  expect(stored).toEqual(['bakery']);
});

// A file chosen on Home is of whichever text it reads: every passage graph is tried, the last one used first, and the session
// is stored with the one that matches. A reading of no passage still gets the wrong-text answer.
const speak = (text: string) => {
  const wav = join(mkdtempSync(join(tmpdir(), 'vocalotl-detect-')), 'reading.wav');
  execFileSync('espeak-ng', ['-v', 'en-us', '-s', '160', '-w', wav, text]);
  return wav;
};
const storedPassages = (page: Page) =>
  page.evaluate(
    () =>
      new Promise<string[]>((ok) => {
        const o = indexedDB.open('vocalotl');
        o.onsuccess = () => {
          const g = o.result.transaction('sessions').objectStore('sessions').getAll();
          g.onsuccess = () => ok(g.result.map((s: { passage?: string }) => s.passage ?? ''));
        };
      }),
  );
for (const id of Object.keys(TEXTS) as Id[])
  test(`a file of ${id} is stored as ${id} whichever text was used last`, async ({ page }) => {
    test.skip(!espeak, 'espeak-ng is not installed');
    test.setTimeout(240_000);
    const text = readFileSync(resolve(import.meta.dirname, `../../crates/align/data/${id}.txt`), 'utf8');
    const wav = speak(text);
    const last = id === 'storm' ? 'rainbow' : 'storm';
    await page.goto('./');
    await page.evaluate((l) => localStorage.setItem('vocalotl-passage', l), last);
    await page.reload();
    await expect(page.getByTestId('start-mic')).toBeVisible();
    const t0 = Date.now();
    await page.getByTestId('file-input').setInputFiles(wav);
    await expect(page.getByTestId('session-title')).toHaveText('Your result today', { timeout: 90_000 });
    console.log(`${id} file, last used ${last}: ${Date.now() - t0} ms to the result`);
    await expect(page.getByTestId('session-passage')).toContainText(TEXTS[id][0]);
    expect(await storedPassages(page)).toEqual([id]);
  });

test('a reading of no passage still gets the wrong-text answer, not a text', async ({ page }) => {
  test.skip(!espeak, 'espeak-ng is not installed');
  test.setTimeout(240_000);
  const wav = speak(
    'Yesterday the committee met in the old library to discuss the budget for the new bridge across the river. After a long debate about steel, concrete and the cost of labour, they agreed to postpone the vote until the engineers had finished their survey of the northern bank, where the ground was softer than expected.',
  );
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.getByTestId('file-input').setInputFiles(wav);
  // as before: analysed as the last text used, the result carries the "only N of M words" problem
  await expect(page.getByText(/Only \d+ of \d+ words from the passage were found/).first()).toBeAttached({ timeout: 90_000 });
  expect(await storedPassages(page)).toEqual(['rainbow']);
});
