import { describe, expect, it } from 'vitest';
import { chooseFormat, ClipPlayer } from './player.svelte';
import { nearestVoices, type Reference } from './reference';

class FakeAudio {
  src = '';
  preload = '';
  paused = true;
  canOpus = true;
  plays: string[] = [];
  #on = new Map<string, (() => void)[]>();
  canPlayType(t: string) {
    return t.includes('opus') && this.canOpus ? 'probably' : '';
  }
  addEventListener(n: string, f: () => void) {
    this.#on.set(n, [...(this.#on.get(n) ?? []), f]);
  }
  emit(n: string) {
    for (const f of this.#on.get(n) ?? []) f();
  }
  pause() {
    this.paused = true;
  }
  play() {
    this.paused = false;
    this.plays.push(this.src);
    queueMicrotask(() => this.emit('playing'));
    return Promise.resolve();
  }
}
const make =
  (a: FakeAudio) =>
  () =>
    a as unknown as HTMLAudioElement;
const tick = () => new Promise((r) => setTimeout(r, 0));

describe('nearestVoices', () => {
  // the first four have clips; index 4 is nearest to the point but has none
  const ref: Reference = {
    n: 6,
    f0: [100, 120, 200, 210, 150, 400],
    scale: [0.9, 0.95, 1.1, 1.15, 1.0, 1.3],
    lo: [],
    hi: [],
    label: ['M', 'M', 'F', 'F', 'M', 'F'],
    corpus: [],
    clip: ['a', 'b', 'c', 'd', '', 'e'],
  };
  it('returns the k nearest speakers that have a clip, nearest first', () => {
    const r = nearestVoices(ref, 150, 1.0, 3);
    expect(r.map((x) => x.index)).toEqual([1, 2, 0]);
    expect(r[0].dist).toBeLessThanOrEqual(r[1].dist);
    expect(r.some((x) => x.index === 4)).toBe(false);
  });
  it('uses standardised log axes: a point on a speaker has distance 0', () => {
    const r = nearestVoices(ref, 200, 1.1, 1);
    expect(r[0]).toEqual({ index: 2, dist: 0 });
  });
  it('gives at most 5 by default and nothing without a valid point or clips', () => {
    expect(nearestVoices(ref, 150, 1.0)).toHaveLength(5);
    expect(nearestVoices(ref, NaN, 1.0)).toEqual([]);
    expect(nearestVoices({ ...ref, clip: undefined }, 150, 1)).toEqual([]);
  });
});

describe('ClipPlayer', () => {
  it('chooses Opus in WebM when the browser plays it, AAC otherwise', () => {
    const a = new FakeAudio();
    expect(chooseFormat(a).dir).toBe('webm');
    a.canOpus = false;
    expect(chooseFormat(a).dir).toBe('m4a');
  });
  it('loads a clip only when played, plays one at a time, and toggles', async () => {
    const a = new FakeAudio();
    const p = new ClipPlayer('/x/', make(a));
    expect(a.plays).toEqual([]);
    p.play('vctk-p225');
    await tick();
    expect(a.plays).toEqual(['/x/clips/webm/vctk-p225.webm']);
    expect(p.state).toBe('playing');
    p.play('librispeech-14');
    await tick();
    expect(a.plays.at(-1)).toBe('/x/clips/webm/librispeech-14.webm');
    expect(p.active('vctk-p225')).toBe(false);
    expect(p.active('librispeech-14')).toBe(true);
    p.toggle('librispeech-14');
    expect(p.state).toBe('idle');
    expect(a.paused).toBe(true);
    a.emit('ended');
    expect(p.current).toBe('');
  });
  it('falls back to AAC once when the Opus file fails, then reports the error', async () => {
    const a = new FakeAudio();
    const p = new ClipPlayer('/', make(a));
    p.play('vctk-p226');
    await tick();
    a.emit('error');
    await tick();
    expect(a.plays.at(-1)).toBe('/clips/m4a/vctk-p226.m4a');
    a.emit('error');
    expect(p.state).toBe('error');
  });
});
