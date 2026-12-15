import { beforeEach, describe, expect, it } from 'vitest';
import {
  commitDelete,
  endDelete,
  pendingDelete,
  requestDelete,
  undoDelete,
} from './deferredDelete.svelte';
import {
  deleteAllAudio,
  deleteSession,
  listAudio,
  listSessions,
  loadAudio,
  memoryAudio,
  resetDb,
  saveSessionWithAudio,
} from './storage';
import { mkSession } from './testkit';

const s = () => mkSession('d1', '2026-01-01T00:00:00Z');

beforeEach(async () => {
  await endDelete();
  memoryAudio.clear();
  resetDb();
  await deleteAllAudio();
  for (const x of await listSessions()) await deleteSession(x.id);
  await saveSessionWithAudio(s(), new Int16Array(800));
});

describe('delete with Undo', () => {
  it('destroys nothing when asked: the session and its recording stay stored, the recording plays from memory', async () => {
    const stored = (await listSessions())[0];
    await requestDelete(stored);
    expect(pendingDelete.session?.id).toBe('d1');
    expect(pendingDelete.committed).toBe(false);
    expect(await listSessions()).toHaveLength(1);
    expect(await listAudio()).toHaveLength(1);
    expect((await loadAudio('d1'))?.pcm.length).toBe(800);
  });

  it('Undo drops the request and nothing was lost', async () => {
    await requestDelete((await listSessions())[0]);
    expect(undoDelete()).toBe(true);
    expect(pendingDelete.session).toBeNull();
    expect(await listSessions()).toHaveLength(1);
    expect(await listAudio()).toHaveLength(1);
    expect(memoryAudio.has('d1')).toBe(false);
  });

  it('committing deletes the session and its recording; the page keeps the session from memory; Undo is then too late', async () => {
    await requestDelete((await listSessions())[0]);
    await commitDelete();
    expect(await listSessions()).toEqual([]);
    expect(await listAudio()).toEqual([]);
    expect(pendingDelete.session?.id).toBe('d1'); // still shown from memory
    expect(pendingDelete.committed).toBe(true);
    expect(undoDelete()).toBe(false);
    expect((await loadAudio('d1'))?.pcm.length).toBe(800); // memory copy still plays
  });

  it('leaving the page carries the delete out and forgets the memory copy', async () => {
    await requestDelete((await listSessions())[0]);
    await endDelete();
    expect(await listSessions()).toEqual([]);
    expect(pendingDelete.session).toBeNull();
    expect(await loadAudio('d1')).toBeNull();
  });

  it('a second request first carries out the first', async () => {
    await saveSessionWithAudio(mkSession('d2', '2026-01-02T00:00:00Z'), null);
    const [d2, d1] = await listSessions();
    await requestDelete(d1);
    await requestDelete(d2);
    expect((await listSessions()).map((x) => x.id)).toEqual(['d2']);
    expect(pendingDelete.session?.id).toBe('d2');
  });
});
