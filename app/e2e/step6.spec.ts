import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Design v3 step 6, the Progress screen: the crosshair and card (hover and keyboard), the time range, every history row
// and calendar day opening its session, the empty and one-session states, axe at three widths in both schemes, and the
// Map's "Play mine, then this voice" in a real browser (carry-over from step 5).
const DAY = 86_400_000;
interface Seed {
  id: string;
  daysAgo: number;
  f0: number;
  scale: number;
  pcm?: Int16Array;
}
function session(s: Seed) {
  return {
    id: s.id,
    createdAt: new Date(Date.now() - s.daysAgo * DAY).toISOString(),
    source: 'file',
    device: { userAgent: 'seed', sampleRate: 16000 },
    appVersion: '0.1.0',
    methodVersion: 2,
    scaleCriterion: 'fuse',
    audio: s.pcm
      ? { rate: 16000, samples: s.pcm.length, bytes: s.pcm.length * 2 }
      : undefined,
    result: {
      cues: {
        f0MedianHz: s.f0,
        f0MedianCi: [s.f0 * 0.97, s.f0 * 1.03],
        f0P90Hz: 260,
        f0SdSt: 3,
        f0VoicedSeconds: 25,
        scale: s.scale,
        scaleCi: [s.scale - 0.025, s.scale + 0.025],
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
    Math.round(14000 * Math.sin(i / 11)),
  );
const SIX: Seed[] = [
  { id: 'a', daysAgo: 42, f0: 190, scale: 0.96 },
  { id: 'b', daysAgo: 35, f0: 195, scale: 0.99 },
  { id: 'c', daysAgo: 28, f0: 192, scale: 1.02 },
  { id: 'd', daysAgo: 20, f0: 240, scale: 1.08 },
  { id: 'e', daysAgo: 9, f0: 198, scale: 1.1 },
  { id: 'f', daysAgo: 2, f0: 200, scale: 1.15, pcm: tone(2) },
];

test('hover: a crosshair on both charts, one card with both values, a click opens the session', async ({ page }) => {
  await seed(page, SIX);
  await page.goto('./#/progress');
  await expect(page.getByTestId('charts')).toBeVisible();
  const dot = page.getByTestId('chart-pitch').locator('circle.dot').nth(4);
  const box = (await dot.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  const tip = page.getByTestId('tip-pitch');
  await expect(tip).toContainText('198 Hz');
  await expect(tip).toContainText('1.10'); // the resonance value too
  await expect(tip).toContainText('Open session');
  // the guide line and the ring are on both charts, the card only on the one under the pointer
  await expect(page.locator('.guide')).toHaveCount(2);
  await expect(page.getByTestId('tip-scale')).toHaveCount(0);
  // the session's row in the list is washed too
  await expect(page.getByTestId('session-row').nth(1)).toHaveClass(/is-hover/);
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page).toHaveURL(/#\/session\/e$/);
});

test('keyboard: Tab to a chart shows the latest session, arrows move, Enter opens it', async ({ page }) => {
  await seed(page, SIX);
  await page.goto('./#/progress');
  await expect(page.getByTestId('charts')).toBeVisible();
  const group = page.getByTestId('chart-scale').getByRole('group');
  for (let i = 0; i < 40; i++) {
    await page.keyboard.press('Tab');
    if (await group.evaluate((g) => g === document.activeElement)) break;
  }
  await expect(group).toBeFocused();
  await expect(page.getByTestId('tip-scale')).toContainText('1.15');
  await page.keyboard.press('ArrowLeft');
  await expect(page.getByTestId('tip-scale')).toContainText('1.10');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#\/session\/e$/);
});

test('every history row opens its own session page; the calendar days do too', async ({ page }) => {
  await seed(page, SIX);
  await page.goto('./#/progress');
  const rows = page.getByTestId('session-row');
  await expect(rows).toHaveCount(6);
  const ids = ['f', 'e', 'd', 'c', 'b', 'a'];
  for (const [i, id] of ids.entries()) {
    await page.goto('./#/progress');
    await rows.nth(i).getByTestId('open-session').click();
    await expect(page).toHaveURL(new RegExp(`#/session/${id}$`));
    await expect(page.getByTestId('session-title')).toBeVisible();
  }
  await page.goto('./#/progress');
  const days = page.getByRole('button', { name: /^Open session, / });
  await expect(days).toHaveCount(6);
  await days.first().click();
  await expect(page).toHaveURL(/#\/session\/[a-f]$/);
  await expect(page.getByTestId('session-title')).toBeVisible();
});

test('time range: 1M leaves the older sessions out of the charts, not out of the list', async ({ page }) => {
  await seed(page, SIX);
  await page.goto('./#/progress');
  await expect(page.getByTestId('pt-pitch')).toHaveCount(6); // 3M
  await page.getByRole('button', { name: '1M' }).click();
  await expect(page.getByTestId('pt-pitch')).toHaveCount(4); // 28, 20, 9 and 2 days ago
  await expect(page.getByTestId('session-row')).toHaveCount(6);
  await page.getByRole('button', { name: 'All' }).click();
  await expect(page.getByTestId('pt-pitch')).toHaveCount(6);
});

test('empty and one-session states', async ({ page }) => {
  await page.goto('./#/progress');
  await expect(page.getByTestId('no-sessions')).toContainText(
    'No sessions yet',
  );
  await expect(page.getByTestId('empty-record')).toBeVisible();
  await expect(page.getByTestId('charts')).toHaveCount(0);
  await seed(page, [SIX[0]]);
  await page.goto('./#/progress');
  await expect(page.getByTestId('one-session')).toContainText(
    'Make a new recording on another day',
  );
  await expect(page.getByTestId('session-row')).toHaveCount(1);
  await expect(page.getByTestId('charts')).toHaveCount(0);
});

for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`progress at ${width} px, ${scheme}: axe clean with the card open, no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme: scheme });
      await seed(page, SIX);
      await page.goto('./#/progress');
      await expect(page.getByTestId('charts')).toBeVisible();
      await page.getByTestId('chart-pitch').getByRole('group').focus();
      await page.keyboard.press('ArrowLeft');
      await expect(page.getByTestId('tip-pitch')).toBeVisible();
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
    });
  }
}

test('Map: "Play mine, then this voice" plays your recording, then the voice clip (fake audio)', async ({ page }) => {
  // every reference clip request gets a short WAV, so the test needs no clip files
  const wav = (() => {
    const n = 8000;
    const b = Buffer.alloc(44 + n * 2);
    b.write('RIFF', 0);
    b.writeUInt32LE(36 + n * 2, 4);
    b.write('WAVEfmt ', 8);
    b.writeUInt32LE(16, 16);
    b.writeUInt16LE(1, 20);
    b.writeUInt16LE(1, 22);
    b.writeUInt32LE(16000, 24);
    b.writeUInt32LE(32000, 28);
    b.writeUInt16LE(2, 32);
    b.writeUInt16LE(16, 34);
    b.write('data', 36);
    b.writeUInt32LE(n * 2, 40);
    for (let i = 0; i < n; i++)
      b.writeInt16LE(Math.round(8000 * Math.sin(i / 9)), 44 + i * 2);
    return b;
  })();
  await page.route(/\/clips\/(webm|m4a)\//, (r) =>
    r.fulfill({ status: 200, contentType: 'audio/wav', body: wav }),
  );
  await page.addInitScript(() => {
    const w = window as unknown as { __plays: string[] };
    w.__plays = [];
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      w.__plays.push(this.currentSrc || this.src);
      return play.call(this);
    };
  });
  await seed(page, [
    { id: 'me', daysAgo: 1, f0: 190, scale: 1.0, pcm: tone(1) },
  ]);
  const clip = await page.evaluate(async () => {
    const r = await (await fetch('./data/reference.json')).json();
    const i = r.clip.findIndex((c: string) => !!c);
    return r.clip[i] as string;
  });
  await page.goto(`./#/map?voice=${encodeURIComponent(clip)}&session=me`);
  const inspector = page.getByTestId('inspector');
  await expect(inspector).toContainText(/(Female|Male) voice/);
  await inspector
    .getByRole('button', { name: 'Play mine, then this voice' })
    .click();
  await expect
    .poll(
      () =>
        page.evaluate(
          () => (window as unknown as { __plays: string[] }).__plays.length,
        ),
      { timeout: 15_000 },
    )
    .toBe(2);
  const plays = await page.evaluate(
    () => (window as unknown as { __plays: string[] }).__plays,
  );
  expect(plays[0]).toMatch(/^blob:/); // your recording first
  expect(plays[1]).toContain(`/clips/`); // then the voice's clip
  expect(plays[1]).toContain(clip);
});
