import { beforeEach, describe, expect, it } from 'vitest';
import { saveTake } from './destination';
import {
  deleteAllAudio,
  deleteSession,
  exportJson,
  importSessions,
  listAudio,
  listRecordingOnly,
  listSessions,
  parseExportFull,
  resetDb,
  saveSessionWithAudio,
  storageStats,
} from './storage';
import { mkSession } from './testkit';

const pcm = (n = 800) => Int16Array.from({ length: n }, (_, i) => i - 400);
const alone = {
  keepRecordings: true,
  keepProgress: false,
  destinationId: 'browser',
};

beforeEach(async () => {
  resetDb();
  await deleteAllAudio();
  for (const x of await listSessions()) await deleteSession(x.id);
});

async function seed() {
  await saveSessionWithAudio(
    mkSession('s1', '2026-01-01T00:00:00Z'),
    pcm(1600),
  );
  await saveSessionWithAudio(mkSession('s2', '2026-01-02T00:00:00Z'), null);
  await saveTake(alone, mkSession('r1', '2026-01-03T00:00:00Z'), pcm(800));
}

describe('recordings kept without results', () => {
  it('count in the storage stats as recordings, and not as sessions', async () => {
    await seed();
    const st = await storageStats();
    expect(st.sessions).toBe(2);
    expect(st.recordings).toBe(2); // s1's and r1's
    expect(st.recordingOnly).toBe(1);
    expect(st.recordingBytes).toBe(1600 * 2 + 800 * 2);
  });

  it('are written to an export with the recordings, and not without', async () => {
    await seed();
    const rows = await listRecordingOnly();
    const withAudio = JSON.parse(
      exportJson(await listSessions(), await listAudio(), rows),
    );
    expect(withAudio.recordingOnly.map((r: { id: string }) => r.id)).toEqual([
      'r1',
    ]);
    expect(Object.keys(withAudio.recordings).sort()).toEqual(['r1', 's1']);
    const without = JSON.parse(
      exportJson(await listSessions(), undefined, rows),
    );
    expect(without.recordingOnly).toBeUndefined();
  });

  it('come back from an export file, with their audio', async () => {
    await seed();
    const text = exportJson(
      await listSessions(),
      await listAudio(),
      await listRecordingOnly(),
    );
    await deleteAllAudio();
    for (const x of await listSessions()) await deleteSession(x.id);
    const parsed = parseExportFull(text);
    expect(parsed.recordingOnly).toHaveLength(1);
    expect(
      await importSessions(
        parsed.sessions,
        parsed.recordings,
        parsed.recordingOnly,
      ),
    ).toBe(3);
    expect((await listRecordingOnly()).map((r) => r.id)).toEqual(['r1']);
    expect((await listAudio()).map((a) => a.id).sort()).toEqual(['r1', 's1']);
    expect((await listSessions()).map((s) => s.id).sort()).toEqual([
      's1',
      's2',
    ]);
  });

  it('an export file from before recording-only rows still parses', () => {
    const text = exportJson([mkSession('a', '2026-01-01T00:00:00Z')]);
    expect(parseExportFull(text).recordingOnly).toEqual([]);
  });

  it('are removed by "delete recordings" with the other recordings', async () => {
    await seed();
    expect(await deleteAllAudio()).toBe(2);
    expect(await listRecordingOnly()).toEqual([]);
    expect(await listSessions()).toHaveLength(2);
  });
});
