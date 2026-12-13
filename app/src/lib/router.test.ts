import { describe, expect, it } from 'vitest';
import { mapSessionOf, parseHash, sessionIdOf } from './router.svelte';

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
    ['#/session/abc', 'session'],
    ['#/session/abc?new=1', 'session'],
    ['#/session', 'home'],
    ['#/session/a/b', 'home'],
  ])('%s -> %s', (h, r) => {
    expect(parseHash(h)).toBe(r);
  });
});

describe('session addresses', () => {
  it('reads the session id and the map focus', () => {
    expect(sessionIdOf('#/session/a-1')).toBe('a-1');
    expect(sessionIdOf('#/session/a%20b')).toBe('a b');
    expect(sessionIdOf('#/progress')).toBeNull();
    expect(mapSessionOf('#/map?session=s2')).toBe('s2');
    expect(mapSessionOf('#/map')).toBeNull();
  });
});
