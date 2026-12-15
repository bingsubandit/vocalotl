import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

// Step 3 of the design: the focus-mode recording flow (sound check, reading). The fake microphone plays the fixture.
async function axe(page: Page, where: string) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    r.violations.map(
      (v) => `${where} ${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`,
    ),
  ).toEqual([]);
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow, `${where} overflow`).toBeLessThanOrEqual(0);
}

const focusedTestId = (page: Page) =>
  page.evaluate(() => document.activeElement?.getAttribute('data-testid'));

test('focus flow: nav hidden, stepper, focus moves, keyboard start and stop', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  // intro: navigation is gone, the stepper shows step 1, focus is on the heading
  await expect(page.getByTestId('run-check')).toBeVisible();
  await expect(page.getByRole('navigation')).toHaveCount(0);
  const steps = page.getByRole('list', { name: 'Steps' });
  await expect(steps.locator('[aria-current="step"]')).toContainText(
    'Sound check',
  );
  await expect(page.getByRole('heading', { level: 1 })).toBeFocused();
  await expect(page.getByTestId('focus-close')).toBeVisible();

  // take: heading and sub line change by phase, the level meter and the three phases are there
  await page.getByTestId('run-check').click();
  await expect(page.getByTestId('phase')).toHaveText('Stay quiet');
  await expect(page.getByTestId('phase-sub')).toContainText('more second');
  await expect(page.getByRole('meter', { name: 'Input level' })).toBeVisible();
  await expect(page.getByTestId('phase')).toHaveText('Say “aaah”');
  await expect(page.getByTestId('phase')).toHaveText('Stay quiet again');
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole('heading', { level: 1 })).toBeFocused();
  // result: four check chips with verdicts; the 16 kHz fixture trips the microphone chip only
  const chips = page.getByTestId('check-chips').locator('li');
  await expect(chips).toHaveCount(4);
  await expect(chips.filter({ hasText: 'Microphone problem' })).toHaveCount(1);
  await expect(chips.filter({ hasText: 'Not too loud' })).toHaveCount(1);

  // reading: the stepper moves on, the start button has focus; Enter starts, Enter stops
  await page.getByTestId('continue').click();
  await expect(steps.locator('[aria-current="step"]')).toContainText('Read');
  await expect(page.getByTestId('start-reading')).toBeFocused();
  await expect(page.getByTestId('read-again')).toBeDisabled();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('stop-reading')).toBeFocused();
  await expect(page.getByText('Recording', { exact: true })).toBeVisible();
  await expect(page.getByText(/about \d:\d\d left/)).toBeVisible();
  await expect(
    page.getByRole('status').filter({ hasText: 'Recording,' }),
  ).toHaveCount(1);
  // the ring fills with the take
  const arc = page.locator('.arc');
  const offset = async () =>
    Number(await arc.getAttribute('stroke-dashoffset'));
  const o1 = await offset();
  await page.waitForTimeout(1500);
  expect(await offset()).toBeLessThan(o1);
  // start again drops the take and waits for a new start
  await page.getByTestId('read-again').click();
  await expect(page.getByTestId('start-reading')).toBeFocused();
  await expect(page.getByText('Ready', { exact: true })).toBeVisible();
  await page.keyboard.press('Space');
  await expect(page.getByTestId('stop-reading')).toBeFocused();
  await page.waitForTimeout(8000); // long enough for the analysis to have something
  await page.keyboard.press('Space');
  await expect(
    page.getByTestId('analyzing').or(page.getByTestId('pitch')).first(),
  ).toBeVisible({ timeout: 90_000 });
});

test('focus flow: leaving mid-take asks first, leaving at the intro does not', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await page.getByTestId('run-check').click();
  await page.getByTestId('focus-close').click();
  await expect(page.getByTestId('confirm-leave')).toBeVisible();
  await page.getByRole('button', { name: 'Keep recording' }).click();
  await expect(page.getByTestId('phase')).toBeVisible();
  await page.getByTestId('focus-close').click();
  await page.getByRole('button', { name: 'Delete and leave' }).click();
  await expect(page.getByTestId('start-mic')).toBeVisible();
});

test('the level words agree with the audio check: a take that passes the level check is never "Too quiet"', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await page.getByTestId('run-check').click();
  const seen = new Set<string>();
  await expect(page.getByTestId('phase')).toHaveText('Say “aaah”');
  for (let i = 0; i < 12; i++) {
    const t = await page.locator('.zone-badge').first().textContent();
    if (t) seen.add(t.trim());
    await page.waitForTimeout(300);
  }
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
  // the check passed the level, so the meter never said it was too quiet
  await expect(
    page.getByTestId('check-chips').locator('li', { hasText: 'Volume good' }),
  ).toHaveCount(1);
  expect([...seen]).not.toContain('Too quiet');
  expect([...seen].length).toBeGreaterThan(0);
});

test('microphone picker: lists inputs, switches, remembers the choice, locked during a take', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  const picker = page.getByTestId('mic-picker');
  await expect(picker).toBeVisible();
  await picker.click();
  const options = page.getByTestId('mic-option');
  expect(await options.count()).toBeGreaterThanOrEqual(2);
  const names = await options.allTextContents();
  const current = (await picker.textContent())!
    .replace('Microphone:', '')
    .trim();
  const other = names.map((n) => n.trim()).find((n) => n !== current)!;
  await options.filter({ hasText: other }).first().click();
  await expect(picker).toContainText(other);
  await expect(page.getByTestId('run-check')).toBeVisible(); // a new microphone starts at the sound check
  // locked while the take runs
  await page.getByTestId('run-check').click();
  await expect(picker).toBeDisabled();
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(picker).toBeEnabled();
  // remembered on the next visit; the fake device ids change per page load, so the gone device falls back to the
  // default input without an error
  expect(
    await page.evaluate(() => localStorage.getItem('vocalotl-mic')),
  ).toBeTruthy();
  await page.reload();
  await page.getByTestId('start-mic').click();
  await expect(page.getByTestId('run-check')).toBeVisible();
  await expect(page.getByTestId('error')).toHaveCount(0);
  expect(
    await page.evaluate(() => localStorage.getItem('vocalotl-mic')),
  ).toBeNull();
});

test('reduced motion: the ring and the meter still work', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await page.getByTestId('run-check').click();
  await expect(page.getByRole('meter', { name: 'Input level' })).toBeVisible();
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
});

for (const width of [390, 800, 1440]) {
  for (const scheme of ['light', 'dark'] as const) {
    test(`focus screens at ${width} px, ${scheme}: axe clean, no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto('./');
      await page.getByTestId('start-mic').click();
      await expect(page.getByTestId('run-check')).toBeVisible();
      await axe(page, 'check-intro');
      await page.getByTestId('run-check').click();
      await expect(page.getByTestId('phase')).toHaveText('Say “aaah”');
      await axe(page, 'check-live');
      await expect(
        page.getByRole('heading', { name: 'Sound check result' }),
      ).toBeVisible({ timeout: 30_000 });
      await axe(page, 'check-result');
      await page.getByTestId('continue').click();
      await expect(page.getByTestId('start-reading')).toBeVisible();
      await axe(page, 'reading-ready');
      await page.getByTestId('start-reading').click();
      await expect(page.getByTestId('stop-reading')).toBeVisible();
      await page.waitForTimeout(600);
      await axe(page, 'reading-live');
    });
  }
}
