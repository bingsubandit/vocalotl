import { openDB } from 'idb';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { LocalPlayer } from './localplayer.svelte';
import { METHOD_VERSION } from './method';
import {
  encodeWav,
  formatBytes,
  fromBase64,
  fromInt16,
  peaks,
  toBase64,
  toInt16,
} from './pcm';
import { mergeRecompute, outdated, recomputeAll } from './recompute';
import {
  db,
  deleteAllAudio,
  deleteAudio,
  deleteSession,
  exportJson,
  importSessions,
  listAudio,
  listSessions,
  loadAudio,
  parseExportFull,
  parseExport,
  resetDb,
  saveSession,
  saveSessionWithAudio,
} from './storage';
import { mkSession } from './testkit';
import type { AnalysisResult } from './analysis';

const tone = (n: number, a = 0.5) =>
  Int16Array.from({ length: n }, (_, i) =>
    Math.round(a * 32767 * Math.sin(i / 7)),
  );

describe('pcm', () => {
  it('Int16 round trip within one step, clipping at full scale', () => {
    const x = Float32Array.from([0, 0.5, -0.5, 1, -1, 2, -2]);
    const y = fromInt16(toInt16(x));
    expect(Array.from(y).map((v) => +v.toFixed(3))).toEqual([
      0, 0.5, -0.5, 1, -1, 1, -1,
    ]);
  });
  it('peaks are scaled so the loudest bin is 1, and silence stays 0', () => {
    const p = peaks(tone(1600, 0.1), 16);
    expect(Math.max(...p)).toBe(1);
    expect(p).toHaveLength(16);
    expect(peaks(new Int16Array(100), 4)).toEqual([0, 0, 0, 0]);
    expect(peaks(new Int16Array(0), 3)).toEqual([0, 0, 0]);
  });
  it('WAV header and base64 round trip', () => {
    const x = tone(100);
    const w = encodeWav(x, 16000);
    expect(w.byteLength).toBe(44 + 200);
    expect(String.fromCharCode(...w.subarray(0, 4))).toBe('RIFF');
    expect(Array.from(fromBase64(toBase64(x)))).toEqual(Array.from(x));
    expect(formatBytes(1_900_000)).toBe('1.8 MB');
    expect(formatBytes(100)).toBe('1 KB');
  });
});

describe('storage migration and audio', () => {
  beforeEach(async () => {
    resetDb();
    await deleteAllAudio();
    for (const s of await listSessions()) await deleteSession(s.id);
  });

  it('a version 1 database (sessions only, no audio store) still loads, and gains the audio store', async () => {
    const name = 'vocalotl-v1-' + Math.random();
    const old = await openDB(name, 1, {
      upgrade(d) {
        d.createObjectStore('sessions', { keyPath: 'id' }).createIndex(
          'by-date',
          'createdAt',
        );
      },
    });
    const s = mkSession('old', '2025-12-01T10:00:00Z');
    delete (s as { audio?: unknown }).audio;
    delete (s as { methodVersion?: unknown }).methodVersion;
    await old.put('sessions', s);
    old.close();
    resetDb();
    const d = await db(name);
    expect(d.objectStoreNames.contains('audio')).toBe(true);
    const list = await d.getAllFromIndex('sessions', 'by-date');
    expect(list.map((x) => x.id)).toEqual(['old']);
    expect(list[0].audio).toBeUndefined();
    expect(
      (list[0] as { methodVersion?: number }).methodVersion,
    ).toBeUndefined(); // read as method 1
    expect(await d.get('audio', 'old')).toBeUndefined();
    d.close();
    resetDb();
  });

  it('saves a session with its recording, lists metadata, loads, deletes one recording and all', async () => {
    const pcm = tone(16000);
    const r = await saveSessionWithAudio(
      mkSession('a', '2026-01-01T00:00:00Z'),
      pcm,
    );
    await saveSessionWithAudio(
      mkSession('b', '2026-01-02T00:00:00Z'),
      tone(8000),
    );
    expect(r.audioSaved).toBe(true);
    const list = await listSessions();
    expect(list.map((s) => s.audio?.bytes)).toEqual([16000, 32000]);
    expect(Array.from((await loadAudio('a'))!.pcm)).toEqual(Array.from(pcm));
    await deleteAudio('a');
    expect(await loadAudio('a')).toBeNull();
    expect(
      (await listSessions()).find((s) => s.id === 'a')!.audio,
    ).toBeUndefined();
    expect(await deleteAllAudio()).toBe(1);
    expect((await listSessions()).every((s) => !s.audio)).toBe(true);
    expect((await listSessions()).length).toBe(2); // the numbers stay
  });

  it('deleting a session deletes its recording; no recording is fine', async () => {
    await saveSessionWithAudio(
      mkSession('a', '2026-01-01T00:00:00Z'),
      tone(100),
    );
    const r = await saveSessionWithAudio(
      mkSession('n', '2026-01-02T00:00:00Z'),
      null,
    );
    expect(r.audioSaved).toBe(false);
    await deleteSession('a');
    expect(await loadAudio('a')).toBeNull();
  });

  it('export without audio omits recordings, with audio round-trips through import', async () => {
    await saveSessionWithAudio(
      mkSession('a', '2026-01-01T00:00:00Z'),
      tone(500),
    );
    const list = await listSessions();
    const plain = parseExportFull(exportJson(list));
    expect(plain.recordings).toEqual([]);
    expect(plain.sessions[0].audio).toBeUndefined();
    const full = exportJson(list, await listAudio());
    expect(parseExport(full)).toHaveLength(1); // old API still works
    await deleteSession('a');
    const p = parseExportFull(full);
    expect(await importSessions(p.sessions, p.recordings)).toBe(1);
    expect((await loadAudio('a'))!.pcm.length).toBe(500);
    expect((await listSessions())[0].audio?.bytes).toBe(1000);
  });

  it('an export from before audio existed imports unchanged', async () => {
    const s = mkSession('o', '2025-01-01T00:00:00Z');
    const text = JSON.stringify({
      format: 'vocalotl-sessions/1',
      sessions: [s],
    });
    const p = parseExportFull(text);
    expect(await importSessions(p.sessions, p.recordings)).toBe(1);
    expect(await loadAudio('o')).toBeNull();
  });
});

describe('recompute path', () => {
  beforeEach(async () => {
    resetDb();
    await deleteAllAudio();
    for (const s of await listSessions()) await deleteSession(s.id);
  });
  const fresh = (scale: number): AnalysisResult => ({
    cues: {
      ...mkSession('x', '2026-01-01T00:00:00Z').result.cues,
      scale,
      scaleCi: [scale - 0.01, scale + 0.01],
    },
    passage: {
      ...mkSession('x', '2026-01-01T00:00:00Z').result.passage,
      clipFrac: 0.5,
    },
    checks: { findings: [] } as never,
    flags: [],
    scaleCriterion: 'fuse',
  });

  it('a session without methodVersion is method 1; only older sessions are outdated, split by recording', async () => {
    const a = mkSession('a', '2026-01-01T00:00:00Z', { bytes: 100 });
    const b = mkSession('b', '2026-01-02T00:00:00Z');
    const c = mkSession('c', '2026-01-03T00:00:00Z', {
      methodVersion: 2,
      bytes: 100,
    });
    expect(outdated([a, b, c], 1)).toEqual({ recomputable: [], stuck: [] });
    const o = outdated([a, b, c], 2);
    expect(o.recomputable.map((s) => s.id)).toEqual(['a']);
    expect(o.stuck.map((s) => s.id)).toEqual(['b']);
    expect(METHOD_VERSION).toBeGreaterThanOrEqual(1);
  });

  it('re-runs the analysis on the stored audio, stamps the new version, keeps the recording checks', async () => {
    const base = mkSession('a', '2026-01-01T00:00:00Z');
    base.result.checks = { findings: [] } as never;
    await saveSessionWithAudio(base, tone(1600));
    await saveSessionWithAudio(mkSession('b', '2026-01-02T00:00:00Z'), null);
    const analyze = vi.fn(async () => fresh(1.2));
    const progress: number[] = [];
    const out = await recomputeAll(await listSessions(), analyze, {
      current: 2,
      onProgress: (d) => progress.push(d),
    });
    expect(out).toEqual({ done: 1, failed: 0, skipped: 1 });
    expect(progress).toEqual([1]);
    expect(analyze).toHaveBeenCalledTimes(1);
    const [audio, rate] = analyze.mock.calls[0] as unknown as [
      Float32Array,
      number,
    ];
    expect(audio).toHaveLength(1600);
    expect(rate).toBe(16000);
    const l = await listSessions();
    const a = l.find((s) => s.id === 'a')!;
    expect(a.result.cues.scale).toBe(1.2);
    expect(a.methodVersion).toBe(2);
    expect(a.scaleCriterion).toBe('fuse');
    expect(a.result.scaleCriterion).toBe('fuse');
    expect(a.result.checks).toEqual({ findings: [] });
    expect(a.audio).toBeDefined();
    expect(l.find((s) => s.id === 'b')!.result.cues.scale).toBe(1.0); // untouched
    // nothing left to do
    expect(outdated(l, 2).recomputable).toEqual([]);
  });

  it('counts a failing analysis and carries on', async () => {
    await saveSessionWithAudio(
      mkSession('a', '2026-01-01T00:00:00Z'),
      tone(100),
    );
    await saveSessionWithAudio(
      mkSession('b', '2026-01-02T00:00:00Z'),
      tone(100),
    );
    let n = 0;
    const out = await recomputeAll(
      await listSessions(),
      async () => {
        if (n++ === 0) throw new Error('too-short');
        return fresh(1.1);
      },
      { current: 2 },
    );
    expect(out).toMatchObject({ done: 1, failed: 1 });
  });

  it('mergeRecompute keeps the old clipping share and checks, takes the new cues', () => {
    const old = mkSession('a', '2026-01-01T00:00:00Z').result;
    old.passage = { ...old.passage, clipFrac: 0.01 };
    const m = mergeRecompute(old, fresh(1.3));
    expect(m.cues.scale).toBe(1.3);
    expect(m.passage.clipFrac).toBe(0.01);
    expect(m.scaleCriterion).toBe('fuse');
  });
});

describe('local player', () => {
  class FakeAudio {
    preload = '';
    src = '';
    currentTime = 0;
    duration = 10;
    paused = true;
    #l = new Map<string, (() => void)[]>();
    addEventListener(e: string, f: () => void) {
      this.#l.set(e, [...(this.#l.get(e) ?? []), f]);
    }
    emit(e: string) {
      this.#l.get(e)?.forEach((f) => f());
    }
    play() {
      this.paused = false;
      queueMicrotask(() => this.emit('playing'));
      return Promise.resolve();
    }
    pause() {
      this.paused = true;
    }
  }
  const rec = { id: 'a', rate: 16000, pcm: tone(1600) };
  URL.createObjectURL = () => 'blob:x';
  URL.revokeObjectURL = () => {};

  it('plays, reports progress, seeks, and one source stops the other', async () => {
    const el = new FakeAudio();
    const p = new LocalPlayer(
      async () => rec,
      () => el as unknown as HTMLAudioElement,
    );
    p.toggle('a');
    await vi.waitFor(() => expect(p.state).toBe('playing'));
    el.currentTime = 2.5;
    expect(p.progress()).toBeCloseTo(0.25, 5);
    p.seek('a', 0.8);
    expect(el.currentTime).toBeCloseTo(8, 5);
    p.stop();
    expect(p.current).toBe('');
    // seek from idle starts playing at that point, once the length is known
    p.seek('a', 0.5);
    await vi.waitFor(() => expect(p.current).toBe('a'));
    el.emit('loadedmetadata');
    expect(el.currentTime).toBeCloseTo(5, 5);
    const other = new LocalPlayer(
      async () => rec,
      () => new FakeAudio() as unknown as HTMLAudioElement,
    );
    other.toggle('a');
    expect(p.current).toBe(''); // started the other: this one stopped
  });
  it('playThen calls back once when the recording ends by itself, never after a stop', async () => {
    const el = new FakeAudio();
    const p = new LocalPlayer(
      async () => rec,
      () => el as unknown as HTMLAudioElement,
    );
    const then = vi.fn();
    await p.playThen('a', then);
    el.emit('ended');
    expect(then).toHaveBeenCalledTimes(1);
    expect(p.current).toBe('');
    await p.playThen('a', then);
    p.stop();
    el.emit('ended');
    expect(then).toHaveBeenCalledTimes(1);
    await p.playThen('a', then);
    await p.play('a'); // replaced by a plain play: the callback is dropped
    el.emit('ended');
    expect(then).toHaveBeenCalledTimes(1);
  });
  it('a missing recording is an error state, not a crash', async () => {
    const p = new LocalPlayer(
      async () => null,
      () => new FakeAudio() as unknown as HTMLAudioElement,
    );
    p.toggle('zz');
    await vi.waitFor(() => expect(p.state).toBe('error'));
  });
});
