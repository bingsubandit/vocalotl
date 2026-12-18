// Practice (M4c): the destination, live pitch and the three drills, with a synthetic microphone of known pitch.
// Privacy: no request beyond the site's own files while practising, nothing stored, attempt audio released on leave.
import AxeBuilder from '@axe-core/playwright';
import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { installFakeVoice, wavTone, type Voice } from './support/fakeVoice';

async function axe(page: Page, where: string) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'])
    .analyze();
  expect(
    r.violations.map((v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`),
  ).toEqual([]);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

/// Reference clips are stood in for by a generated tone (the real ones are unpacked only in the Pages build).
async function stubClips(page: Page) {
  const asked: string[] = [];
  await page.route('**/clips/**', (route) => {
    asked.push(new URL(route.request().url()).pathname);
    return route.fulfill({ status: 200, contentType: 'audio/wav', body: wavTone(190, 2) });
  });
  return asked;
}

function watch(context: BrowserContext) {
  const seen: { url: URL; method: string; body: string | null }[] = [];
  context.on('request', (r) => {
    if (!/^https?:/.test(r.url())) return;
    seen.push({ url: new URL(r.url()), method: r.method(), body: r.postData() });
  });
  return seen;
}

/// What this origin has stored: localStorage and the rows of the database.
const stored = (page: Page) =>
  page.evaluate(
    () =>
      new Promise<string>((ok) => {
        const ls = JSON.stringify(Object.entries(localStorage).sort());
        const req = indexedDB.open('vocalotl');
        req.onerror = () => ok(ls + '|no-db');
        req.onsuccess = () => {
          const db = req.result;
          const names = [...db.objectStoreNames];
          const counts: Record<string, number> = {};
          let left = names.length;
          if (!left) return ok(ls + '|empty');
          for (const n of names) {
            const c = db.transaction(n).objectStore(n).count();
            c.onsuccess = () => {
              counts[n] = c.result;
              if (!--left) {
                db.close();
                ok(ls + '|' + JSON.stringify(counts));
              }
            };
          }
        };
      }),
  );

const hz = async (page: Page) => Number((await page.getByTestId('pitch-hz').innerText()).replace(/[^\d]/g, '') || 0);

for (const [name, size] of [
  ['desktop 1280', { width: 1280, height: 900 }],
  ['mobile 390', { width: 390, height: 844 }],
] as const) {
  test.describe(name, () => {
    test.use({ viewport: size });

    test('Practice: live pitch and three drills, no "Soon", no live-resonance item, accessible', async ({ page }) => {
      await page.goto('./#/practice');
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Practice');
      await expect(page.getByTestId('open-live')).toBeVisible();
      for (const d of ['pitch', 'resonance', 'both']) await expect(page.getByTestId(`start-${d}`)).toBeVisible();
      await expect(page.getByText('Soon')).toHaveCount(0);
      await expect(page.getByText(/live resonance/i)).toHaveCount(0);
      await expect(page.getByText('Not saved to Progress.')).toBeVisible();
      await axe(page, 'practice');
    });

    test('live pitch, ready: Explore by default, nothing recorded, accessible', async ({ page }) => {
      await page.goto('./#/practice/live');
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Live pitch');
      await expect(page.getByTestId('live-state')).toHaveText('Ready');
      await expect(page.getByText('Not saved', { exact: true })).toBeVisible();
      await expect(page.getByTestId('aim-explore')).toHaveAttribute('aria-checked', 'true');
      await expect(page.getByText(/live resonance/i)).toHaveCount(0);
      await expect(page.getByTestId('live-start')).toBeVisible();
      await axe(page, 'live ready');
    });

    test('live pitch, live: reads a steady voice, flags a held jump, range and silence states', async ({ page }) => {
      const voice = await installFakeVoice(page);
      await page.goto('./#/practice/live');
      await page.getByTestId('live-start').click();
      await expect(page.getByTestId('live-state')).toHaveText('Listening');
      // silence first: no voice heard, then the note after 3 seconds
      await voice.set(0);
      await expect(page.getByTestId('voiced-off')).toBeVisible();
      await expect(page.getByTestId('silent-note')).toBeVisible({ timeout: 8000 });
      await axe(page, 'live silent');
      // a steady 190 Hz voice
      await voice.set(190);
      await expect(page.getByTestId('voiced-on')).toBeVisible();
      await expect.poll(() => hz(page), { timeout: 5000 }).toBeGreaterThan(186);
      expect(await hz(page)).toBeLessThan(194);
      await expect(page.getByText('F♯3')).toBeVisible();
      await expect(page.getByTestId('silent-note')).toHaveCount(0);
      // Keep, 180 to 200
      await page.getByTestId('aim-keep').click();
      await page.getByLabel('From', { exact: true }).fill('180');
      await page.getByLabel('to', { exact: true }).fill('200');
      await expect(page.getByTestId('in-range')).toBeVisible();
      await voice.set(230);
      await expect(page.getByTestId('above-range')).toBeVisible({ timeout: 5000 });
      await voice.set(190);
      await expect(page.getByTestId('in-range')).toBeVisible({ timeout: 5000 });
      await expect(page.getByTestId('pitch-trace').getByRole('img')).toHaveAttribute('aria-label', /Your range 180–200 Hz/);
      await axe(page, 'live keep');
      // a short octave error is flagged on the trace and not counted
      await voice.blip(95, 70, 190);
      await expect(page.getByTestId('pitch-trace').getByText(/octave jump/i)).toBeVisible({ timeout: 5000 });
      // an unsure newest reading shows a dash and the note (the pitch flips between octaves)
      const flip = (async () => {
        for (let i = 0; i < 40; i++) await voice.play([[95, 50], [190, 50]]);
      })();
      await expect(page.getByTestId('unsure-pill')).toBeVisible({ timeout: 8000 });
      // The note exists only while the newest reading is unsure, and the flip keeps ending that, so a click from outside can lose
      // the element between steps. Press the summary and read the opened text in one step, until the note is there to press.
      await expect
        .poll(
          () =>
            page.evaluate(() => {
              const d = document.querySelector('[data-testid="unsure-note"] details');
              if (!d) return false;
              d.querySelector('summary')!.click();
              const p = d.querySelector('p');
              return d.hasAttribute('open') && !!p && p.offsetParent !== null && /Open dot, not counted/.test(p.textContent ?? '');
            }),
          { timeout: 20_000 },
        )
        .toBe(true);
      await axe(page, 'live unsure');
      await flip;
      // Raise, with the line to stay above
      await page.getByTestId('aim-raise').click();
      await page.getByRole('spinbutton', { name: 'Aim above' }).fill('185');
      await expect(page.getByTestId('pitch-trace').getByRole('img')).toHaveAttribute('aria-label', /Aim above 185 Hz/);
      await page.getByTestId('live-stop').click();
      await expect(page.getByTestId('live-state')).toHaveText('Ready');
    });
  });
}

test('live pitch: no request beyond the site, nothing stored, works offline once loaded, latency measured', async ({
  page,
  context,
  baseURL,
}) => {
  const seen = watch(context);
  const voice = await installFakeVoice(page);
  await page.goto('./#/practice/live');
  await expect(page.getByTestId('live-start')).toBeVisible();
  await page.waitForLoadState('networkidle');
  await expect.poll(() => seen.some((r) => /dsp\.wasm$/.test(r.url.pathname))).toBe(true); // the worker has asked for the WASM
  await page.waitForTimeout(500);
  const before = await stored(page);
  const n0 = seen.length;
  await context.setOffline(true); // assets are loaded: from here nothing may be needed
  await page.getByTestId('live-start').click();
  await voice.set(190);
  await expect(page.getByTestId('voiced-on')).toBeVisible();
  await expect.poll(() => hz(page), { timeout: 5000 }).toBeGreaterThan(186);
  // a glide, so latency is measured on a moving pitch too
  for (let f = 190; f <= 230; f += 4) await voice.play([[f, 100]]);
  await page.waitForTimeout(500);
  const lat = await page.evaluate(() =>
    performance.getEntriesByName('vl-live-latency').map((e) => e.duration).sort((a, b) => a - b),
  );
  expect(lat.length).toBeGreaterThan(20);
  const median = lat[lat.length >> 1];
  const p95 = lat[Math.floor(lat.length * 0.95)];
  console.log(`live pitch latency, block arrival to frames ready (ms): median ${median.toFixed(1)}, p95 ${p95.toFixed(1)}, n ${lat.length}`);
  expect(median).toBeLessThan(150);
  await page.getByTestId('live-stop').click();
  await page.getByRole('button', { name: 'Close' }).click();
  await expect(page).toHaveURL(/#\/practice$/);
  await context.setOffline(false);
  // no request after the page had loaded; the earlier ones are the site's own files, GET, no query, no body
  expect(seen.slice(n0)).toEqual([]);
  const base = new URL(baseURL!);
  for (const r of seen) {
    expect(r.url.origin).toBe(base.origin);
    expect(r.method).toBe('GET');
    expect(r.url.search).toBe('');
    expect(r.body).toBeNull();
  }
  expect(await stored(page)).toBe(before);
});

test('live pitch works with the browser fake microphone (a recorded voice)', async ({ page }) => {
  await page.goto('./#/practice/live');
  await page.getByTestId('live-start').click();
  await expect(page.getByTestId('voiced-on')).toBeVisible({ timeout: 10_000 });
  await expect.poll(() => hz(page), { timeout: 8000 }).toBeGreaterThan(70);
  await page.getByTestId('live-stop').click();
});

test('a microphone that is blocked is explained, not a blank screen', async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('Permission denied', 'NotAllowedError'));
  });
  await page.goto('./#/practice/live');
  await page.getByTestId('live-start').click();
  await expect(page.getByTestId('error')).toContainText('microphone is blocked');
  await expect(page.getByTestId('live-state')).toHaveText('Ready');
});

async function drillPage(page: Page, voice: boolean) {
  const v = voice ? await installFakeVoice(page) : (undefined as unknown as Voice);
  const asked = await stubClips(page);
  // count the blob URLs made for playback and the ones released
  await page.addInitScript(() => {
    const w = window as unknown as { __blobs: Set<string> };
    w.__blobs = new Set();
    const c = URL.createObjectURL.bind(URL);
    const r = URL.revokeObjectURL.bind(URL);
    URL.createObjectURL = (o: Blob | MediaSource) => {
      const u = c(o);
      w.__blobs.add(u);
      return u;
    };
    URL.revokeObjectURL = (u: string) => {
      w.__blobs.delete(u);
      r(u);
    };
  });
  return { v, asked };
}

test('pitch drill: listen, try, replay, next step; the attempt is released on leave and nothing is stored', async ({
  page,
  context,
}) => {
  const { v, asked } = await drillPage(page, true);
  const seen = watch(context);
  await page.goto('./#/practice');
  await page.getByTestId('start-pitch').click();
  await expect(page).toHaveURL(/#\/practice\/drill\/pitch$/);
  await expect(page.getByTestId('drill-title')).toContainText('Pitch');
  await expect(page.getByRole('list', { name: 'Steps' }).locator('[aria-current="step"]')).toContainText('Listen');
  // goal-neutral: with no goal the drill opens on Explore, and a range can be chosen
  await expect(page.getByTestId('aim-explore')).toHaveAttribute('aria-checked', 'true');
  await page.getByTestId('aim-keep').click();
  await page.getByLabel('From', { exact: true }).fill('180');
  await page.getByLabel('to', { exact: true }).fill('200');
  // examples: the generated tone at the middle of the range, and a comparison voice (the clip is asked for only on play)
  await expect(page.getByText('190 Hz tone')).toBeVisible();
  expect(asked).toEqual([]);
  await page.getByRole('button', { name: /Play voice: Target/ }).click();
  await expect(page.getByRole('button', { name: /Stop voice: Target/ })).toBeVisible();
  await page.getByRole('button', { name: /Play voice: Voice/ }).click();
  await expect.poll(() => asked.length).toBeGreaterThan(0);
  expect(asked[0]).toMatch(/\/clips\/(webm|m4a)\/[\w-]+\.(webm|m4a)$/);
  await axe(page, 'drill pitch listen');
  const before = await stored(page);
  // try
  await page.getByTestId('start-attempt').click();
  await expect(page.getByRole('list', { name: 'Steps' }).locator('[aria-current="step"]')).toContainText('Try');
  await v.set(190);
  await expect(page.getByTestId('in-range')).toBeVisible({ timeout: 8000 });
  await axe(page, 'drill pitch try');
  await page.waitForTimeout(3500);
  await v.play([[95, 60], [190, 1000], [0, 300]]);
  await page.getByTestId('stop-attempt').click();
  // replay
  await expect(page.getByRole('list', { name: 'Steps' }).locator('[aria-current="step"]')).toContainText('Replay');
  const facts = page.getByTestId('facts');
  await expect(facts).toContainText('in range, of');
  await expect(facts).toContainText('unsure');
  await expect(facts).toContainText('190 Hz');
  await expect(page.getByTestId('next-step')).toBeVisible();
  await expect(page.getByRole('button', { name: /Play voice: your attempt/ }).first()).toBeVisible();
  await page.getByRole('button', { name: /Play voice: your attempt/ }).first().click();
  await expect(page.getByRole('button', { name: /Stop voice: your attempt/ }).first()).toBeVisible();
  await axe(page, 'drill pitch replay');
  expect(await page.evaluate(() => (window as unknown as { __blobs: Set<string> }).__blobs.size)).toBeGreaterThan(0);
  // leave: everything made for this drill is released, nothing was stored
  await page.getByTestId('back-to-practice').click();
  await expect(page).toHaveURL(/#\/practice$/);
  await expect
    .poll(() => page.evaluate(() => (window as unknown as { __blobs: Set<string> }).__blobs.size), { timeout: 2000 })
    .toBe(0);
  expect(await stored(page)).toBe(before);
  // no request but the site's files and the clip the person played: GET, no query, no body
  for (const r of seen) {
    expect(r.method).toBe('GET');
    expect(r.body).toBeNull();
    expect(r.url.search).toBe('');
    expect(r.url.pathname).toMatch(/\/(index\.html|assets\/[\w.-]+|data\/[\w.-]+|clips\/(webm|m4a)\/[\w.-]+)?$/);
  }
  // Progress shows no trace of the drill
  await page.goto('./#/progress');
  await expect(page.getByText(/drill/i)).toHaveCount(0);
});

test('resonance drill: three ways of one word, a word whose pitch drifts is set aside, examples by ear', async ({ page }) => {
  const { v } = await drillPage(page, true);
  await page.goto('./#/practice/drill/resonance');
  await expect(page.getByTestId('drill-title')).toContainText('Resonance');
  await page.getByText('Small and large?').click();
  await expect(page.getByText('Small: a smaller, lighter-sounding voice')).toBeVisible();
  await expect(page.getByText('2 words, one per attempt')).toBeVisible();
  await expect(page.getByText('heed', { exact: true }).first()).toBeVisible();
  await expect(page.getByText('hod')).toHaveCount(0);
  await expect(page.getByText(/live resonance/i)).toHaveCount(0);
  await page.getByTestId('middle').fill('190');
  await expect(page.getByTestId('mid-range')).toContainText('179–201 Hz');
  await expect(page.getByTestId('example')).toHaveCount(2);
  await axe(page, 'drill resonance listen');
  await page.getByTestId('start-attempt').click();
  // neutral and small at 190 Hz, large at 205 Hz (1.3 semitones off)
  await v.play([[190, 700], [0, 500], [189, 700], [0, 500], [205, 700], [0, 500]]);
  await expect(page.getByRole('list', { name: 'Steps' }).locator('[aria-current="step"]')).toContainText('Replay', { timeout: 10_000 });
  const res = page.getByTestId('word-result');
  await expect(res).toHaveCount(3);
  await expect(res.nth(0)).toContainText('usable');
  await expect(res.nth(1)).toContainText('usable');
  await expect(res.nth(2)).toContainText('set aside');
  await expect(res.nth(2)).toContainText(/st above/);
  await expect(page.getByTestId('facts')).toContainText('2 of 3');
  await expect(page.getByText('Compare by ear')).toBeVisible();
  await axe(page, 'drill resonance replay');
  // the next step offers the retry for the large word
  await expect(page.getByTestId('next-step')).toContainText('large');
});

test('both drill: a sentence, a pitch range and a resonance choice made by ear (no resonance value anywhere)', async ({ page }) => {
  const { v } = await drillPage(page, true);
  await page.goto('./#/practice/drill/both');
  await expect(page.getByTestId('sentence')).toContainText('When the sunlight strikes raindrops');
  await page.getByTestId('aim-keep').click();
  await page.getByLabel('From', { exact: true }).fill('180');
  await page.getByLabel('to', { exact: true }).fill('200');
  await page.getByTestId('res-raise').click();
  await expect(page.getByText('Brighter, by ear.')).toBeVisible();
  await expect(page.getByTestId('example').first()).toContainText('brighter');
  await axe(page, 'drill both listen');
  await page.getByTestId('start-attempt').click();
  await v.play([[190, 2500], [0, 300]]);
  await expect(page.getByText('Your pitch', { exact: true })).toBeVisible();
  await axe(page, 'drill both try');
  await page.getByTestId('stop-attempt').click();
  await expect(page.getByTestId('facts')).toContainText('median');
  await expect(page.getByTestId('facts')).not.toContainText(/resonance/i);
  await expect(page.getByTestId('next-go')).toHaveText(/New recording/);
  await axe(page, 'drill both replay');
});

test('goal-neutral: a drill and live pitch work with no goal, no target and no check-in', async ({ page }) => {
  const { v } = await drillPage(page, true);
  await page.goto('./#/practice/drill/pitch');
  await page.getByTestId('start-attempt').click(); // Explore: no range needed
  await v.play([[200, 1500]]);
  await page.getByTestId('stop-attempt').click();
  await expect(page.getByTestId('facts')).toContainText('counted voice');
  await expect(page.getByTestId('next-step')).toContainText('Choose a range');
});

test('unknown drill address goes Home; Practice stays the current page in the navigation', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('./#/practice/drill/nope');
  await expect(page.getByTestId('start-mic')).toBeVisible();
});

test.describe('mobile 390 drills', () => {
  test.use({ viewport: { width: 390, height: 844 } });
  for (const d of ['pitch', 'resonance', 'both'] as const) {
    test(`${d} drill on a phone: every step is accessible and fits the screen`, async ({ page }) => {
      const { v } = await drillPage(page, true);
      await page.goto(`./#/practice/drill/${d}`);
      if (d === 'resonance') await page.getByTestId('middle').fill('190');
      await axe(page, `${d} listen 390`);
      await page.getByTestId('start-attempt').click();
      await v.play(d === 'resonance' ? [[190, 700], [0, 500], [190, 700], [0, 500], [190, 700], [0, 1500]] : [[190, 2000]]);
      await axe(page, `${d} try 390`);
      if (d !== 'resonance') await page.getByTestId('stop-attempt').click();
      await expect(page.getByTestId('next-step')).toBeVisible({ timeout: 10_000 });
      await axe(page, `${d} replay 390`);
    });
  }
});
