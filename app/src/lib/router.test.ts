import { describe, expect, it } from 'vitest';
import { parseHash } from './router.svelte';

describe('parseHash', () => {
  it.each([
    ['', 'home'],
    ['#', 'home'],
    ['#/', 'home'],
    ['#/progress', 'progress'],
    ['#/progress/', 'progress'],
    ['#/map', 'map'],
    ['#/map?x=1', 'map'],
    ['#/practice', 'practice'],
    ['#/gallery', 'gallery'],
    ['#/nowhere', 'home'],
    ['#progress', 'progress'],
  ])('%s -> %s', (h, r) => {
    expect(parseHash(h)).toBe(r);
  });
});
