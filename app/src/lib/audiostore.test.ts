import { beforeEach, describe, expect, it, vi } from 'vitest';
import { LocalPlayer } from './localplayer.svelte';
import {
  encodeWav,
  formatBytes,
  fromBase64,
  fromInt16,
  peaks,
  toBase64,
  toInt16,
} from './pcm';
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

describe('storage and audio', () => {
  beforeEach(async () => {
    resetDb();
    await deleteAllAudio();
    for (const s of await listSessions()) await deleteSession(s.id);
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
