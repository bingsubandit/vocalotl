import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const css = readFileSync(
  resolve(process.cwd(), 'src/design/tokens.css'),
  'utf8',
);

function lum(hex: string) {
  const c = [1, 3, 5]
    .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
const ratio = (a: string, b: string) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};
function block(sel: RegExp): Record<string, string> {
  const m = css.match(sel);
  if (!m) throw new Error('block not found');
  return Object.fromEntries(
    [...m[1].matchAll(/--([\w-]+):\s*(#[0-9a-f]{6})/g)].map((x) => [
      x[1],
      x[2],
    ]),
  );
}
const themes = {
  light: block(/:root\[data-theme="light"\] \{([^}]*)\}/),
  dark: block(/:root\[data-theme="dark"\] \{([^}]*)\}/),
};

describe.each(Object.entries(themes))('%s theme meets WCAG AA', (_n, t) => {
  it.each([
    ['text', 'bg', 4.5],
    ['text', 'surface', 4.5],
    ['text', 'surface-2', 4.5],
    ['text-muted', 'bg', 4.5],
    ['text-muted', 'surface', 4.5],
    ['text-muted', 'surface-2', 4.5],
    ['text-muted', 'accent-soft', 4.5],
    ['accent', 'surface', 4.5],
    ['accent-link', 'surface', 4.5],
    ['accent-link', 'bg', 4.5],
    ['accent-link', 'accent-soft', 4.5],
    ['on-accent', 'accent', 4.5],
    ['on-danger', 'danger', 4.5],
    ['warn', 'bg', 4.5],
    ['warn', 'warn-soft', 4.5],
    ['text', 'warn-soft', 4.5],
    ['text', 'accent-soft', 4.5],
    ['ok', 'surface', 4.5],
    ['ok', 'ok-soft', 4.5],
    ['danger', 'surface', 4.5],
    ['danger', 'danger-soft', 4.5],
    ['female-text', 'surface', 4.5],
    ['male-text', 'surface', 4.5],
    ['border-strong', 'bg', 3],
    ['border-strong', 'surface', 3],
    ['ref-dot', 'surface', 3],
    ['focus-ring', 'bg', 3],
    ['focus-ring', 'surface', 3],
    ['accent-data', 'surface', 3],
    ['record', 'surface', 3],
  ])('%s on %s >= %f', (fg, bg, min) => {
    expect(ratio(t[fg], t[bg])).toBeGreaterThanOrEqual(min as number);
  });
});

describe('group colours (Female rose, Male cobalt)', () => {
  // validated all-pairs with validate_palette.js on our surfaces (design/README.md)
  it('are the validated values in both themes', () => {
    expect(themes.light.female).toBe('#d6336c');
    expect(themes.light.male).toBe('#2563eb');
    expect(themes.dark.female).toBe('#e8508a');
    expect(themes.dark.male).toBe('#4c8df6');
  });
  it.each(Object.entries(themes))(
    'clear 3:1 (marks) on bg and surface in %s',
    (_n, t) => {
      for (const g of ['female', 'male']) {
        for (const bg of ['bg', 'surface']) {
          expect(ratio(t[g], t[bg])).toBeGreaterThanOrEqual(3);
        }
      }
    },
  );
  it.each(Object.entries(themes))(
    'the two groups differ from each other and from the accent in %s',
    (_n, t) => {
      expect(ratio(t.female, t.male)).toBeGreaterThan(1.0);
      expect(new Set([t.female, t.male, t.accent]).size).toBe(3);
    },
  );
});

describe('motion tokens (design system, section 5)', () => {
  it('are the specified easings and durations', () => {
    expect(css).toContain('--ease-standard: cubic-bezier(0.2, 0, 0, 1)');
    expect(css).toContain('--ease-exit: cubic-bezier(0.3, 0, 1, 1)');
    expect(css).toMatch(/--dur-instant: 100ms/);
    expect(css).toMatch(/--dur-fast: 150ms/);
    expect(css).toMatch(/--dur-base: 220ms/);
    expect(css).toMatch(/--dur-slow: 300ms/);
    expect(css).toMatch(/--dur-chart: 450ms/);
    expect(css).toMatch(/--dur-count: 600ms/);
  });
  it('shrink to at most 120 ms under prefers-reduced-motion', () => {
    const m = css.match(
      /@media \(prefers-reduced-motion: reduce\) \{\s*:root \{([^}]*)\}/,
    );
    expect(m).not.toBeNull();
    for (const [, v] of (m as RegExpMatchArray)[1].matchAll(
      /--dur-[\w]+: (\d+)ms/g,
    )) {
      expect(Number(v)).toBeLessThanOrEqual(120);
    }
  });
});

describe('the OS dark setting and the dark theme carry the same values', () => {
  it('has the same dark colours under the media query', () => {
    const m = css.match(
      /@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme="light"\]\) \{([\s\S]*?)\n {2}\}\n\}/,
    );
    expect(m).not.toBeNull();
    const media = Object.fromEntries(
      [
        ...(m as RegExpMatchArray)[1].matchAll(/--([\w-]+):\s*(#[0-9a-f]{6})/g),
      ].map((x) => [x[1], x[2]]),
    );
    for (const [k, v] of Object.entries(themes.dark)) expect(media[k]).toBe(v);
  });
});
