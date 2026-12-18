// M3c perception estimate: every state at 390 and 1440, light and dark; axe; no overflow; nothing leaves the app; nothing on Home or Progress.
import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const fixture = JSON.parse(
  readFileSync(resolve(import.meta.dirname, '../src/lib/m3_parity.fixture.json'), 'utf8'),
) as { cases: { values: Record<string, number | null>; v_ln_s: number; p_true: number; less_certain: boolean }[] };

type Case = (typeof fixture.cases)[number];
const complete = (c: Case) => Object.values(c.values).every((v) => v !== null);
const pick = (lo: number, hi: number) =>
  fixture.cases.find((c) => complete(c) && !c.less_certain && c.p_true >= lo && c.p_true < hi)!;
const lessCertain = fixture.cases.find((c) => complete(c) && c.less_certain)!;

function cuesOf(c: Case, drop: string[] = []) {
  const v = c.values;
  const hz = (st: number | null) => 100 * 2 ** ((st as number) / 12);
  const scale = Math.exp(v.ln_s as number);
  const half = 1.959963984540054 * Math.sqrt(c.v_ln_s);
  return {
    f0MedianHz: hz(v.f0_med),
    f0MedianCi: [hz(v.f0_med) * 0.97, hz(v.f0_med) * 1.03],
    f0P90Hz: hz(v.f0_p90),
    f0SdSt: v.f0_sd,
    f0VoicedSeconds: 25,
    scale,
    scaleCi: [scale * Math.exp(-half), scale * Math.exp(half)],
    ceilingHz: 5000,
    vowelTokens: 50,
    f2NormMedian: drop.includes('f2n') ? null : v.f2n,
    sPeakHzMedian: drop.includes('ln_speak') ? null : Math.exp(v.ln_speak as number),
    vowelDispersion: drop.includes('vdisp') ? null : v.vdisp,
  };
}

const find = (id: string, status = 'pass', value = 0) => ({ id, status, value, detail: '' });
function session(id: string, daysAgo: number, cues: Record<string, unknown>, noisy = false) {
  return {
    id,
    createdAt: new Date(Date.now() - daysAgo * 86_400_000).toISOString(),
    source: 'microphone',
    device: { userAgent: 'seed', sampleRate: 16000 },
    appVersion: '0.1.0',
    result: {
      cues,
      passage: {
        durationS: 47,
        wordsInScript: 100,
        wordsFound: 100,
        garbageFrac: 0,
        creakFrac: 0,
        vowelConfMean: 0.9,
        vowelIntervals: 60,
        vowelTokens: 50,
        snrDb: noisy ? 6 : 31,
        clipFrac: 0,
      },
      checks: {
        peak_db: -18,
        clip_frac: 0,
        snr_db: noisy ? 6 : 31,
        findings: [
          find('level', 'pass', -18),
          find('clipping'),
          find('noise', noisy ? 'suspect' : 'pass', noisy ? 6 : 31),
          find('gate'),
          find('agc-release'),
          find('bandlimit', noisy ? 'suspect' : 'pass', 4000),
        ],
      },
      flags: [],
    },
  };
}

const STATES: Record<string, ReturnType<typeof session>> = {
  b1: session('b1', 9, cuesOf(pick(0, 0.1))),
  b2: session('b2', 8, cuesOf(pick(0.1, 0.35))),
  b3: session('b3', 7, cuesOf(pick(0.35, 0.65))),
  b4: session('b4', 6, cuesOf(pick(0.65, 0.9))),
  b5: session('b5', 5, cuesOf(pick(0.9, 1.01))),
  less: session('less', 4, cuesOf(lessCertain)),
  missing: session('missing', 3, cuesOf(pick(0.9, 1.01), ['vdisp'])),
  // too few usable cues: only the resonance is left (pitch unmeasured, no vowel or "s" cues)
  short: session('short', 2, {
    ...cuesOf(pick(0.9, 1.01), ['f2n', 'ln_speak', 'vdisp']),
    f0MedianHz: NaN,
    f0MedianCi: null,
    f0P90Hz: NaN,
    f0SdSt: NaN,
    f0VoicedSeconds: 1.4,
  }),
  noisy: session(
    'noisy',
    1,
    {
      ...cuesOf(pick(0.9, 1.01), ['f2n', 'ln_speak', 'vdisp']),
      f0MedianHz: NaN,
      f0MedianCi: null,
      f0P90Hz: NaN,
      f0SdSt: NaN,
    },
    true,
  ),
};

async function seed(page: Page, setting: 'on' | 'off' | null) {
  await page.addInitScript((s) => {
    if (sessionStorage.getItem('seeded-p')) return;
    sessionStorage.setItem('seeded-p', '1');
    if (s) localStorage.setItem('vocalotl-perception', s);
  }, setting);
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
  }, Object.values(STATES));
}

async function checkPage(page: Page, where: string) {
  await page.waitForTimeout(450); // dialogs and menus finish their fade
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
  expect(r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ') + ' ' + (n.any[0]?.message ?? '')).join(' | ')}`), `${where} axe`).toEqual([]);
}

const ORIGIN = new URL(process.env.E2E_BASE_URL ?? 'http://localhost:4173/').origin;
/// Requests that leave the app's own origin, or send data (anything but GET/HEAD).
const outside = (page: Page) => {
  const bad: string[] = [];
  page.on('request', (rq) => {
    const u = new URL(rq.url());
    const local = u.origin === ORIGIN || u.protocol === 'data:' || u.protocol === 'blob:';
    if (!local || (rq.method() !== 'GET' && rq.method() !== 'HEAD')) bad.push(`${rq.method()} ${rq.url()}`);
  });
  return bad;
};

const sizes = [
  { name: '390', width: 390, height: 844 },
  { name: '1440', width: 1440, height: 900 },
];
const schemes = ['light', 'dark'] as const;

for (const vp of sizes)
  for (const scheme of schemes)
    test(`result states at ${vp.name}, ${scheme}: bands, less certain, missing cue, too short, too noisy`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.emulateMedia({ colorScheme: scheme });
      const bad = outside(page);
      await seed(page, 'on');
      for (const [id, band] of [['b1', 1], ['b2', 2], ['b3', 3], ['b4', 4], ['b5', 5]] as const) {
        await page.goto(`./#/session/${id}`);
        const a = page.getByTestId('perception-answer');
        await expect(a).toHaveAttribute('data-band', String(band));
        await expect(a).toContainText(/masculine|feminine|either/);
        await expect(page.getByTestId('perception-cue')).toHaveCount(3);
        await expect(page.getByRole('list', { name: 'Cues that moved it most' })).toBeVisible();
        await expect(a).not.toContainText(/\d/);
        await checkPage(page, `${id} ${vp.name} ${scheme}`);
      }
      await page.goto('./#/session/less');
      await expect(page.getByTestId('perception-answer')).toHaveText('Less certain');
      await checkPage(page, `less ${vp.name} ${scheme}`);
      await page.goto('./#/session/missing');
      await expect(page.getByTestId('perception-missing')).toContainText('Vowel spread');
      await expect(page.getByTestId('perception-answer')).toHaveAttribute('data-band', '5');
      await checkPage(page, `missing ${vp.name} ${scheme}`);
      await page.goto('./#/session/short');
      await expect(page.getByTestId('perception-answer')).toHaveText('Too little speech');
      await expect(page.getByTestId('perception-new')).toBeVisible();
      await checkPage(page, `short ${vp.name} ${scheme}`);
      await page.goto('./#/session/noisy');
      await expect(page.getByTestId('perception-answer')).toHaveText('Too noisy');
      await checkPage(page, `noisy ${vp.name} ${scheme}`);
      expect(bad, 'nothing leaves the app').toEqual([]);
    });

for (const vp of sizes)
  for (const scheme of schemes)
    test(`invitation, menu, hide dialog, cues page, evidence page and settings at ${vp.name}, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.emulateMedia({ colorScheme: scheme });
      const bad = outside(page);
      await seed(page, null);
      // invitation first
      await page.goto('./#/session/b4');
      await expect(page.getByTestId('perception-invite')).toBeVisible();
      await expect(page.getByTestId('perception-card')).toHaveCount(0);
      await checkPage(page, `invite ${vp.name} ${scheme}`);
      // Not now: gone for this visit, asked again after a reload
      await page.getByTestId('perception-later').click();
      await expect(page.getByTestId('perception-invite')).toHaveCount(0);
      await page.reload();
      await expect(page.getByTestId('perception-invite')).toBeVisible();
      // Show
      await page.getByTestId('perception-show').click();
      await expect(page.getByTestId('perception-answer')).toHaveAttribute('data-band', '4');
      expect(await page.evaluate(() => localStorage.getItem('vocalotl-perception'))).toBe('on');
      // menu
      await page.getByTestId('perception-menu').click();
      await expect(page.getByTestId('perception-menu-why')).toBeVisible();
      await expect(page.getByTestId('perception-menu-hide')).toBeVisible();
      await checkPage(page, `menu ${vp.name} ${scheme}`);
      // hide dialog: keep
      await page.getByTestId('perception-menu-hide').click();
      const dlg = page.getByTestId('perception-hide-dialog');
      await expect(dlg).toBeVisible();
      await checkPage(page, `hide dialog ${vp.name} ${scheme}`);
      await dlg.getByRole('button', { name: 'Keep showing' }).click();
      await expect(page.getByTestId('perception-answer')).toBeVisible();
      // cues page: seven cues, five Experimental, two not
      await page.getByTestId('perception-why').click();
      await expect(page).toHaveURL(/#\/perception\?session=b4$/);
      const cues = page.getByTestId('perception-cues');
      await expect(cues.locator('> li')).toHaveCount(7);
      await expect(cues.locator('.badge', { hasText: 'Experimental' })).toHaveCount(5);
      for (const id of ['f0_med', 'ln_s'])
        await expect(page.getByTestId(`perception-cue-${id}`).locator('.badge')).toHaveCount(0);
      await expect(page.getByTestId('perception-cue-ln_s')).toContainText('%');
      await expect(page.getByTestId('perception-limit')).toContainText('can’t determine your gender');
      await checkPage(page, `why ${vp.name} ${scheme}`);
      // a tap opens the details of one cue
      await page.getByTestId('perception-cue-f0_sd').getByText('Details').click();
      await expect(page.getByTestId('perception-cue-f0_sd')).toContainText('2.6 st');
      await checkPage(page, `why open ${vp.name} ${scheme}`);
      // not measured
      await page.goto('./#/perception?session=missing');
      await expect(page.getByTestId('perception-cue-vdisp')).toContainText('Not measured');
      await checkPage(page, `why missing ${vp.name} ${scheme}`);
      // the unusual recording
      await page.goto('./#/perception?session=less');
      await expect(page.getByRole('heading', { name: 'No estimate: unusual recording' })).toBeVisible();
      await checkPage(page, `why less ${vp.name} ${scheme}`);
      // evidence: in-app tables, no links out
      await page.goto('./#/perception?session=b4');
      await page.getByTestId('perception-evidence-link').click();
      await expect(page).toHaveURL(/#\/perception\/evidence$/);
      await expect(page.getByRole('heading', { name: '1,254 held-out voices' })).toBeVisible();
      await expect(page.locator('a[href^="http"]')).toHaveCount(0);
      await checkPage(page, `evidence ${vp.name} ${scheme}`);
      // settings
      await page.goto('./#/settings');
      const sw = page.getByTestId('perception-switch');
      await expect(sw).toHaveAttribute('aria-checked', 'true');
      await checkPage(page, `settings on ${vp.name} ${scheme}`);
      // hide for good from the cues page; hidden everywhere, also on earlier results
      await page.goto('./#/perception?session=b4');
      await page.getByTestId('perception-hide').click();
      await page.getByTestId('perception-hide-dialog').getByRole('button', { name: 'Hide for good' }).click();
      await page.goto('./#/session/b1');
      await expect(page.getByTestId('perception-card')).toHaveCount(0);
      await expect(page.getByTestId('perception-invite')).toHaveCount(0);
      await expect(page.getByTestId('resonance')).toBeVisible();
      await page.goto('./#/settings');
      await expect(sw).toHaveAttribute('aria-checked', 'false');
      await checkPage(page, `settings off ${vp.name} ${scheme}`);
      await sw.click();
      await page.goto('./#/session/b1');
      await expect(page.getByTestId('perception-answer')).toHaveAttribute('data-band', '1');
      expect(bad, 'nothing leaves the app').toEqual([]);
    });

test('Never show: off for good, no invitation again', async ({ page }) => {
  await seed(page, null);
  await page.goto('./#/session/b4');
  await page.getByTestId('perception-never').click();
  await expect(page.getByTestId('perception-invite')).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId('resonance')).toBeVisible();
  await expect(page.getByTestId('perception-invite')).toHaveCount(0);
  await expect(page.getByTestId('perception-card')).toHaveCount(0);
});

test('resonance reads as a percentage of the reference on the Result tile', async ({ page }) => {
  await seed(page, 'off');
  await page.goto('./#/session/b4');
  const tile = page.getByTestId('resonance');
  await expect(tile).toContainText(/\d+\s*%/);
  await expect(tile).not.toContainText('scale');
  await expect(tile).not.toContainText(/\b[01]\.\d\d\b/);
});

test('the estimate never reaches Home, Progress verdicts or the goal text', async ({ page }) => {
  await seed(page, 'on');
  for (const h of ['./#/', './#/progress', './#/map']) {
    await page.goto(h);
    await page.waitForTimeout(300);
    const text = (await page.locator('body').innerText()).toLowerCase();
    const m = text.match(/may sound|may lean|could be either|less certain|heard as/);
    expect(m ? text.slice(Math.max(0, m.index! - 60), m.index! + 60) : null, h).toBeNull();
  }
});
