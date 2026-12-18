import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';

// Progress, Home and Session compare claims (docs/design/mockups progress.html?v=none|up|down|nocomp, owner round 2:
// icon + a few words + the numbers). Seven synthetic sessions; the scenario sets the first and last pitch, and `nocomp`
// records the last two on another setup (sample rate), so the first cannot be compared with the latest.
const DAY = 86_400_000;
const SHOTS = process.env.CLAIMS_SHOTS;
type Scenario = 'none' | 'up' | 'down' | 'nocomp';
const PITCH: Record<Scenario, [number, number]> = {
  none: [168, 193],
  up: [150, 193],
  down: [245, 190],
  nocomp: [168, 193],
};
const WORDS: Record<Scenario, string> = {
  none: 'Pitch: no clear change',
  up: 'Pitch: clear rise',
  down: 'Pitch: clear drop',
  nocomp: 'Not compared',
};
const NUMS: Record<Scenario, string> = {
  none: '168 → 193 Hz · +2.4 st',
  up: '150 → 193 Hz · +4.4 st',
  down: '245 → 190 Hz · −4.4 st',
  nocomp: 'Different mic',
};

async function seed(page: Page, v: Scenario) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
  const [a, b] = PITCH[v];
  const rows = Array.from({ length: 7 }, (_, i) => {
    const f0 = a + ((b - a) * i) / 6;
    return {
      id: `c${i}`,
      createdAt: new Date(Date.now() - (56 - i * 9) * DAY).toISOString(),
      source: 'file',
      device: { userAgent: 'seed', sampleRate: v === 'nocomp' && i >= 5 ? 48000 : 16000 },
      appVersion: '0.1.0',
      methodVersion: 2,
      result: {
        cues: {
          f0MedianHz: f0,
          f0MedianCi: [f0 * 0.985, f0 * 1.015],
          f0P90Hz: f0 * 1.3,
          f0SdSt: 3,
          f0VoicedSeconds: 25,
          scale: 0.94 + i * 0.008,
          scaleCi: [0.92 + i * 0.008, 0.96 + i * 0.008],
          ceilingHz: 5000,
          vowelTokens: 50,
        },
        passage: { durationS: 60, wordsInScript: 100, wordsFound: 100, garbageFrac: 0, creakFrac: 0, vowelConfMean: 0.9, vowelIntervals: 60, vowelTokens: 50, snrDb: 30, clipFrac: 0 },
        checks: { findings: [] },
        flags: [],
      },
    };
  });
  await page.evaluate(async (list) => {
    const open = indexedDB.open('vocalotl');
    const db = await new Promise<IDBDatabase>((ok, fail) => {
      open.onsuccess = () => ok(open.result);
      open.onerror = () => fail(open.error);
    });
    const tx = db.transaction('sessions', 'readwrite');
    for (const r of list) tx.objectStore('sessions').put(r);
    await new Promise((ok) => (tx.oncomplete = ok));
    db.close();
  }, rows);
}

async function clean(page: Page, where: string) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze();
  expect(r.violations.map((x) => `${where}: ${x.id} ${x.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([]);
  const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(over, `${where}: horizontal overflow`).toBeLessThanOrEqual(0);
}
async function shot(page: Page, name: string, width: number, scheme: string) {
  if (!SHOTS || scheme !== 'light' || width !== 390) return;
  mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: `${SHOTS}/${name}-390.png`, fullPage: true });
}

for (const v of ['none', 'up', 'down', 'nocomp'] as const) {
  for (const width of [390, 1440]) {
    for (const scheme of ['light', 'dark'] as const) {
      test(`claims ${v} at ${width} px, ${scheme}: Progress, Home, Session`, async ({ page }) => {
        await page.setViewportSize({ width, height: 844 });
        await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
        await seed(page, v);

        await page.goto('./#/progress');
        await expect(page.getByTestId('charts')).toBeVisible();
        const nocomp = v === 'nocomp';
        if (nocomp) {
          await expect(page.getByTestId('trend-nocomp')).toContainText('Not compared');
          await expect(page.getByTestId('trend-nocomp')).toContainText('Different mic');
          await expect(page.getByTestId('trend-pitch')).toHaveCount(0);
          await expect(page.getByTestId('legend')).toContainText('Other mic');
          // the five older sessions are on another setup than the latest
          await expect(page.locator('[data-testid="pt-pitch"] .dot.other')).toHaveCount(5);
        } else {
          await expect(page.getByTestId('trend-pitch')).toContainText(WORDS[v]);
          await expect(page.getByTestId('trend-pitch')).toContainText(NUMS[v]);
          await expect(page.getByTestId('trend-scale')).toContainText('Resonance:');
          await expect(page.locator('[data-testid="pt-pitch"] .dot.other')).toHaveCount(0);
        }
        // the rule and the rates sit only inside "How we decide"
        const how = page.getByTestId('claims-how');
        await expect(how.getByText('Pitch 2 st')).toBeHidden();
        await expect(page.getByTestId('trend')).not.toContainText('1 in');
        await how.getByText('How we decide').click();
        await expect(how.getByText('Pitch 2 st')).toBeVisible();
        await expect(how).toContainText('3.8 st');
        await expect(page.getByTestId('legend')).not.toContainText('semitones above start');
        await clean(page, `progress ${v} ${width} ${scheme}`);
        await shot(page, `progress-${v}`, width, scheme);

        await page.goto('./');
        await expect(page.getByTestId('change')).toBeVisible();
        if (nocomp) {
          await expect(page.getByTestId('change-nocomp')).toContainText('Not compared');
        } else {
          await expect(page.getByTestId('change-pitch')).toContainText(WORDS[v]);
          await expect(page.getByTestId('change-pitch')).toContainText(NUMS[v]);
        }
        await clean(page, `home ${v} ${width} ${scheme}`);
        await shot(page, `home-${v}`, width, scheme);

        await page.goto('./#/session/c0');
        await expect(page.getByTestId('compare')).toContainText('Change to latest');
        if (nocomp) {
          await expect(page.getByTestId('compare-nocomp')).toContainText('Not compared');
        } else {
          await expect(page.getByTestId('compare-pitch')).toContainText(WORDS[v].replace('Pitch: ', 'Pitch '));
          await expect(page.getByTestId('compare-pitch')).toContainText(NUMS[v]);
        }
        await clean(page, `session ${v} ${width} ${scheme}`);
        await shot(page, `session-${v}`, width, scheme);
      });
    }
  }
}
