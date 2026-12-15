import { expect, test, type Page } from '@playwright/test';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, '../tests/fixtures/fixture.wav');
const TITLES = {
  '#/': /See how your voice compares/,
  '#/progress': /^Progress$/,
  '#/map': /^Map$/,
  '#/practice': /^Practice$/,
  '#/settings': /^Settings$/,
};

for (const [name, size] of [
  ['mobile 390', { width: 390, height: 844 }],
  ['desktop 1280', { width: 1280, height: 800 }],
] as const) {
  test.describe(name, () => {
    test.use({ viewport: size });
    const mobile = size.width < 640;
    const navLabel = mobile ? 'Main (mobile)' : 'Main';

    test('navigation: one nav visible, icon and label, active state, no overflow', async ({ page }) => {
      await page.goto('./');
      const nav = page.getByRole('navigation', { name: navLabel, exact: true });
      await expect(nav).toBeVisible();
      await expect(
        page.getByRole('navigation', {
          name: mobile ? 'Main' : 'Main (mobile)',
          exact: true,
        }),
      ).toBeHidden();
      for (const [hash, label] of [
        ['#/progress', 'Progress'],
        ['#/map', 'Map'],
        ['#/practice', 'Practice'],
        ['#/', 'Home'],
      ] as const) {
        const link = nav.getByRole('link', { name: label });
        await expect(link.locator('svg')).toHaveCount(1);
        await link.click();
        await expect(page).toHaveURL(
          new RegExp(`${hash === '#/' ? '#/$|/$' : hash}$`),
        );
        await expect(link).toHaveAttribute('aria-current', 'page');
        await expect(nav.locator('[aria-current="page"]')).toHaveCount(1);
        await expect(page.getByRole('heading', { level: 1 })).toHaveText(
          TITLES[hash],
        );
        const overflow = await page.evaluate(
          () =>
            document.documentElement.scrollWidth -
            document.documentElement.clientWidth,
        );
        expect(overflow).toBeLessThanOrEqual(0);
      }
      // Settings is a page of its own: theme, your data, measurement, about
      await page.getByRole('link', { name: 'Settings' }).click();
      await expect(page).toHaveURL(/#\/settings$/);
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(
        'Settings',
      );
      for (const n of ['System', 'Light', 'Dark']) {
        await expect(
          page.getByRole('group', { name: 'Theme' }).getByRole('button', {
            name: n,
          }),
        ).toBeVisible();
      }
      for (const n of ['Export', 'Import']) {
        await expect(
          page.getByRole('button', { name: n, exact: true }),
        ).toBeVisible();
      }
      await expect(page.getByText('Lucide (ISC)')).toBeVisible();
    });

    test('a deep link opens its page, and there is no "Labelled" anywhere', async ({ page }) => {
      for (const hash of ['#/', '#/progress', '#/map']) {
        await page.goto(`./${hash}`);
        await expect(page.getByRole('heading', { level: 1 })).toHaveText(
          TITLES[hash as keyof typeof TITLES],
        );
        expect(await page.locator('body').innerText()).not.toMatch(/labelled/i);
      }
    });
  });
}

test('keyboard only: reach each page and the Settings page', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('./');
  async function tabTo(selector: string) {
    for (let i = 0; i < 30; i++) {
      await page.keyboard.press('Tab');
      if (await page.locator(`${selector}:focus`).count()) return;
    }
    throw new Error(`could not tab to ${selector}`);
  }
  await tabTo('[data-testid="nav-progress"]');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#\/progress$/);
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Progress');
  // focus moved to the page; Settings, Practice and then the Map link are before it
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(page.getByTestId('nav-map').first()).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#\/map$/);
  await expect(page.locator('main')).toBeFocused(); // a route change moves focus to the page
  await tabTo('a[data-testid="nav-settings"]');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#\/settings$/);
  await expect(page.locator('main')).toBeFocused();
  // the theme buttons are reached with Tab and pressed with Enter
  await tabTo('.seg button:nth-child(2)');
  expect(
    await page.evaluate(() => document.activeElement?.textContent?.trim()),
  ).toBe('Light');
  await page.keyboard.press('Enter');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

async function longTransitions(page: Page) {
  return page.evaluate(() => {
    const secs = (v: string) =>
      v
        .split(',')
        .map((x) =>
          x.trim().endsWith('ms') ? parseFloat(x) / 1000 : parseFloat(x),
        );
    const bad: string[] = [];
    for (const el of document.querySelectorAll('*')) {
      for (const pseudo of [null, '::before', '::after']) {
        const cs = getComputedStyle(el, pseudo);
        const t = Math.max(
          0,
          ...secs(cs.transitionDuration),
          ...secs(cs.transitionDelay),
        );
        const a =
          cs.animationName !== 'none'
            ? Math.max(...secs(cs.animationDuration))
            : 0;
        if (t > 0.1201 || a > 0.1201)
          bad.push(
            `${el.tagName}.${(el as HTMLElement).className}${pseudo ?? ''} t=${t} a=${a}`,
          );
      }
    }
    return bad;
  });
}

test('reduced motion: no transition or animation over 120 ms, nothing moves', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  for (const hash of ['#/', '#/progress', '#/map']) {
    await page.goto(`./${hash}`);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    expect(await longTransitions(page)).toEqual([]);
  }
  await page.goto('./#/settings');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Settings');
  expect(await longTransitions(page)).toEqual([]);
  // a toast (nothing is stored yet, so Delete everything only says so) is calm too; the storage settings every spec
  // starts with (playwright.config.ts) count as stored, so they go first
  await page.evaluate(() => localStorage.removeItem('vocalotl-storage'));
  await page.getByTestId('delete-everything').click();
  await expect(
    page.getByRole('status').filter({ hasText: 'There is no data to delete' }),
  ).toBeVisible();
  expect(await longTransitions(page)).toEqual([]);
});

test('without reduced motion the motion tokens apply (150 ms card lift)', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('file-input').setInputFiles(fixture);
  await expect(page.getByTestId('pitch')).toBeVisible({ timeout: 90_000 });
  const dur = await page
    .getByTestId('pitch')
    .evaluate((el) => getComputedStyle(el).transitionDuration);
  expect(dur).toContain('0.15s');
});

// Automated WCAG 2.1 A/AA scan (axe finds about a third of issues; keyboard and contrast tests above cover more).
import AxeBuilder from '@axe-core/playwright';
for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`axe: no WCAG A/AA violations on Home, Progress, Map, Practice, Settings at ${width} px, ${scheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.emulateMedia({ colorScheme: scheme });
      for (const hash of [
        '#/',
        '#/progress',
        '#/map',
        '#/practice',
        '#/settings',
      ]) {
        await page.goto(`./${hash}`);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
        const r = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
        expect(
          r.violations.map(
            (v) =>
              `${hash} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
          ),
        ).toEqual([]);
      }
    });
  }
}

// The shell by breakpoint (design system, section 6): tab bar below 640 px, 88 px rail to 1023 px, 240 px sidebar above.
for (const [width, kind] of [
  [390, 'tabs'],
  [800, 'rail'],
  [1440, 'sidebar'],
] as const) {
  test(`shell at ${width} px is the ${kind}, with Record and Settings in it`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('./');
    const nav = page.getByRole('navigation', {
      name: kind === 'tabs' ? 'Main (mobile)' : 'Main',
      exact: true,
    });
    await expect(nav).toBeVisible();
    await expect(nav.getByTestId('nav-record')).toBeVisible();
    await expect(nav.getByRole('link', { name: 'Practice' })).toBeVisible();
    if (kind === 'tabs') {
      await expect(page.getByRole('link', { name: 'Settings' })).toBeVisible();
      expect((await nav.boundingBox())?.height).toBeGreaterThanOrEqual(64);
    } else {
      await expect(nav.getByRole('link', { name: 'Settings' })).toBeVisible();
      expect(Math.round((await nav.boundingBox())?.width ?? 0)).toBe(
        kind === 'rail' ? 88 : 240,
      );
      // the sidebar says "Soon" on Practice; the rail has no room for the pill
      await expect(nav.getByText('Soon')).toHaveCount(1);
      await expect(nav.getByText('Soon'))[
        kind === 'rail' ? 'toBeHidden' : 'toBeVisible'
      ]();
    }
  });
}

test('focus mode: the sound check hides the navigation, shows the stepper, and leaving mid-take asks first', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('./');
  await page.getByTestId('nav-record').click();
  await expect(page.getByTestId('run-check')).toBeVisible();
  await expect(
    page.getByRole('navigation', { name: 'Main', exact: true }),
  ).toHaveCount(0);
  const steps = page.getByRole('list', { name: 'Steps' });
  await expect(
    steps.getByRole('listitem').filter({ hasText: 'Sound check' }),
  ).toHaveAttribute('aria-current', 'step');
  await page.getByTestId('run-check').click();
  await expect(page.getByTestId('phase')).toBeVisible();
  await page.getByTestId('focus-close').click();
  await expect(page.getByTestId('confirm-leave')).toBeVisible();
  await page.getByRole('button', { name: 'Keep recording' }).click();
  await expect(page.getByTestId('phase')).toBeVisible();
  await page.getByTestId('focus-close').click();
  await page.getByTestId('confirm-leave-yes').click();
  await expect(page.getByTestId('start-mic')).toBeVisible();
  await expect(
    page.getByRole('navigation', { name: 'Main', exact: true }),
  ).toBeVisible();
});
