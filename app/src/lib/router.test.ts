import { describe, expect, it } from 'vitest';
import {
  mapHref,
  mapSessionOf,
  mapVoiceOf,
  parseHash,
  sessionIdOf,
} from './router.svelte';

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
    ['#/practice/live', 'live'],
    ['#/practice/drill/pitch', 'drill'],
    ['#/practice/drill/resonance', 'drill'],
    ['#/practice/drill/both', 'drill'],
    ['#/practice/drill/nope', 'home'],
    ['#/practice/drill', 'home'],
    ['#/gallery', 'gallery'],
    ['#/listen', 'listen'],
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

describe('map voice addresses', () => {
  it('builds and reads #/map?voice=<clip>&session=<id>', () => {
    const h = mapHref('LibriSpeech-1234', 's 2');
    expect(h).toBe('#/map?voice=LibriSpeech-1234&session=s+2');
    expect(parseHash(h)).toBe('map');
    expect(mapVoiceOf(h)).toBe('LibriSpeech-1234');
    expect(mapSessionOf(h)).toBe('s 2');
    expect(mapHref('vctk-p225')).toBe('#/map?voice=vctk-p225');
    expect(mapVoiceOf('#/map')).toBeNull();
  });
});
