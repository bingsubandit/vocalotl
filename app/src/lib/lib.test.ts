import { describe, expect, it, beforeEach } from 'vitest';
import { parseWav } from './audio';
import { describePitch, describeScale, noteName } from './describe';
import {
  groupPoints,
  makeScales,
  markerPath,
  nearestMark,
  summarize,
} from './mapgeom';
import { placeholder } from './prediction';
import { mkVoice } from './testkit';
import {
  assessPassage,
  findingsToFlags,
  settingsFlag,
  BLOCKING,
  PASSAGE_LIMITS,
} from './quality';
import { describeShare, shareBelow, type Reference } from './reference';
import {
  exportJson,
  importSessions,
  listSessions,
  parseExport,
  resetDb,
  saveSession,
  type Session,
  deleteSession,
} from './storage';
import type { Cues } from './analysis';
import type { CheckReport } from './dsp';

const cues: Cues = {
  f0MedianHz: 200,
  f0MedianCi: [195, 206],
  f0P90Hz: 260,
  f0SdSt: 3,
  f0VoicedSeconds: 25,
  scale: 1.05,
  scaleCi: [1.01, 1.1],
  ceilingHz: 5000,
  vowelTokens: 50,
};
const ref: Reference = {
  n: 4,
  f0: [100, 120, 200, 220],
  scale: [0.9, 0.95, 1.1, 1.15],
  lo: [],
  hi: [],
  label: ['M', 'M', 'F', 'F'],
  corpus: ['VCTK', 'VCTK', 'LibriSpeech', 'LibriSpeech'],
};
const checks = (findings: CheckReport['findings']) =>
  ({ findings }) as CheckReport;

describe('describe', () => {
  it('names notes', () => {
    expect(noteName(440)).toBe('A4');
    expect(noteName(196)).toBe('G3');
  });
  it('gives value with its range on one line, one short sentence, details apart', () => {
    const p = describePitch(cues);
    expect(p.headline).toBe('200 Hz (95% range 195 to 206)');
    expect(p.line.split('.').filter(Boolean)).toHaveLength(1);
    expect(p.detail).toContain('The 95% range shows how sure the number is');
    const d = describeScale(cues, ref);
    expect(d.headline).toBe('1.05 (95% range 1.01 to 1.10)');
    expect(d.line).toBe(
      '1.00 is typical for the comparison voices, and a higher number means higher resonance.',
    );
    expect(d.detail).toContain('5% higher than');
    expect(d.detail).toContain('higher than about 50 out of 100');
    expect(d.detail).toContain('(95% likely)');
  });
  it('shares', () => {
    expect(shareBelow([1, 2, 3, 4], 3)).toBe(0.5);
    expect(describeShare(0)).toBe('lower than all comparison voices');
  });
});

describe('quality copy', () => {
  it('turns suspect findings into flags with a fix and an effect, and skips passes', () => {
    const f = findingsToFlags([
      { id: 'gate', status: 'suspect', value: 1, detail: '' },
      { id: 'noise', status: 'pass', value: 30, detail: '' },
      { id: 'pause', status: 'inconclusive', value: null, detail: '' },
    ]);
    expect(f.map((x) => x.id)).toEqual(['gate', 'pause-skipped']);
    expect(f[0].fix.length).toBeGreaterThan(10);
    expect(f[0].effect.length).toBeGreaterThan(10);
    expect(BLOCKING.has('gate')).toBe(true);
  });
  it('flags an ignored browser setting', () => {
    expect(
      settingsFlag({ autoGainControl: false }, { autoGainControl: true }),
    ).toHaveLength(1);
    expect(
      settingsFlag({ autoGainControl: false }, { autoGainControl: false }),
    ).toHaveLength(0);
  });
  it('flags an incomplete read and few vowels, never uses the word role', () => {
    const p = {
      wordsInScript: 98,
      wordsFound: 40,
      garbageFrac: 0.4,
      vowelConfMean: 0.3,
      vowelTokens: 5,
      snrDb: 30,
    };
    const f = assessPassage(p, checks([]));
    expect(f.map((x) => x.id).sort()).toEqual([
      'few-vowels',
      'incomplete-read',
      'unmatched-speech',
      'unsure-alignment',
    ]);
    expect(PASSAGE_LIMITS.provisional).toBe(true);
  });
});

describe('creak and censored pitch', () => {
  const base = {
    wordsInScript: 98,
    wordsFound: 97,
    garbageFrac: 0,
    vowelConfMean: 0.7,
    vowelTokens: 50,
    snrDb: 30,
  };
  it('notes creak as information, in plain words, only when it is a real share', () => {
    expect(assessPassage({ ...base, creakFrac: 0.01 }, checks([]))).toEqual([]);
    const f = assessPassage({ ...base, creakFrac: 0.3 }, checks([]));
    expect(f).toHaveLength(1);
    expect(f[0].level).toBe('note');
    expect(f[0].title).toBe(
      'Part of your reading had creaky voice. We left it out of the pitch.',
    );
  });
});

describe('map geometry', () => {
  it('scales cover the user and the reference, and the paths have one marker per speaker', () => {
    const { x, y } = makeScales(ref, {
      f0: 90,
      f0Ci: [80, 95],
      scale: 1.3,
      ci: [1.2, 1.4],
    });
    expect(x.domain()[0]).toBeLessThan(90);
    expect(y.domain()[1]).toBeGreaterThanOrEqual(1.4);
    const pts = groupPoints(ref, 'F', x, y);
    expect(pts).toHaveLength(2);
    expect(markerPath(pts, 'triangle').match(/Z/g)).toHaveLength(2);
    expect(markerPath(pts, 'circle').match(/M/g)).toHaveLength(2);
  });
});

describe('map scales without data', () => {
  it('an empty reference gives finite scales, never NaN', () => {
    const empty: Reference = {
      n: 0,
      f0: [],
      scale: [],
      lo: [],
      hi: [],
      label: [],
      corpus: [],
    };
    const { x, y } = makeScales(empty);
    expect(
      [...x.domain(), ...y.domain(), x(150), y(1)].every(Number.isFinite),
    ).toBe(true);
  });
});

describe('map hit testing and summary', () => {
  const user = {
    f0: 90,
    f0Ci: [80, 95] as [number, number],
    scale: 1.3,
    ci: [1.2, 1.4] as [number, number],
  };
  const { x, y } = makeScales(ref, user);
  it('finds the nearest dot within the radius, not only an exact hit', () => {
    const px = x(200) + 5;
    const py = y(1.1) - 4;
    expect(nearestMark(ref, undefined, x, y, px, py)).toEqual({
      kind: 'ref',
      index: 2,
    });
    expect(nearestMark(ref, undefined, x, y, px + 300, py)).toBeNull();
  });
  it('prefers You within its radius, and the domain covers both ranges', () => {
    expect(nearestMark(ref, user, x, y, x(90) + 10, y(1.3))).toEqual({
      kind: 'you',
      index: 0,
    });
    expect(x.domain()[0]).toBeLessThan(80);
  });
  it('summarises a label group for the table view', () => {
    const g = summarize(ref, 'F');
    expect(g.n).toBe(2);
    expect(g.f0Median).toBe(220);
  });
});

describe('prediction placeholder', () => {
  it('is clearly labelled as not available yet', async () => {
    const r = await placeholder.predict(cues);
    expect(r.status).toBe('unavailable');
    expect(JSON.stringify(r)).toMatch(/not available yet/i);
  });
});

describe('wav parsing', () => {
  it('reads 16 bit stereo and mixes to mono', () => {
    const b = new ArrayBuffer(44 + 8);
    const v = new DataView(b);
    const w = (o: number, s: string) =>
      [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
    w(0, 'RIFF');
    v.setUint32(4, 36 + 8, true);
    w(8, 'WAVE');
    w(12, 'fmt ');
    v.setUint32(16, 16, true);
    v.setUint16(20, 1, true);
    v.setUint16(22, 2, true);
    v.setUint32(24, 8000, true);
    v.setUint32(28, 32000, true);
    v.setUint16(32, 4, true);
    v.setUint16(34, 16, true);
    w(36, 'data');
    v.setUint32(40, 8, true);
    v.setInt16(44, 16384, true);
    v.setInt16(46, -16384, true);
    v.setInt16(48, 32767, true);
    v.setInt16(50, 32767, true);
    const p = parseWav(b)!;
    expect(p.rate).toBe(8000);
    expect(Array.from(p.samples).map((x) => +x.toFixed(2))).toEqual([0, 1]);
    expect(parseWav(new ArrayBuffer(10))).toBeNull();
  });
});

describe('storage', () => {
  const session = (id: string, t: string): Session => ({
    id,
    createdAt: t,
    source: 'file',
    fileName: 'a.wav',
    device: { userAgent: 'x', sampleRate: 16000 },
    appVersion: '0.1.0',
    methodVersion: 2,
    result: {
      cues,
      passage: {} as never,
      checks: {} as never,
      flags: [],
      voice: mkVoice(),
    },
  });
  beforeEach(async () => {
    resetDb();
    for (const s of await listSessions()) await deleteSession(s.id);
  });
  it('saves, lists newest first, exports and re-imports without duplicates', async () => {
    await saveSession(session('a', '2026-01-01T00:00:00Z'));
    await saveSession(session('b', '2026-02-01T00:00:00Z'));
    const list = await listSessions();
    expect(list.map((s) => s.id)).toEqual(['b', 'a']);
    const text = exportJson(list);
    expect(await importSessions(parseExport(text))).toBe(0);
    await deleteSession('a');
    expect(await importSessions(parseExport(text))).toBe(1);
    expect((await listSessions()).map((s) => s.id)).toEqual(['b', 'a']);
  });
  it('keeps weight and CPPS readings, suppressed ones included, through the store and an export', async () => {
    const s = session('v', '2026-03-01T00:00:00Z');
    s.result.voice.weight.h1a3Star = {
      value: null,
      unit: 'dB',
      usable: 12,
      tier: 'measured',
      suppressed: 'too-few-frames',
    };
    await saveSession(s);
    const [got] = (await listSessions()).filter((x) => x.id === 'v');
    expect(got.result.voice).toEqual(s.result.voice);
    expect(got.result.voice.weight.h1a3Star.value).toBeNull();
    expect(got.result.voice.cpps.vowels.value).toBe(15);
    const back = parseExport(exportJson([got]))[0];
    expect(back.result.voice).toEqual(s.result.voice);
  });
  it('rejects files that are not exports', () => {
    expect(() => parseExport('nope')).toThrow(/not JSON/);
    expect(() => parseExport('{"format":"x"}')).toThrow(
      /not a vocalotl export/,
    );
    expect(() =>
      parseExport(
        JSON.stringify({
          format: 'vocalotl-sessions/1',
          sessions: [{ id: 1 }],
        }),
      ),
    ).toThrow(/damaged/);
  });
  it('rejects an export whose sessions lack methodVersion, before any write', async () => {
    await saveSession(session('a', '2026-01-01T00:00:00Z'));
    const { methodVersion: _drop, ...old } = session('b', '2026-02-01T00:00:00Z');
    const text = JSON.stringify({
      format: 'vocalotl-sessions/1',
      sessions: [session('c', '2026-03-01T00:00:00Z'), old],
    });
    expect(() => parseExport(text)).toThrow(/without a method version/);
    expect((await listSessions()).map((s) => s.id)).toEqual(['a']);
  });
});
