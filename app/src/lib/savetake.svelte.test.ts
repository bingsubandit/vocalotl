// The save path as a microphone take reaches it on a phone: a session built like App.svelte builds it (reactive state
// inside, the track's settings, the check report), and an IndexedDB connection the browser has dropped underneath.
import { beforeEach, describe, expect, it } from 'vitest';
import { saveTake } from './destination';
import {
  db,
  deleteAllAudio,
  deleteSession,
  listSessions,
  loadAudio,
  memoryAudio,
  resetDb,
  saveSession,
  type Session,
} from './storage';
import { mkSession } from './testkit';
import type { CheckReport } from './dsp';

const keepAll = {
  keepRecordings: true,
  keepProgress: true,
  destinationId: 'browser',
};
const pcm = () => Int16Array.from({ length: 1600 }, (_, i) => (i % 64) - 32);

const check = (): CheckReport => ({
  sample_rate: 48000,
  seconds: 5,
  peak_db: -6,
  peak_abs: 0.5,
  clip_frac: 0,
  voiced_seconds: 3,
  noise_floor_db: -60,
  snr_db: 30,
  digital_silence_frac: null,
  pause_floor_change_db: null,
  pause_runs: [[0.5, 1]],
  band_db: [-40, -42],
  findings: [],
  thresholds: { provisional: true, snr_min_db: 20 },
});

/// Like App.svelte: `sessionCheck` is $state, the mic settings come from the track, then `$state.snapshot`.
function micSession(id: string): Session {
  const reactive = $state<{ check: CheckReport | null }>({ check: check() });
  const s: Session = {
    ...mkSession(id, '2026-12-18T09:00:00Z'),
    source: 'microphone',
    device: {
      userAgent: 'iPhone',
      label: 'iPhone Microphone',
      settings: {
        deviceId: 'x',
        echoCancellation: false,
        sampleRate: 48000,
        channelCount: 1,
      },
      sampleRate: 48000,
    },
    sessionCheck: reactive.check ?? undefined,
  };
  return $state.snapshot(s) as Session;
}

beforeEach(async () => {
  resetDb();
  memoryAudio.clear();
  await deleteAllAudio();
  for (const x of await listSessions()) await deleteSession(x.id);
});

describe('saving a microphone take', () => {
  it('stores plain data only (no proxies, functions or class instances)', async () => {
    const out = await saveTake(keepAll, micSession('mic-1'), pcm());
    expect(out).toMatchObject({ progressSaved: true, recordingSaved: true });
    const row = await (await db()).get('sessions', 'mic-1');
    expect(row).toBeDefined();
    // a structured clone of a proxy or a function throws DataCloneError; JSON keeps only plain values
    expect(() => structuredClone(row)).not.toThrow();
    expect(JSON.parse(JSON.stringify(row))).toEqual(row);
    expect((row as Session).sessionCheck?.pause_runs).toEqual([[0.5, 1]]);
  });

  it('still saves when a proxy reaches it unsnapshotted', async () => {
    const live = $state(micSession('mic-2'));
    const out = await saveTake(keepAll, live, pcm());
    expect(out.progressSaved).toBe(true);
    const row = await (await db()).get('sessions', 'mic-2');
    expect(() => structuredClone(row)).not.toThrow();
  });
});

// iOS Safari: when WebKit's storage process restarts (memory pressure during a long take, or a tab in the background),
// the open connection throws InvalidStateError or UnknownError on every call until the page reloads.
describe('a connection the browser has dropped', () => {
  it('is reopened, and the take is saved', async () => {
    (await db()).close(); // the cached connection is now dead
    const out = await saveTake(keepAll, micSession('mic-3'), pcm());
    expect(out).toMatchObject({ progressSaved: true, recordingSaved: true });
    expect((await listSessions()).map((s) => s.id)).toContain('mic-3');
    expect((await loadAudio('mic-3'))?.pcm.length).toBe(1600);
  });

  it('does not stay broken after a failed open', async () => {
    resetDb();
    // a database held at a higher version refuses this one: the open fails once
    const { openDB } = await import('idb');
    const name = 'vocalotl-failed-open';
    (await openDB(name, 5)).close();
    await expect(db(name)).rejects.toThrow();
    await expect(
      saveSession(mkSession('after', '2026-12-18T09:00:00Z')),
    ).resolves.toBeUndefined();
  });
});
