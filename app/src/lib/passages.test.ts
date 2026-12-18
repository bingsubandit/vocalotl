// The reading texts: manifest and files agree, every graph covers its text, and (with espeak-ng, a formant synthesiser, as
// bench/passages/aligntest.py) a synthetic reading of each passage passes the analysis gate on its own graph and fails it
// on every other passage's graph. The synthesiser makes the audio at test time; nothing is committed.
// Needs `npm run prepare-data` (public/data holds the graphs).
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import { analyzeRecording, createEngines, detectPassage, parseGraph, type Engines } from './analysis';
import { parseWav } from './audio';
import { PASSAGE_KEY, PASSAGES, loadLastPassage, passageCounts, passageOf, saveLastPassage, type PassageId } from './passages';
import { PASSAGE_LIMITS } from './quality';

const root = resolve(process.cwd(), '..');
const align = (f: string) => resolve(root, 'crates/align/data', f);
const data = (f: string) => resolve(process.cwd(), 'public/data', f);
const manifest = JSON.parse(readFileSync(align('passages.json'), 'utf8')).passages as {
  id: string;
  name: string;
  icon: string;
  text: string;
  graph: string;
}[];
const words = (t: string) => t.toLowerCase().match(/[a-z]+(?:'[a-z]+)*/g) ?? [];

describe('the manifest', () => {
  it('lists the same passages as the app, in the same order, with the same files', () => {
    expect(PASSAGES.map((p) => ({ ...p }))).toEqual(
      manifest.map((m) => ({ id: m.id, name: m.name, icon: m.icon, text: m.text, graph: m.graph })),
    );
  });
  it.each(manifest)('$id: its word graph has one entry per word of its text, the same as the deployed copy', (m) => {
    const text = readFileSync(align(m.text), 'utf8');
    const g = parseGraph(readFileSync(align(m.graph), 'utf8'));
    expect(g.length).toBe(words(text).length);
    expect(g.every((w) => w.length > 0 && w.every((v) => v.length > 0))).toBe(true);
    expect(readFileSync(data(m.graph), 'utf8')).toBe(readFileSync(align(m.graph), 'utf8'));
    expect(readFileSync(data(m.text), 'utf8')).toBe(text);
  });
  it('about as long as the Rainbow Passage or longer, and under 130 words, so one reading is under a minute', () => {
    for (const m of manifest) {
      const n = words(readFileSync(align(m.text), 'utf8')).length;
      expect(n).toBeGreaterThanOrEqual(90);
      expect(n).toBeLessThan(130);
    }
  });
});

describe('the passage of a session', () => {
  it('a session without one is Rainbow', () => {
    expect(passageOf({})).toBe('rainbow');
    expect(passageOf({ passage: 'storm' })).toBe('storm');
    expect(passageCounts([{}, { passage: 'wind' }, { passage: 'wind' }])).toEqual({ rainbow: 1, wind: 2, bakery: 0, storm: 0 });
  });
  it('the last text read is remembered in this browser, and in memory when storage is blocked', () => {
    localStorage.removeItem(PASSAGE_KEY);
    saveLastPassage('bakery');
    expect(localStorage.getItem(PASSAGE_KEY)).toBe('bakery');
    expect(loadLastPassage()).toBe('bakery');
    localStorage.setItem(PASSAGE_KEY, 'nonsense');
    expect(loadLastPassage()).toBe('bakery'); // an unknown value is ignored
    const blocked = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    expect(loadLastPassage()).toBe('bakery');
    blocked.mockRestore();
    localStorage.removeItem(PASSAGE_KEY);
  });
});

const espeak = spawnSync('espeak-ng', ['--version']).status === 0;
describe.skipIf(!espeak)('synthetic readings (espeak-ng)', () => {
  let eng: Engines;
  let tmp: string;
  const readings = new Map<PassageId, { samples: Float32Array; rate: number }>();
  beforeAll(async () => {
    vi.stubGlobal('fetch', async (u: string) => new Response(readFileSync(u)));
    eng = await createEngines({
      dsp: data('dsp.wasm'),
      alignWasm: data('align.wasm'),
      alignModel: data('align.bin'),
      graphs: Object.fromEntries(PASSAGES.map((p) => [p.id, data(p.graph)])),
    });
    tmp = mkdtempSync(join(tmpdir(), 'vocalotl-passages-'));
    for (const p of PASSAGES) {
      const out = join(tmp, `${p.id}.wav`);
      execFileSync('espeak-ng', ['-v', 'en-us', '-s', '160', '-w', out, readFileSync(data(p.text), 'utf8')]);
      const b = readFileSync(out);
      const w = parseWav(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer)!;
      readings.set(p.id, { samples: w.samples, rate: w.rate });
    }
  }, 120_000);
  afterAll(() => rmSync(tmp, { recursive: true, force: true }));

  const gate = (spoken: PassageId, graph: PassageId) => {
    const r = readings.get(spoken)!;
    try {
      const a = analyzeRecording(eng, r.samples, r.rate, graph);
      return {
        pass: a.passage.wordsFound / a.passage.wordsInScript >= PASSAGE_LIMITS.minWordsFoundFrac && a.passage.garbageFrac <= PASSAGE_LIMITS.maxGarbageFrac,
        found: a.passage.wordsFound / a.passage.wordsInScript,
        flags: a.flags.map((f) => f.id),
      };
    } catch {
      return { pass: false, found: 0, flags: ['error'] }; // the pipeline's plain errors also stop a wrong text
    }
  };

  it.each(PASSAGES.map((p) => p.id))('%s: its own reading passes the gate on its own graph', (id) => {
    const g = gate(id, id);
    expect(g.pass, JSON.stringify(g)).toBe(true);
    expect(g.flags).not.toContain('incomplete-read');
    expect(g.flags).not.toContain('unmatched-speech');
  }, 60_000);

  it('a reading of one passage fails the gate on every other passage', () => {
    for (const s of PASSAGES)
      for (const t of PASSAGES)
        if (s.id !== t.id) {
          const g = gate(s.id, t.id);
          expect(g.pass, `${s.id} read, ${t.id} chosen: ${JSON.stringify(g)}`).toBe(false);
        }
  }, 120_000);

  // A file is of any text: the passages are tried last-used first and the first that passes the gate wins.
  const order = (last: PassageId) => [last, ...PASSAGES.map((p) => p.id).filter((id) => id !== last)];
  it.each(PASSAGES.map((p) => p.id))('%s: a file of it is detected whichever text was used last', (id) => {
    const r = readings.get(id)!;
    for (const last of PASSAGES.map((p) => p.id)) {
      const t0 = performance.now();
      expect(detectPassage(eng, r.samples, r.rate, order(last)), `last used ${last}`).toBe(id);
      console.log(`detect ${id} (last used ${last}): ${(performance.now() - t0).toFixed(0)} ms`);
    }
  }, 120_000);
  it('a reading of another text is no passage', () => {
    const out = join(tmp, 'other.wav');
    execFileSync('espeak-ng', ['-v', 'en-us', '-s', '160', '-w', out,
      'Yesterday the committee met in the old library to discuss the budget for the new bridge across the river. After a long debate about steel, concrete and the cost of labour, they agreed to postpone the vote until the engineers had finished their survey of the northern bank, where the ground was softer than expected.']);
    const b = readFileSync(out);
    const w = parseWav(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer)!;
    expect(detectPassage(eng, w.samples, w.rate, order('rainbow'))).toBeNull();
  }, 60_000);
});
