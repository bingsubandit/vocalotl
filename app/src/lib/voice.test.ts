import { describe, expect, it } from 'vitest';
import { VOICE_LIMITS, trackerWorstErrorDb, voiceMeasures } from './voice';

const base = (): Parameters<typeof voiceMeasures>[0] => ({
  f0: { median_hz: 120, n_voiced: 2500 } as never,
  weight: {
    h1h2_star_db: 5.5,
    h2h4_star_db: 6,
    h1a3_star_db: 21,
    n_frames_corrected: 456,
    n_frames_h2h4_star: 456,
    n_frames_h1a3_star: 300,
    n_frames: 480,
    n_tokens: 34,
    formant_ceiling_hz: 5000,
    correction: 'iseli-alwan-2007-z',
    cpps_praat_vowels_db: 15,
    cpps_praat_all_db: 8,
    cpps_praat_vowels_frames: 4255,
    cpps_praat_all_frames: 21998,
    cpps_praat_fit: 'robust',
  },
});

describe('voiceMeasures', () => {
  it('stores values with unit, usable count, tier and the method names', () => {
    const v = voiceMeasures(base(), []);
    expect(v.weight.h1h2Star).toEqual({
      value: 5.5,
      unit: 'dB',
      usable: 456,
      tier: 'measured',
      suppressed: null,
    });
    expect(v.weight.h1a3Star.usable).toBe(300);
    expect(v.cpps.vowels.value).toBe(15);
    expect(v.cpps.all.usable).toBe(21998);
    expect(v.cpps.fit).toBe('robust');
    expect(v.weight.method).toMatch(/iseli-alwan/);
    expect(v.cpps.method).toMatch(/praat/);
    expect(v.weight.formantCeilingHz).toBe(5000);
    expect(v.conditions.f0MedianHz).toBe(120);
    expect(v.weight.trackerWorstErrorDb).toBe(4.1);
  });

  it('suppresses a reading with too few frames, and says why; the others stay', () => {
    const a = base();
    a.weight.n_frames_h1a3_star = VOICE_LIMITS.minWeightFrames - 1;
    a.weight.cpps_praat_vowels_frames = VOICE_LIMITS.minCppsFrames - 1;
    const v = voiceMeasures(a, []);
    expect(v.weight.h1a3Star).toMatchObject({
      value: null,
      suppressed: 'too-few-frames',
      usable: VOICE_LIMITS.minWeightFrames - 1,
    });
    expect(v.cpps.vowels).toMatchObject({
      value: null,
      suppressed: 'too-few-frames',
    });
    expect(v.weight.h1h2Star.value).toBe(5.5);
    expect(v.cpps.all.value).toBe(8);
  });

  it('the limit itself is enough, one frame less is not', () => {
    const a = base();
    a.weight.n_frames_corrected = VOICE_LIMITS.minWeightFrames;
    expect(voiceMeasures(a, []).weight.h1h2Star.value).toBe(5.5);
    a.weight.n_frames_corrected -= 1;
    expect(voiceMeasures(a, []).weight.h1h2Star.value).toBeNull();
  });

  it('not computed (null from the dsp, for example no formants or too short for CPPS) is suppressed, never zero', () => {
    const a = base();
    a.weight.h1h2_star_db = null;
    a.weight.cpps_praat_vowels_db = null;
    a.weight.cpps_praat_vowels_frames = 0;
    a.weight.cpps_praat_fit = null;
    const v = voiceMeasures(a, []);
    expect(v.weight.h1h2Star).toMatchObject({ value: null, suppressed: 'not-computed' });
    expect(v.cpps.vowels).toMatchObject({ value: null, suppressed: 'not-computed', usable: 0 });
    expect(v.cpps.fit).toBeNull();
  });

  it('no tracked pitch suppresses the harmonic measures and leaves CPPS alone', () => {
    const a = base();
    a.f0 = { median_hz: NaN, n_voiced: 0 } as never;
    const v = voiceMeasures(a, []);
    expect(v.weight.h1h2Star.suppressed).toBe('no-pitch');
    expect(v.weight.h2h4Star.suppressed).toBe('no-pitch');
    expect(v.weight.h1a3Star.suppressed).toBe('no-pitch');
    expect(v.weight.trackerWorstErrorDb).toBeNull();
    expect(v.conditions.f0MedianHz).toBeNull();
    expect(v.cpps.vowels.value).toBe(15);
  });

  it('records the passage problems the take had, without hiding the numbers', () => {
    const v = voiceMeasures(base(), [
      { id: 'noise', level: 'problem' },
      { id: 'creak', level: 'note' },
    ]);
    expect(v.conditions.problemFlags).toEqual(['noise']);
    expect(v.weight.h1h2Star.value).toBe(5.5);
  });

  it('stays plain JSON (null, not NaN) so a stored session exports and reloads unchanged', () => {
    const a = base();
    a.weight.h1h2_star_db = null;
    const v = voiceMeasures(a, []);
    expect(JSON.parse(JSON.stringify(v))).toEqual(v);
  });
});

describe('tracker limit', () => {
  it('rises with pitch, as the synthetic validation did', () => {
    expect([90, 100, 101, 150, 151, 200, 250, 400].map(trackerWorstErrorDb)).toEqual(
      [0.71, 0.71, 4.1, 4.1, 5.0, 5.0, 9.9, 9.9],
    );
    expect(trackerWorstErrorDb(null)).toBeNull();
  });
});
