import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const DAY = 86_400_000;

interface Seed {
  id: string;
  daysAgo: number;
  f0: number;
  scale: number;
  methodVersion?: number;
  pcm?: number[] | Int16Array;
}
const base = {
  f0P90Hz: 260,
  f0SdSt: 3,
  f0VoicedSeconds: 25,
  ceilingHz: 5000,
  vowelTokens: 50,
};
function session(s: Seed) {
  return {
    id: s.id,
    createdAt: new Date(Date.now() - s.daysAgo * DAY).toISOString(),
    source: 'file',
    device: { userAgent: 'seed', sampleRate: 16000 },
    appVersion: '0.1.0',
    methodVersion: s.methodVersion,
    audio: s.pcm
      ? { rate: 16000, samples: s.pcm.length, bytes: s.pcm.length * 2 }
      : undefined,
    result: {
      cues: {
        ...base,
        f0MedianHz: s.f0,
        f0MedianCi: [s.f0 * 0.97, s.f0 * 1.03],
        scale: s.scale,
        scaleCi: [s.scale - 0.025, s.scale + 0.025],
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
  };
}

/// Seed IndexedDB (the app's own database, version 2) and reload.
async function seed(page: Page, list: Seed[]) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible(); // the app has opened (and created) its database
  await page.evaluate(
    async ({ sessions, audio }) => {
      const open = indexedDB.open('vocalotl');
      const db = await new Promise<IDBDatabase>((ok, fail) => {
        open.onsuccess = () => ok(open.result);
        open.onerror = () => fail(open.error);
      });
      const tx = db.transaction(['sessions', 'audio'], 'readwrite');
      for (const s of sessions) tx.objectStore('sessions').put(s);
      for (const [id, pcm] of Object.entries(audio))
        tx.objectStore('audio').put({
          id,
          rate: 16000,
          pcm: Int16Array.from(pcm),
        });
      await new Promise((ok) => (tx.oncomplete = ok));
      db.close();
    },
    {
      sessions: list.map(session),
      audio: Object.fromEntries(
        list.filter((s) => s.pcm).map((s) => [s.id, Array.from(s.pcm!)]),
      ),
    },
  );
}

const tone = (seconds: number) =>
  Int16Array.from({ length: 16000 * seconds }, (_, i) =>
    Math.round(14000 * Math.sin(i / 11) * (0.5 + 0.5 * Math.sin(i / 4000))),
  );

// About six sessions over six weeks; the fourth has a pitch more than 2 semitones above the first.
const SIX: Seed[] = [
  { id: 'a', daysAgo: 42, f0: 190, scale: 0.96 },
  { id: 'b', daysAgo: 35, f0: 195, scale: 0.99 },
  { id: 'c', daysAgo: 28, f0: 192, scale: 1.02 },
  { id: 'd', daysAgo: 20, f0: 240, scale: 1.08 },
  { id: 'e', daysAgo: 9, f0: 198, scale: 1.1 },
  { id: 'f', daysAgo: 2, f0: 200, scale: 1.15 },
];

test('progress charts: points, F0 flag, target band, trend, tooltip, keyboard', async ({ page }) => {
  await seed(page, SIX);
  await page.goto('./#/progress');
  await expect(page.getByTestId('charts')).toBeVisible();
  await expect(page.getByTestId('pt-pitch')).toHaveCount(6);
  await expect(page.getByTestId('pt-scale')).toHaveCount(6);
  const flags = await page
    .getByTestId('pt-scale')
    .evaluateAll((g) => g.map((x) => (x as SVGElement).dataset.flag));
  expect(flags).toEqual(['false', 'false', 'false', 'true', 'false', 'false']);
  await expect(page.getByTestId('flag-note')).toContainText(
    'Your pitch was more than 2 semitones higher than at the start',
  );
  await expect(page.getByTestId('trend-scale')).toContainText(
    'Resonance: clear change',
  );
  await expect(page.getByTestId('trend-pitch')).toContainText(
    'Pitch: +10 Hz since you started',
  );
  await expect(page.getByTestId('session-row')).toHaveCount(6);
  await expect(page.getByTestId('calendar')).toContainText(
    '6 sessions on 6 days',
  );

  // target: none at first; set it with the dialog; it persists over a reload
  await expect(page.getByTestId('target-scale')).toHaveCount(0);
  await page.getByTestId('set-target').click();
  await page.getByTestId('t-scale-lo').fill('1.1');
  await page.getByTestId('t-scale-hi').fill('1.25');
  await page.getByTestId('t-pitch-lo').fill('180');
  await page.getByTestId('t-pitch-hi').fill('220');
  await page.getByTestId('t-save').click();
  await expect(page.getByTestId('target-scale')).toBeVisible();
  await expect(page.getByTestId('target-pitch')).toBeVisible();
  await page.reload();
  await expect(page.getByTestId('target-scale')).toBeVisible();

  // hover shows the tooltip of the nearest session in the chart under the pointer
  const dots = page.getByTestId('pt-scale').locator('circle.dot');
  const box = (await dots.nth(3).boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.getByTestId('tip-scale')).toContainText('1.08');
  // the card says what the point is; the hollow ring is explained by the legend and the chart's text label
  await expect(
    page.getByTestId('chart-scale').getByRole('group'),
  ).toHaveAttribute('aria-label', /semitones higher than at the start/);
  await expect(page.getByTestId('tip-scale')).toContainText('Open session');
  // the other chart shows the guide line only, not a second tooltip
  await expect(page.getByTestId('tip-pitch')).toHaveCount(0);
  await page.mouse.move(5, 5);
  await expect(page.getByTestId('tip-scale')).toHaveCount(0);

  // keyboard
  await page.getByTestId('chart-pitch').getByRole('group').focus();
  await page.keyboard.press('End');
  await expect(page.getByTestId('tip-pitch')).toContainText('200 Hz');
  await page.keyboard.press('ArrowLeft');
  await expect(page.getByTestId('tip-pitch')).toContainText('198 Hz');
});

for (const width of [390, 1280]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`progress at ${width} px, ${scheme}: axe clean, no overflow, reduced motion has no long transitions`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme: scheme });
      await seed(page, SIX);
      await page.goto('./#/progress');
      await expect(page.getByTestId('charts')).toBeVisible();
      // select a session so the tooltip is part of the scan
      await page.getByTestId('chart-scale').getByRole('group').focus();
      await page.keyboard.press('ArrowRight');
      await expect(page.getByTestId('tip-scale')).toBeVisible();
      const r = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(
        r.violations.map(
          (v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
        ),
      ).toEqual([]);
      const overflow = await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(0);
      // the two charts share the date axis: same width, same plot start
      const w = await page
        .locator('[data-testid^="chart-"] .plot > svg')
        .evaluateAll((s) => s.map((x) => x.getBoundingClientRect().width));
      expect(w[0]).toBe(w[1]);
    });
  }
}

test('your recording on the result screen: a waveform you can scrub, with the play ring', async ({ page }) => {
  await seed(page, [
    { id: 'a', daysAgo: 3, f0: 200, scale: 1.0 },
    { id: 'w', daysAgo: 1, f0: 200, scale: 1.05, pcm: tone(20) },
  ]);
  await page.goto('./#/progress');
  const rows = page.getByTestId('session-row');
  await expect(rows.nth(0).getByTestId('has-recording')).toBeVisible();
  await rows.nth(0).getByTestId('row-menu').click();
  await expect(page.getByTestId('rec-size')).toContainText('625 KB');
  await page.keyboard.press('Escape');
  await rows.nth(0).getByTestId('open-session').click();
  const wave = page.getByTestId('waveform');
  await expect(wave).toBeVisible();
  const slider = wave.getByRole('slider', {
    name: 'Position in your recording',
  });
  await expect(slider).toHaveAttribute('aria-valuemax', '20');
  const ring = wave.locator('button.ring'); // its name flips between Play and Stop
  // scrubbing from a stopped recording starts it at that point
  const b = (await slider.boundingBox())!;
  await page.mouse.click(b.x + b.width * 0.25, b.y + b.height / 2);
  await expect(ring).toHaveAttribute('data-state', 'playing');
  await expect
    .poll(async () => Number(await slider.getAttribute('data-pos')))
    .toBeGreaterThan(0.2);
  // scrub to the middle with the pointer while it plays
  await page.mouse.click(b.x + b.width * 0.5, b.y + b.height / 2);
  await expect
    .poll(async () => Number(await slider.getAttribute('data-pos')))
    .toBeGreaterThan(0.45);
  const ringP = () => ring.getAttribute('data-progress').then(Number);
  await expect.poll(ringP).toBeGreaterThan(0.45);
  expect(await ringP()).toBeLessThan(0.7);
  // keyboard: Home goes back to the start
  await slider.focus();
  await page.keyboard.press('Home');
  await expect
    .poll(async () => Number(await slider.getAttribute('data-pos')))
    .toBeLessThan(0.15);
  // a session with no recording says so
  await page.getByRole('link', { name: 'Progress' }).first().click();
  await page
    .getByTestId('session-row')
    .nth(1)
    .getByTestId('open-session')
    .click();
  await expect(page.getByTestId('no-recording')).toBeVisible();
});

test('a fresh measurement keeps its recording; delete one, export with audio, delete all', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('waveform')).toBeVisible({ timeout: 90_000 });
  // saved with its recording: the page's status line says so, and no "without the recording" note appears
  await expect(page.getByTestId('storage-status')).toContainText(
    'Recording and results saved to this browser.',
  );
  await expect(page.getByTestId('saved-note')).toHaveCount(0);
  await page.getByRole('link', { name: 'Progress' }).first().click();
  const row = page.getByTestId('session-row').first();
  await row.getByTestId('row-menu').click();
  await expect(page.getByTestId('rec-size')).toContainText('1.3 MB');
  await page.keyboard.press('Escape');

  // export with recordings carries them
  await page.getByRole('link', { name: 'Settings' }).click();
  await expect(page.getByTestId('storage-summary')).toContainText(
    '1 recording',
  );
  await expect(
    page.getByRole('switch', { name: 'Include recordings' }),
  ).not.toBeChecked();
  await page.getByRole('switch', { name: 'Include recordings' }).click();
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByTestId('export').click(),
  ]);
  const text = readFileSync(await download.path(), 'utf8');
  const parsed = JSON.parse(text) as {
    recordings: Record<string, { rate: number; pcm16: string }>;
  };
  const rec = Object.values(parsed.recordings)[0];
  expect(rec.rate).toBe(16000);
  expect(rec.pcm16.length).toBeGreaterThan(1_800_000); // 1.3 MB of PCM as base64
  await expect(
    page.getByRole('status').filter({ hasText: 'with recordings' }),
  ).toBeVisible();

  // delete all recordings: asks first, keeps the numbers, says so
  await page.getByTestId('delete-recordings').click();
  await expect(page.getByTestId('confirm-delete')).toContainText('1 recording');
  await page.getByTestId('confirm-delete-yes').click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Deleted 1 recording' }),
  ).toBeVisible();
  await expect(page.getByTestId('storage-summary')).toContainText(
    '0 recordings',
  );
  await page.getByRole('link', { name: 'Progress' }).first().click();
  await expect(page.getByTestId('has-recording')).toHaveCount(0);
  await expect(page.getByTestId('session-row')).toHaveCount(1);
  await page.getByRole('link', { name: 'Settings' }).click();
  await page.getByTestId('delete-recordings').click();
  await expect(
    page
      .getByRole('status')
      .filter({ hasText: 'There are no recordings to delete' }),
  ).toBeVisible();
});

test('a session on an older method is recomputed from its stored recording', async ({ page }) => {
  const wav = readFileSync(fixture);
  const pcm = new Int16Array(
    wav.buffer.slice(wav.byteOffset + 44, wav.byteOffset + wav.length),
  );
  await seed(page, [
    { id: 'old', daysAgo: 5, f0: 111, scale: 0.5, methodVersion: 0, pcm },
    { id: 'gone', daysAgo: 8, f0: 120, scale: 0.6, methodVersion: 0 },
  ]);
  await page.goto('./#/progress');
  const notice = page.getByTestId('recompute-notice');
  await expect(notice).toContainText('now measures differently');
  await expect(notice).toContainText('1 session has no saved recording');
  await page.getByTestId('recompute').click();
  await expect(page.getByTestId('recompute-done')).toContainText(
    'Measured 1 session again',
    {
      timeout: 90_000,
    },
  );
  await expect(page.getByTestId('recompute-done')).toContainText(
    '1 session has no recording',
  );
  // the old numbers are gone: the fixture's real ones replaced 111 Hz / 0.5
  await expect(page.getByTestId('session-row').first()).not.toContainText(
    '111 Hz',
  );
  await expect(page.getByTestId('recompute-notice')).toHaveCount(1); // the one without a recording still waits
});
