import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const fixtureSeconds = 44;
const DAY = 86_400_000;

interface Seed {
  id: string;
  daysAgo: number;
  f0: number;
  scale: number;
  pcm?: Int16Array;
  /** Findings and flags of a recording with one problem. */
  warn?: boolean;
}
function session(s: Seed) {
  const find = (id: string, status = 'pass', value = 0) => ({
    id,
    status,
    value,
    detail: '',
  });
  return {
    id: s.id,
    createdAt: new Date(Date.now() - s.daysAgo * DAY).toISOString(),
    source: 'microphone',
    device: { userAgent: 'seed', sampleRate: 16000 },
    appVersion: '0.1.0',
    audio: s.pcm
      ? { rate: 16000, samples: s.pcm.length, bytes: s.pcm.length * 2 }
      : undefined,
    result: {
      cues: {
        f0MedianHz: s.f0,
        f0MedianCi: [s.f0 * 0.97, s.f0 * 1.03],
        f0P90Hz: s.f0 * 1.3,
        f0SdSt: 3,
        f0VoicedSeconds: 25,
        ceilingHz: 5000,
        vowelTokens: 50,
        scale: s.scale,
        scaleCi: [s.scale - 0.025, s.scale + 0.025],
      },
      passage: {
        durationS: 47,
        wordsInScript: 100,
        wordsFound: 100,
        garbageFrac: 0,
        creakFrac: s.warn ? 0.06 : 0,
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
        findings: [
          find('level', 'pass', -18),
          find('clipping'),
          find('noise', 'pass', 31),
          find('gate'),
          find('agc-release'),
          find('bandlimit', s.warn ? 'suspect' : 'pass', 4000),
        ],
      },
      flags: s.warn
        ? [
            {
              id: 'bandlimit',
              level: 'problem',
              title: 'This microphone does not pick up high sounds.',
              fix: 'Use the built-in or a wired microphone.',
              effect: 'The effect on resonance is not known yet.',
            },
            {
              id: 'creaky',
              level: 'note',
              title: 'Some reading was creaky; it was left out of your pitch.',
              fix: '',
              effect: '',
            },
          ]
        : [],
    },
  };
}

async function seed(page: Page, list: Seed[]) {
  await page.goto('./');
  await expect(page.getByTestId('start-mic')).toBeVisible();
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

// Sessions 5 and 6 of 7 are the ones in the mockups (the no-recording and the past session).
const SEVEN: Seed[] = [
  { id: 's1', daysAgo: 40, f0: 180, scale: 0.95 },
  { id: 's2', daysAgo: 34, f0: 183, scale: 0.96 },
  { id: 's3', daysAgo: 28, f0: 185, scale: 0.96 },
  { id: 's4', daysAgo: 22, f0: 188, scale: 0.97 },
  { id: 's5', daysAgo: 20, f0: 186, scale: 0.97, warn: true },
  { id: 's6', daysAgo: 10, f0: 190, scale: 0.98, pcm: tone(20) },
  { id: 's7', daysAgo: 1, f0: 193, scale: 0.99, pcm: tone(5) },
];

test('every session has a page: open one from Progress, step with the arrows, open the latest from Home', async ({ page }) => {
  await seed(page, SEVEN);
  await page.goto('./#/progress');
  const rows = page.getByTestId('session-row');
  await expect(rows).toHaveCount(7);
  // rows are newest first: the third is session 5
  await rows.nth(2).getByTestId('open-session').click();
  await expect(page).toHaveURL(/#\/session\/s5$/);
  await expect(page.getByText('Session 5 of 7')).toBeVisible();
  await expect(
    page.getByRole('navigation').getByRole('link', { name: 'Progress' }),
  ).toHaveAttribute('aria-current', 'page');
  await expect(page.getByTestId('compare')).toContainText('Change to latest');
  await expect(page.getByTestId('compare-pitch')).toContainText(
    '186 → 193 Hz · difference only',
  );
  await expect(page.getByTestId('compare-resonance')).toContainText(
    'small enough that it may be measurement error',
  );
  // no stored recording: one line, and the numbers stay
  await expect(page.getByTestId('no-recording')).toContainText(
    'No recording saved.',
  );
  await expect(page.getByTestId('pitch')).toContainText('186');
  // the checks chip opens the checks, with the problem and its fix
  await page.getByTestId('checks-chip').click();
  await expect(page.getByTestId('flag-bandlimit')).toContainText(
    'does not pick up high sounds',
  );
  // next goes to session 6, which has its recording
  await page.getByTestId('next-session').click();
  await expect(page).toHaveURL(/#\/session\/s6$/);
  await expect(page.getByTestId('waveform')).toBeVisible();
  await expect(page.getByTestId('session-title')).not.toHaveText(
    'Your result today',
  );
  await page.getByTestId('prev-session').click();
  await expect(page.getByText('Session 5 of 7')).toBeVisible();
  // the map preview opens the Map focused on this session
  await page.getByTestId('explore-map').click();
  await expect(page).toHaveURL(/#\/map\?session=s5$/);
  // the map is focused on that session: "You" is its point (186 Hz, 0.97)
  await page.getByRole('application').focus();
  await page.keyboard.press('Home');
  await expect(
    page.getByRole('complementary', { name: 'Selected voice' }),
  ).toContainText('186 Hz');
  // Home's Latest card opens the latest session; there is no Next
  await page.goto('./#/');
  await page.getByTestId('open-latest').click();
  await expect(page).toHaveURL(/#\/session\/s7$/);
  await expect(page.getByText('Session 7 of 7')).toBeVisible();
  await expect(page.getByTestId('compare')).toContainText(
    'Change since previous',
  );
  await expect(page.getByTestId('next-session')).toHaveCount(0);
  // Back to Progress
  await page.getByTestId('back-progress').click();
  await expect(page).toHaveURL(/#\/progress$/);
});

test('a session that does not exist says so', async ({ page }) => {
  await page.goto('./#/session/nope');
  await expect(page.getByTestId('session-missing')).toContainText('not found');
  await page.getByRole('link', { name: 'Back to Progress' }).click();
  await expect(page).toHaveURL(/#\/progress$/);
});

test('delete: the menu asks first; Keep it changes nothing, Delete session removes it and goes to Progress', async ({ page }) => {
  await seed(page, SEVEN);
  await page.goto('./#/session/s6');
  await expect(page.getByTestId('waveform')).toBeVisible();
  await page.getByTestId('session-menu').click();
  await page.getByTestId('delete-this-session').click();
  const dialog = page.getByTestId('confirm-session-delete');
  await expect(dialog).toContainText('Delete this session?');
  await dialog.getByRole('button', { name: 'Keep session' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page).toHaveURL(/#\/session\/s6$/);
  await page.getByTestId('session-menu').click();
  await page.getByTestId('delete-this-session').click();
  await page.getByTestId('confirm-session-delete-yes').click();
  await expect(page).toHaveURL(/#\/progress$/);
  await expect(page.getByTestId('session-row')).toHaveCount(6);
  await page.goto('./#/session/s6');
  await expect(page.getByTestId('session-missing')).toBeVisible();
});

test('delete the recording only: the page turns into the no-recording state and keeps the numbers', async ({ page }) => {
  await seed(page, SEVEN);
  await page.goto('./#/session/s7');
  await expect(page.getByTestId('waveform')).toBeVisible();
  await page.getByTestId('session-menu').click();
  await page.getByTestId('delete-recording-only').click();
  await expect(page.getByTestId('confirm-session-delete')).toContainText(
    'Delete this recording?',
  );
  await page.getByTestId('confirm-session-delete-yes').click();
  await expect(page.getByTestId('no-recording')).toBeVisible();
  await expect(page.getByTestId('pitch')).toContainText('193');
  // the menu items that need audio are disabled now
  await page.getByTestId('session-menu').click();
  await expect(page.getByTestId('download-recording')).toHaveAttribute(
    'data-disabled',
    '',
  );
  await expect(page.getByTestId('delete-recording-only')).toHaveAttribute(
    'data-disabled',
    '',
  );
});

test('download recording gives a WAV file', async ({ page }) => {
  await seed(page, SEVEN);
  await page.goto('./#/session/s6');
  await expect(page.getByTestId('waveform')).toBeVisible();
  await page.getByTestId('session-menu').click();
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByTestId('download-recording').click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^vocalotl-.*\.wav$/);
});

test('the result right after a fake-microphone recording is its session page, and is a past session afterwards', async ({ page }) => {
  await seed(page, SEVEN.slice(0, 2));
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const t0 = Date.now(); // the fake device starts the file when the microphone opens
  await page.getByTestId('run-check').click();
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
  await page.getByTestId('continue').click();
  await page.getByTestId('start-reading').click();
  await page.waitForTimeout(
    Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()),
  );
  await page.getByTestId('stop-reading').click();
  await expect(page.getByTestId('session-title')).toHaveText(
    'Your result today',
    { timeout: 90_000 },
  );
  await expect(page).toHaveURL(/#\/session\/.+/);
  const url = page.url();
  await expect(page.getByTestId('storage-status')).toContainText(
    'Recording and results saved to this browser.',
  );
  await expect(page.getByTestId('waveform')).toBeVisible();
  await expect(page.getByTestId('compare')).toContainText(
    'Change since previous',
  );
  await expect(page.getByTestId('new-recording')).toBeVisible();
  await expect(
    page.getByRole('navigation').getByRole('link', { name: 'Home' }),
  ).toHaveAttribute('aria-current', 'page');
  // leaving and coming back: the same page, now with its date as the title (no storage status line)
  await page.getByRole('link', { name: 'Progress' }).first().click();
  await expect(page).toHaveURL(/#\/progress$/);
  await expect(page.getByTestId('sessions')).toBeVisible(); // Progress has rendered
  await page.goto(url);
  await expect(page.getByText('Session 3 of 3')).toBeVisible();
  await expect(page.getByTestId('storage-status')).toHaveCount(0);
  await expect(page.getByTestId('session-title')).not.toHaveText(
    'Your result today',
  );
});

for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`session page at ${width} px, ${scheme}: axe clean, no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
      await page.emulateMedia({ colorScheme: scheme });
      const scan = async (where: string) => {
        const r = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
        expect(
          r.violations.map(
            (v) =>
              `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
          ),
        ).toEqual([]);
        const overflow = await page.evaluate(
          () =>
            document.documentElement.scrollWidth -
            document.documentElement.clientWidth,
        );
        expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
      };
      await seed(page, SEVEN);
      await page.goto('./#/session/s6');
      await expect(page.getByTestId('waveform')).toBeVisible();
      await expect(page.getByTestId('dist-strip').first()).toBeVisible();
      await scan('past session');
      await page.getByTestId('checks-chip').click();
      await scan('past session, checks open');
      await page.getByTestId('session-menu').click();
      await expect(page.getByTestId('delete-this-session')).toBeVisible();
      await page.waitForTimeout(400); // the menu fades in (180 ms); contrast is measured at rest
      await scan('menu open');
      await page.keyboard.press('Escape');
      await page.goto('./#/session/s5');
      await expect(page.getByTestId('no-recording')).toBeVisible();
      await page.getByTestId('checks-chip').click();
      await scan('no recording, a problem found');
    });
  }
}

test('the result header belongs to the just-recorded session and ends at the first navigation away, even a quick there-and-back', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('storage-status')).toBeVisible({
    timeout: 90_000,
  });
  const hash = await page.evaluate(() => location.hash);
  await expect(page.getByTestId('session-title')).toHaveText(
    'Your result today',
  );
  // away and straight back in one task: both hashchange events run, the first one ends the result state
  await page.evaluate((h) => {
    location.hash = '#/progress';
    location.hash = h;
  }, hash);
  await expect(page).toHaveURL(new RegExp(`${hash.replace(/[/#]/g, '\\$&')}$`));
  await expect(page.getByTestId('session-title')).not.toHaveText(
    'Your result today',
  );
  await expect(page.getByTestId('storage-status')).toHaveCount(0);
  await expect(page.getByText(/Session 1 of 1/)).toBeVisible();
});
