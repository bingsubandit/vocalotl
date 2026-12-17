import { openDB } from 'idb';
import { describe, expect, it } from 'vitest';
import { DB_VERSION, db, listSessions, resetDb, saveSession } from './storage';
import { mkSession } from './testkit';

// A browser that holds the database at a higher version refuses a lower one, and then nothing saves.
describe('database version', () => {
  it('opens a database a browser already holds at version 2', async () => {
    const name = 'vocalotl-v2-existing';
    const old = await openDB(name, 2, {
      upgrade(d) {
        d.createObjectStore('sessions', { keyPath: 'id' }).createIndex(
          'by-date',
          'createdAt',
        );
        d.createObjectStore('audio', { keyPath: 'id' });
      },
    });
    old.close();
    resetDb();
    const d = await db(name);
    expect(d.version).toBe(DB_VERSION);
    d.close();
    resetDb();
  });
  it('is never below 2', () => {
    expect(DB_VERSION).toBeGreaterThanOrEqual(2);
  });
  it('saves and lists in a fresh database', async () => {
    resetDb();
    const s = mkSession('dbv-1', '2026-12-17T10:00:00Z');
    await saveSession(s);
    expect((await listSessions()).some((x) => x.id === s.id)).toBe(true);
  });
});
