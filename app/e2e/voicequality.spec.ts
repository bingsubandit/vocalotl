import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Weight and breathiness card (Session) and charts (Progress): docs/design/mockups/session.html?q=... and progress.html?q=...
// States: noise, shift, nobase, gaps, device. Seeded sessions carry the voice measures `result.voice` stores.
const DAY = 86_400_000;
interface Seed {
  id: string;
  daysAgo: number;
  w?: number | null;
  c?: number | null;
  f0?: number;
  mic?: string;
}
const reading = (v: number | null | undefined) => ({
  value: v ?? null,
  unit: 'dB',
  usable: v == null ? 0 : 500,
  tier: 'measured',
  suppressed: v == null ? 'not-computed' : null,
});
function session(s: Seed) {
  const find = (id: string) => ({ id, status: 'pass', value: 0, detail: '' });
  const f0 = s.f0 ?? 190;
  return {
    id: s.id,
    createdAt: new Date(Date.now() - s.daysAgo * DAY).toISOString(),
    source: 'microphone',
    device: { userAgent: 'seed', label: s.mic ?? 'mic A', sampleRate: 16000 },
    appVersion: '0.1.0',
    result: {
      cues: {
        f0MedianHz: f0,
        f0MedianCi: [f0 * 0.97, f0 * 1.03],
        f0P90Hz: f0 * 1.3,
        f0SdSt: 3,
        f0VoicedSeconds: 25,
        ceilingHz: 5000,
        vowelTokens: 50,
        scale: 0.97,
        scaleCi: [0.94, 1.0],
      },
      passage: {
        durationS: 47,
        wordsInScript: 100,
        wordsFound: 100,
        garbageFrac: 0,
        creakFrac: 0,
        vowelConfMean: 0.9,
        vowelIntervals: 60,
        vowelTokens: 50,
        snrDb: 31,
        clipFrac: 0,
      },
      checks: {
        peak_db: -18,
        clip_frac: 0,
        snr_db: 31,
        findings: ['level', 'clipping', 'noise', 'gate', 'agc-release', 'bandlimit'].map(find),
      },
      flags: [],
      voice: {
        weight: {
          h1h2Star: reading(s.w),
          h2h4Star: reading(null),
          h1a3Star: reading(null),
          method: 'seed',
          formantCeilingHz: 5000,
          tokens: 30,
          frames: 500,
          trackerWorstErrorDb: 4.1,
        },
        cpps: { vowels: reading(s.c), method: 'seed', fit: 'robust' },
        conditions: { f0MedianHz: f0, problemFlags: [] },
      },
    },
  };
}
async function seed(page: Page, list: Seed[]) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await page.evaluate(
    async (sessions) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok, fail) => {
        open.onsuccess = () => ok(open.result);
        open.onerror = () => fail(open.error);
      });
      const tx = db.transaction(['sessions'], 'readwrite');
      for (const s of sessions) tx.objectStore('sessions').put(s);
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    list.map(session),
  );
}

const base = (n: number, w = 5, c = 14): Seed[] =>
  Array.from({ length: n }, (_, i) => ({
    id: `b${i + 1}`,
    daysAgo: 60 - i * 7,
    w: w + (i - 1) * 0.5,
    c: c + (i - 1) * 0.2,
  }));
// Weight baseline mean 5, breathiness 14; the sixth recording is the page under test.
const NOISE: Seed[] = [
  ...base(3),
  { id: 'n4', daysAgo: 30, w: 7, c: 14.8 },
  { id: 'n5', daysAgo: 20, w: 2, c: 15.3 },
  { id: 'n6', daysAgo: 10, w: 7.6, c: 14.5 },
];
const SHIFT: Seed[] = [
  ...base(3),
  { id: 'n4', daysAgo: 30, w: 7, c: 14.8 },
  { id: 'n5', daysAgo: 20, w: 7, c: 17 },
  { id: 'n6', daysAgo: 10, w: 7.6, c: 17.1 },
];
const GAPS: Seed[] = [
  ...base(3),
  { id: 'n4', daysAgo: 30, w: 7, c: 14.8 },
  { id: 'n5', daysAgo: 20, w: 7, c: 14.5 },
  { id: 'n6', daysAgo: 10, w: null, c: 14.5, f0: 190 * 2 ** (5 / 12) },
];
const DEVICE: Seed[] = [
  ...base(3),
  { id: 'n4', daysAgo: 30, w: 7, c: 14.8 },
  { id: 'n5', daysAgo: 20, w: 9, c: 15, mic: 'mic B' },
  { id: 'n6', daysAgo: 10, w: 30, c: 20, mic: 'mic B' },
];
const NOBASE: Seed[] = [
  { id: 'a1', daysAgo: 12, w: 5, c: 14 },
  { id: 'a2', daysAgo: 6, w: 6.2, c: 14.6 },
];

const row = (page: Page, k: 'weight' | 'breath') => page.getByTestId(`vq-${k}`);

test('session card, within noise: the dot, "Within noise", the values and no direction wording', async ({ page }) => {
  await seed(page, NOISE);
  await page.goto('./#/session/n6');
  const card = page.getByTestId('vq-card');
  await expect(card).toContainText('Weight and breathiness');
  await expect(card).toContainText('Experimental');
  await expect(row(page, 'weight')).toHaveAttribute('data-state', 'compared');
  // weight baseline mean 5 (4.5, 5, 5.5), reading 7.6: +2.6, inside the 3.2 dB band
  await expect(page.getByTestId('vq-weight-verdict')).toHaveText('Within noise');
  await expect(row(page, 'weight')).toContainText('+2.6 dB');
  // breathiness baseline 14, reading 14.5: +0.5 inside 2.7 dB
  await expect(page.getByTestId('vq-breath-verdict')).toHaveText('Within noise');
  // direction wording only inside the disclosure
  await expect(card).not.toContainText(/lighter|airier|clearer/);
  await page.getByTestId('how-measured').locator('summary').click();
  const how = page.getByTestId('vq-how');
  await expect(how).toContainText('usually goes with a lighter, airier sound');
  await expect(how).toContainText('cannot tell a light voice from a breathy one');
  await expect(how).toContainText('never compared with other voices');
  await expect(how).toContainText('about 3.2 dB');
  await expect(how).toContainText('The weight size is provisional.');
  await expect(how).not.toContainText('The sizes are provisional.');
  // no gender or health claim in the card
  await expect(card).not.toContainText(/female|male|gender|health claim/i);
});

test('session card stays short: no more than 40 words in any state', async ({ page }) => {
  for (const [list, sid] of [[NOISE, 'n6'], [SHIFT, 'n6'], [NOBASE, 'a2'], [GAPS, 'n6'], [DEVICE, 'n6']] as const) {
    await page.evaluate(() => indexedDB.deleteDatabase('vocalotl')).catch(() => {});
    await seed(page, list);
    await page.goto(`./#/session/${sid}`);
    const text = await page.getByTestId('vq-card').innerText();
    expect(text.split(/\s+/).filter(Boolean).length, text).toBeLessThanOrEqual(40);
  }
});

test('session card, shift: outside the band reads Higher (breathiness)', async ({ page }) => {
  await seed(page, SHIFT);
  await page.goto('./#/session/n6');
  await expect(page.getByTestId('vq-breath-verdict')).toHaveText('Higher');
  await expect(page.getByTestId('vq-weight-verdict')).toHaveText('Within noise');
  await expect(row(page, 'breath')).toContainText('+3.1 dB');
});

test('session card, not enough recordings: the plain value and its limit, how many you have', async ({ page }) => {
  await seed(page, NOBASE);
  await page.goto('./#/session/a2');
  await expect(row(page, 'weight')).toHaveAttribute('data-state', 'nobase');
  await expect(row(page, 'weight')).toContainText('6.2 dB');
  // the limit is the shaded band on the bar (its numbers are in the bar's label), not a "±" line beside the value
  await expect(page.getByTestId('vq-weight-limit')).toHaveAttribute('aria-label', /±5\.0 dB error/);
  await expect(page.getByTestId('vq-weight-limit')).toHaveAttribute('aria-label', /±3\.2 dB by chance/);
  await expect(page.getByTestId('vq-breath-limit')).toHaveAttribute('aria-label', /±2\.7 dB by chance/);
  await expect(page.getByTestId('vq-card')).not.toContainText('±');
  await expect(row(page, 'weight')).toContainText('No baseline 2/3');
  await expect(page.getByTestId('vq-weight-verdict')).toHaveCount(0);
});

test('session card, gaps: not measured, and pitch out of range', async ({ page }) => {
  await seed(page, GAPS);
  await page.goto('./#/session/n6');
  await expect(row(page, 'weight')).toContainText('Not measured');
  await expect(row(page, 'breath')).toHaveAttribute('data-state', 'f0');
  await expect(row(page, 'breath')).toContainText('Pitch out of range');
});

test('session card, another microphone: not compared; a baseline recording says so', async ({ page }) => {
  await seed(page, DEVICE);
  await page.goto('./#/session/n6');
  await expect(row(page, 'weight')).toHaveAttribute('data-state', 'device');
  await expect(row(page, 'weight')).toContainText('Other mic');
  await page.goto('./#/session/b2');
  await expect(row(page, 'weight')).toContainText('Baseline');
});

test('progress: one chart per measure with the caption; one setup change is marked', async ({ page }) => {
  await seed(page, SHIFT);
  await page.goto('./#/progress');
  const charts = page.getByTestId('vq-progress');
  await expect(charts).toContainText('Weight and breathiness');
  await expect(page.getByTestId('vq-chart-weight')).toBeVisible();
  await expect(page.getByTestId('vq-caption-weight')).toHaveText('All within noise');
  await expect(page.getByTestId('vq-caption-breath')).toContainText(
    'Last 2 above the band',
  );
  // the existing verdict cards do not mention voice quality
  await expect(page.getByTestId('trend')).not.toContainText(/weight|breath/i);
  await page.goto('./#/');
  await expect(page.locator('body')).not.toContainText(/weight and breathiness/i);
});

test('progress: before 3 recordings a grey card; other microphones are marked, not plotted', async ({ page }) => {
  await seed(page, NOBASE);
  await page.goto('./#/progress');
  await expect(page.getByTestId('vq-progress-nobase')).toContainText('No baseline 2/3');
  await seed(page, DEVICE);
  await page.goto('./#/progress');
  await expect(page.getByTestId('vq-progress')).toContainText('Other mic');
});

for (const width of [390, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`voice quality at ${width} px, ${scheme}: axe clean, no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
      await page.emulateMedia({ colorScheme: scheme });
      const scan = async (where: string) => {
        const r = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
        expect(
          r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`),
        ).toEqual([]);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
      };
      for (const [name, list, sid] of [
        ['noise', NOISE, 'n6'],
        ['gaps', GAPS, 'n6'],
        ['device', DEVICE, 'n6'],
        ['nobase', NOBASE, 'a2'],
      ] as const) {
        await page.evaluate(() => indexedDB.deleteDatabase('vocalotl')).catch(() => {});
        await seed(page, list);
        await page.goto(`./#/session/${sid}`);
        await expect(page.getByTestId('vq-card')).toBeVisible();
        await scan(`session ${name}`);
        await page.getByTestId('how-measured').locator('summary').click();
        await scan(`session ${name} disclosure`);
        await page.goto('./#/progress');
        await expect(page.getByTestId('trend')).toBeVisible().catch(() => {});
        await scan(`progress ${name}`);
      }
    });
  }
}
