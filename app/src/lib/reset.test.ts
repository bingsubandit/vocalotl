import { openDB } from 'idb';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { beforeEach, describe, expect, it } from 'vitest';
import { THEME_KEY } from '../design/theme';
import { LISTEN_DB, saveStored, loadStored } from './listen';
import { MIC_KEY } from './micpref';
import { STORAGE_SETTINGS_KEY } from './storageSettings';
import { GOAL_KEY } from './goal';
import { deleteAllVocalotlData, OWNED_STORAGE, ownedSummary } from './reset';
import {
  listAudio,
  listSessions,
  resetDb,
  saveSessionWithAudio,
  DB_VERSION,
} from './storage';
import { mkSession } from './testkit';

async function seed() {
  await saveSessionWithAudio(
    mkSession('a', '2026-01-01T00:00:00Z'),
    new Int16Array(100),
  );
  await saveSessionWithAudio(mkSession('b', '2026-01-02T00:00:00Z'), null);
  await saveStored({
    seed: 1,
    startedAt: 'x',
    ratings: { i1: { rating: 3, at: 't' } },
  } as never);
  localStorage.setItem(GOAL_KEY, '{"v":1}');
  localStorage.setItem(THEME_KEY, 'dark');
  localStorage.setItem(MIC_KEY, 'dev-1');
  localStorage.setItem(STORAGE_SETTINGS_KEY, '{"keepRecordings":true}');
  localStorage.setItem('someone-else', 'keep');
  const other = await openDB('other-app', 1, {
    upgrade: (d) => void d.createObjectStore('kv'),
  });
  await other.put('kv', 'keep', 'k');
  other.close();
}

describe('delete everything (full reset)', () => {
  beforeEach(async () => {
    localStorage.clear();
    resetDb();
  });

  // first on purpose: the fake database lives for the whole file
  it('works when nothing is stored, and does not create the listening database', async () => {
    await deleteAllVocalotlData();
    const names = (await indexedDB.databases()).map((d) => d.name);
    expect(names).not.toContain(LISTEN_DB);
  });

  it('removes every owned key and store, and nothing else', async () => {
    await seed();
    const before = await ownedSummary();
    expect(before.sessions).toBe(2);
    expect(before.localKeys.sort()).toEqual(
      [GOAL_KEY, THEME_KEY, MIC_KEY].sort(),
    );
    expect(before.listening).toBe(true);

    expect(await deleteAllVocalotlData()).toBe(2);

    expect(await listSessions()).toEqual([]);
    expect(await listAudio()).toEqual([]);
    expect(await loadStored()).toBeNull();
    for (const k of OWNED_STORAGE.localStorage)
      expect(localStorage.getItem(k)).toBeNull();
    expect(localStorage.getItem('someone-else')).toBe('keep');
    const other = await openDB('other-app', 1);
    expect(await other.get('kv', 'k')).toBe('keep');
    other.close();
    expect(await ownedSummary()).toEqual({
      sessions: 0,
      localKeys: [],
      listening: false,
    });
  });

  it('does not count the storage settings alone as data, but removes them with everything else', async () => {
    localStorage.setItem(STORAGE_SETTINGS_KEY, '{"introduced":true}');
    expect(await ownedSummary()).toEqual({
      sessions: 0,
      localKeys: [],
      listening: false,
    });
    await deleteAllVocalotlData();
    expect(localStorage.getItem(STORAGE_SETTINGS_KEY)).toBeNull();
  });

  it('is not blocked by a second connection (another open tab)', async () => {
    await seed();
    const tab2 = await openDB('vocalotl', DB_VERSION);
    let closed = false;
    tab2.addEventListener('close', () => (closed = true));
    await deleteAllVocalotlData();
    expect(await tab2.count('sessions')).toBe(0);
    expect(await tab2.count('audio')).toBe(0);
    expect(closed).toBe(false);
    tab2.close();
  });
});

// A new place that stores data must be added to OWNED_STORAGE: only these files may use browser storage APIs.
describe('storage inventory', () => {
  const root = join(import.meta.dirname, '..');
  const files: string[] = [];
  const walk = (d: string) => {
    for (const f of readdirSync(d)) {
      const p = join(d, f);
      if (statSync(p).isDirectory()) walk(p);
      else if (/\.(ts|svelte)$/.test(f) && !/\.test\.ts$/.test(f))
        files.push(p);
    }
  };
  walk(root);
  const users = (re: RegExp) =>
    files
      .filter((f) => re.test(readFileSync(f, 'utf8')))
      .map((f) => f.slice(root.length + 1))
      .sort();

  it('localStorage is used only by theme, micpref, the goal, the storage settings, the text last read, the Drive sync state and reset', () => {
    expect(users(/\blocalStorage\b/)).toEqual([
      'design/theme.ts',
      'lib/drive/state.ts',
      'lib/goal.ts',
      'lib/goalStore.svelte.ts',
      'lib/micpref.ts',
      'lib/passages.ts',
      'lib/perceptionSetting.ts',
      'lib/reset.ts',
      'lib/storageSettings.ts',
    ]);
  });
  it('IndexedDB is opened only by storage, listen and reset', () => {
    expect(users(/\bopenDB[(<]|indexedDB\.open/)).toEqual([
      'lib/listen.ts',
      'lib/reset.ts',
      'lib/storage.ts',
    ]);
  });
  it('no cookies, sessionStorage, Cache API or service worker', () => {
    expect(
      users(/document\.cookie|sessionStorage|\bcaches\.|serviceWorker/).filter(
        (f) => f !== 'lib/reset.ts', // names them in its inventory
      ),
    ).toEqual([]);
  });
});
