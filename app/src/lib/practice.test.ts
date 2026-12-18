import { describe, expect, it } from 'vitest';
import { Classifier, type Frame } from './livepitch';
import {
  around,
  complete,
  judgeWord,
  mid,
  noteOf,
  pickVoice,
  summarize,
  tokens,
  tone,
  voicesNear,
  where,
  type Range,
} from './practice';
import type { Reference } from './reference';

const frames = (fs: number[]): Frame[] => {
  const c = new Classifier();
  fs.forEach((f) => c.push(f));
  return c.frames;
};
const rep = (f: number, n: number) => Array<number>(n).fill(f);

describe('range', () => {
  const keep: Range = { aim: 'keep', lo: 180, hi: 200 };
  it('says where a pitch is', () => {
    expect(where(keep, 190)).toBe('in');
    expect(where(keep, 170)).toBe('below');
    expect(where(keep, 210)).toBe('above');
    expect(where({ aim: 'raise', lo: 185, hi: null }, 300)).toBe('in');
    expect(where({ aim: 'raise', lo: 185, hi: null }, 170)).toBe('below');
    expect(where({ aim: 'lower', lo: null, hi: 150 }, 140)).toBe('in');
    expect(where({ aim: 'explore', lo: null, hi: null }, 140)).toBe('none');
    expect(where(keep, null)).toBe('none');
    expect(where({ aim: 'keep', lo: null, hi: null }, 190)).toBe('none');
  });
  it('knows when a range is complete', () => {
    expect(complete(keep)).toBe(true);
    expect(complete({ aim: 'keep', lo: 200, hi: 180 })).toBe(false);
    expect(complete({ aim: 'raise', lo: null, hi: null })).toBe(false);
    expect(complete({ aim: 'explore', lo: null, hi: null })).toBe(true);
  });
  it('is 1 semitone either side, and names notes', () => {
    expect(around(190)).toEqual([179, 201]);
    expect(mid(180, 200)).toBe(190);
    expect(noteOf(440)).toBe('A4');
    expect(noteOf(188)).toBe('F♯3');
  });
});

describe('summarize', () => {
  it('adds up the counted voice, the time in range and the flagged stretches', () => {
    const s = summarize(frames([...rep(190, 50), 95, 95, ...rep(190, 30), ...rep(0, 10), 380, ...rep(250, 10)]), {
      aim: 'keep',
      lo: 180,
      hi: 200,
    });
    expect(s.unsureRuns).toBe(2);
    expect(s.medianHz).toBe(190);
    expect(s.inRangeS).toBeGreaterThan(0.7);
    expect(s.voicedS).toBeGreaterThanOrEqual(s.inRangeS);
  });
  it('has no median without counted voice', () => {
    expect(summarize(frames(rep(0, 30)), { aim: 'explore', lo: null, hi: null }).medianHz).toBeNull();
  });
});

describe('words', () => {
  it('splits an attempt into words at 300 ms of quiet and judges each against 1 semitone', () => {
    const t = tokens(frames([...rep(190, 40), ...rep(0, 40), ...rep(189, 40), ...rep(0, 40), ...rep(202, 40), ...rep(0, 40)]));
    expect(t.length).toBe(3);
    expect(t.every((x) => !x.open)).toBe(true);
    const r = t.map((x) => judgeWord(x, 190));
    expect(r.map((x) => x.usable)).toEqual([true, true, false]);
    expect(r[2].off).toBeGreaterThan(1);
  });
  it('ignores a blip, and the last word stays open until it has been quiet', () => {
    expect(tokens(frames([...rep(190, 10), ...rep(0, 40)])).length).toBe(0);
    const t = tokens(frames([...rep(190, 40), ...rep(0, 10)]));
    expect(t.length).toBe(1);
    expect(t[0].open).toBe(true);
  });
});

describe('tone', () => {
  it('is a steady tone at the pitch', () => {
    const x = tone(190, 1, 16000);
    expect(x.length).toBe(16000);
    expect(x[0]).toBe(0);
    expect(Math.max(...x)).toBeGreaterThan(3000);
  });
});

function ref(): Reference {
  const f0: number[] = [];
  const scale: number[] = [];
  const clip: string[] = [];
  for (let i = 0; i < 40; i++) {
    f0.push(185 + (i % 10));
    scale.push(0.9 + i * 0.005);
    clip.push(i === 3 ? '' : `c${i}`);
  }
  f0.push(110);
  scale.push(1);
  clip.push('low');
  return { n: f0.length, f0, scale, lo: scale, hi: scale, label: f0.map(() => 'F'), corpus: f0.map(() => 'VCTK'), clip };
}
describe('comparison voices', () => {
  it('uses only voices with a clip, near the pitch', () => {
    const v = voicesNear(ref(), 190);
    expect(v.length).toBeGreaterThan(5);
    expect(v.some((x) => x.clip === '')).toBe(false);
    expect(v.some((x) => x.clip === 'low')).toBe(false);
  });
  it('picks the same brighter and darker voices every time, at the same pitch', () => {
    const r = ref();
    const b = pickVoice(r, 190, 'brighter')!;
    const d = pickVoice(r, 190, 'darker')!;
    expect(b.scale).toBeGreaterThan(d.scale);
    expect(pickVoice(r, 190, 'brighter')).toEqual(b);
    expect(Math.abs(Math.log2(b.f0 / d.f0)) * 12).toBeLessThan(2);
    expect(pickVoice(r, 190, 'nearest')!.f0).toBe(190);
    expect(pickVoice(r, 190, 'typical', d.scale)!.scale).toBeLessThanOrEqual(d.scale + 0.03);
  });
  it('gives nothing when no voice has a clip', () => {
    expect(pickVoice({ ...ref(), clip: [] }, 190, 'nearest')).toBeNull();
  });
});
