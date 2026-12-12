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
    ['accent', 'bg', 4.5],
    ['accent', 'surface', 4.5],
    ['accent-text', 'accent', 4.5],
    ['warn', 'bg', 4.5],
    ['warn', 'warn-soft', 4.5],
    ['text', 'warn-soft', 4.5],
    ['text', 'accent-soft', 4.5],
    ['accent', 'accent-soft', 4.5],
    ['ok', 'bg', 4.5],
    ['border', 'bg', 3],
    ['border', 'surface', 3],
    ['ref-dot', 'surface', 3],
    ['focus', 'bg', 3],
    ['focus', 'surface', 3],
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

describe('motion tokens', () => {
  it('are the specified easing and 120/200/320 ms durations', () => {
    expect(css).toContain('--ease: cubic-bezier(0.2, 0.8, 0.2, 1)');
    expect(css).toMatch(/--dur-1: 120ms/);
    expect(css).toMatch(/--dur-2: 200ms/);
    expect(css).toMatch(/--dur-3: 320ms/);
  });
});
