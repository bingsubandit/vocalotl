import { beforeEach, describe, expect, it } from 'vitest';
import {
  activeDestination,
  blobId,
  browserDestination,
  placeName,
  registeredDestinations,
  saveTake,
  type BlobMeta,
  type StorageDestination,
} from './destination';
import {
  deleteAllAudio,
  deleteAudio,
  deleteSession,
  listAudio,
  listRecordingOnly,
  listSessions,
  loadAudio,
  memoryAudio,
  resetDb,
} from './storage';
import { mkSession } from './testkit';

const pcm = () => Int16Array.from({ length: 800 }, (_, i) => i - 400);
const s = () => mkSession('t1', '2026-01-01T00:00:00Z');

beforeEach(async () => {
  resetDb();
  await deleteAllAudio();
  for (const x of await listSessions()) await deleteSession(x.id);
});

describe('the browser destination', () => {
  it('is local, needs no connection, is connected', () => {
    expect(browserDestination).toMatchObject({
      id: 'browser',
      displayName: 'This browser',
      kind: 'local',
      needsConnection: false,
    });
    expect(browserDestination.status()).toEqual({ state: 'connected' });
  });

  it('puts, gets, lists and deletes a recording and progress (contract)', async () => {
    const d = browserDestination;
    const bytes = new Uint8Array(new Int16Array([1, -2, 300]).buffer);
    await d.put(blobId('recording', 'r1'), bytes, {
      kind: 'recording',
      id: 'r1',
    });
    await d.put(
      blobId('progress', 't1'),
      new TextEncoder().encode(JSON.stringify(s())),
      { kind: 'progress', id: 't1' },
    );
    expect(
      Array.from(new Int16Array((await d.get('recording/r1')).slice().buffer)),
    ).toEqual([1, -2, 300]);
    expect(
      JSON.parse(new TextDecoder().decode(await d.get('progress/t1'))).id,
    ).toBe('t1');
    const l = await d.list();
    expect(l.map((m) => `${m.kind}/${m.id}`).sort()).toEqual([
      'progress/t1',
      'recording/r1',
    ]);
    await d.delete('recording/r1');
    await d.delete('progress/t1');
    expect(await d.list()).toEqual([]);
  });

  it('fails on a missing blob, a bad id and a mismatched id', async () => {
    await expect(browserDestination.get('recording/nope')).rejects.toThrow();
    await expect(browserDestination.get('weird/x')).rejects.toThrow();
    await expect(
      browserDestination.put('recording/a', new Uint8Array(2), {
        kind: 'recording',
        id: 'b',
      }),
    ).rejects.toThrow();
  });
});

describe('registry', () => {
  it('offers only this browser while the cloud flag is off, and falls back to it for an unknown id', () => {
    expect(registeredDestinations().map((d) => d.id)).toEqual(['browser']);
    expect(activeDestination({ destinationId: 'drive' })).toBe(
      browserDestination,
    );
  });
});

describe('a recording kept without its results', () => {
  const opts = {
    keepRecordings: true,
    keepProgress: false,
    destinationId: 'browser',
  };

  it('is a minimal row: listed apart from the sessions, with its audio and no measurements', async () => {
    const out = await saveTake(opts, s(), pcm());
    expect(out).toMatchObject({
      progressSaved: false,
      recordingSaved: true,
      recordingOnly: true,
    });
    expect(await listSessions()).toEqual([]);
    const rows = await listRecordingOnly();
    expect(rows).toHaveLength(1);
    expect(rows[0]).toMatchObject({
      id: 't1',
      recordingOnly: true,
      durationS: 800 / 16000,
    });
    expect(rows[0].audio.samples).toBe(800);
    expect('result' in rows[0]).toBe(false);
    expect(await listAudio()).toHaveLength(1);
  });

  it('is deleted whole by deleteSession, by deleteAudio and by deleteAllAudio', async () => {
    for (const del of [
      () => deleteSession('t1'),
      () => deleteAudio('t1'),
      () => deleteAllAudio(),
    ]) {
      await saveTake(opts, s(), pcm());
      await del();
      expect(await listRecordingOnly()).toEqual([]);
      expect(await listAudio()).toEqual([]);
    }
  });

  it('is not made when the recording itself is refused', async () => {
    const d = {
      ...browserDestination,
      put: async () => {
        throw new Error('full');
      },
    };
    const out = await saveTake(opts, s(), pcm(), d);
    expect(out).toMatchObject({
      recordingSaved: false,
      recordingOnly: false,
      recordingFailed: true,
    });
  });
});

describe('memory audio', () => {
  it('is played in place of the stored copy, and only while it is held', async () => {
    expect(await loadAudio('m1')).toBeNull();
    memoryAudio.set('m1', { id: 'm1', rate: 16000, pcm: pcm() });
    expect((await loadAudio('m1'))?.pcm.length).toBe(800);
    memoryAudio.clear();
    expect(await loadAudio('m1')).toBeNull();
  });
});

describe('place names', () => {
  it('reads "this browser" in a sentence and a provider by its own name', () => {
    expect(placeName(browserDestination)).toBe('this browser');
    expect(placeName({ kind: 'cloud', displayName: 'Google Drive' })).toBe(
      'Google Drive',
    );
  });
});

describe('saveTake follows the settings', () => {
  const cases = [
    { keepRecordings: false, keepProgress: false },
    { keepRecordings: false, keepProgress: true },
    { keepRecordings: true, keepProgress: false },
    { keepRecordings: true, keepProgress: true },
  ];
  for (const c of cases)
    it(`keepRecordings=${c.keepRecordings} keepProgress=${c.keepProgress}`, async () => {
      const out = await saveTake(
        { ...c, destinationId: 'browser' },
        s(),
        pcm(),
      );
      expect(out).toEqual({
        progressSaved: c.keepProgress,
        recordingSaved: c.keepRecordings,
        recordingOnly: c.keepRecordings && !c.keepProgress,
        recordingFailed: false,
      });
      const sessions = await listSessions();
      const audio = await listAudio();
      expect(await listRecordingOnly()).toHaveLength(
        c.keepRecordings && !c.keepProgress ? 1 : 0,
      );
      expect(sessions).toHaveLength(c.keepProgress ? 1 : 0);
      expect(audio).toHaveLength(c.keepRecordings ? 1 : 0);
      if (c.keepProgress)
        expect(sessions[0].audio?.samples).toBe(
          c.keepRecordings ? 800 : undefined,
        );
    });

  it('writes nothing at all when both are off', async () => {
    await saveTake(
      { keepRecordings: false, keepProgress: false, destinationId: 'browser' },
      s(),
      pcm(),
    );
    expect(await browserDestination.list()).toEqual([]);
  });

  function fake(
    failOn: BlobMeta['kind'] | null,
  ): StorageDestination & { log: string[] } {
    const log: string[] = [];
    return {
      ...browserDestination,
      log,
      put: async (b, _bytes, m) => {
        if (m.kind === failOn) throw new Error('full');
        log.push(`put ${b}`);
      },
      delete: async (b) => void log.push(`delete ${b}`),
    };
  }

  it('keeps the numbers when the destination refuses the recording', async () => {
    const d = fake('recording');
    const out = await saveTake(
      { keepRecordings: true, keepProgress: true, destinationId: 'x' },
      s(),
      pcm(),
      d,
    );
    expect(out).toEqual({
      progressSaved: true,
      recordingSaved: false,
      recordingOnly: false,
      recordingFailed: true,
    });
    expect(d.log).toEqual(['put progress/t1']);
  });

  it('throws, and removes the recording it just stored, when the result cannot be stored', async () => {
    const d = fake('progress');
    await expect(
      saveTake(
        { keepRecordings: true, keepProgress: true, destinationId: 'x' },
        s(),
        pcm(),
        d,
      ),
    ).rejects.toThrow('full');
    expect(d.log).toEqual(['put recording/t1', 'delete recording/t1']);
  });
});
