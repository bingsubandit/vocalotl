// Immediate sync: the triggers (open, visible again, online), the debounce, one sync at a time, and no token = "Tap to sync".
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FakeGoogle } from '../../../e2e/support/fakeGoogle';
import { liveSync, LIVE_GAP_MS, resetLiveSync, startLiveSync, tapSync, dismissConflicts } from './destination';
import { dropToken, hasToken, resetGis } from './gis';
import { setSleep } from './api';
import { loadDriveState, updateDriveState } from './state';
import { driveUi, needsTap, refreshDriveUi } from './store.svelte';
import { installFetch, installGis, uninstallGis } from './testsupport';
import { reloadSettings, updateSettings } from '../settingsStore.svelte';
import { db, deleteAllAudio, deleteSession, listSessions, resetDb } from '../storage';
import { signIn } from './destination';

let g: FakeGoogle;
let calls: string[];
const listCalls = () => calls.filter((u) => u.includes('/drive/v3/files?') || u.includes('/files?')).length;

beforeEach(async () => {
  localStorage.clear();
  reloadSettings();
  updateSettings({ keepRecordings: true, keepProgress: true, destinationId: 'drive' });
  resetDb();
  await deleteAllAudio();
  for (const x of await listSessions()) await deleteSession(x.id);
  const d = await db();
  await d.clear('sessions');
  await d.clear('audio');
  g = new FakeGoogle();
  calls = installFetch(g);
  installGis();
  setSleep(async () => {});
  resetGis();
  resetLiveSync();
  Object.defineProperty(navigator, 'onLine', { value: true, configurable: true });
  await refreshDriveUi();
});
afterEach(() => {
  uninstallGis();
  vi.restoreAllMocks();
});

describe('immediate sync', () => {
  it('with a token, one sync runs now; a second within the gap is skipped', async () => {
    await signIn();
    resetLiveSync();
    const before = listCalls();
    expect(await liveSync(1_000_000)).toBe('done');
    expect(listCalls()).toBeGreaterThan(before);
    const after = listCalls();
    expect(await liveSync(1_000_000 + LIVE_GAP_MS - 1)).toBe('skipped');
    expect(listCalls()).toBe(after);
    expect(await liveSync(1_000_000 + LIVE_GAP_MS)).toBe('done');
  });

  it('opening the app, the page becoming visible and the connection returning each trigger a sync', async () => {
    await signIn();
    const stop = startLiveSync();
    await vi.waitFor(() => expect(driveUi.lastSyncAt).not.toBeNull());
    const n0 = listCalls();
    // visible again, but inside the gap: nothing
    document.dispatchEvent(new Event('visibilitychange'));
    await refreshDriveUi();
    expect(listCalls()).toBe(n0);
    // past the gap: visible and online each sync
    resetLiveSync();
    document.dispatchEvent(new Event('visibilitychange'));
    await vi.waitFor(() => expect(listCalls()).toBeGreaterThan(n0));
    const n1 = listCalls();
    resetLiveSync();
    window.dispatchEvent(new Event('online'));
    await vi.waitFor(() => expect(listCalls()).toBeGreaterThan(n1));
    stop();
    const n2 = listCalls();
    resetLiveSync();
    window.dispatchEvent(new Event('online'));
    await refreshDriveUi();
    expect(listCalls()).toBe(n2);
  });

  it('a hidden page does not sync', async () => {
    await signIn();
    resetLiveSync();
    const stop = startLiveSync();
    await vi.waitFor(() => expect(driveUi.lastSyncAt).not.toBeNull());
    const n = listCalls();
    resetLiveSync();
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    await refreshDriveUi();
    expect(listCalls()).toBe(n);
    stop();
  });

  it('never runs beside another sync: it asks for one more afterwards', async () => {
    await signIn();
    resetLiveSync();
    const first = liveSync(5_000_000);
    const second = await liveSync(5_000_000 + LIVE_GAP_MS * 3);
    expect(second).toBe('skipped');
    expect(await first).toBe('done');
  });

  it('offline: nothing is sent', async () => {
    await signIn();
    resetLiveSync();
    Object.defineProperty(navigator, 'onLine', { value: false, configurable: true });
    const n = listCalls();
    expect(await liveSync()).toBe('skipped');
    expect(listCalls()).toBe(n);
  });
});

describe('no token: Tap to sync', () => {
  it('after a reload (linked, no token) nothing syncs and the chip shows; a tap signs in and syncs; no pop-up before', async () => {
    updateDriveState((s) => {
      s.linked = true;
    });
    await refreshDriveUi();
    expect(hasToken()).toBe(false);
    const gis = (globalThis as unknown as { __fakeGoogle: { requests: unknown[] } }).__fakeGoogle;
    expect(await liveSync()).toBe('skipped');
    const stop = startLiveSync();
    await refreshDriveUi();
    expect(gis.requests).toHaveLength(0);
    expect(calls).toHaveLength(0);
    expect(needsTap()).toBe(true);
    expect(await tapSync()).toBe('done');
    expect(gis.requests).toHaveLength(1);
    expect(needsTap()).toBe(false);
    stop();
  });

  it('the chip is not shown when never signed in, after a sign-out, or offline; and returns when the token lapses', async () => {
    await refreshDriveUi();
    expect(needsTap()).toBe(false); // never signed in
    await signIn();
    expect(needsTap()).toBe(false);
    dropToken();
    await refreshDriveUi();
    expect(needsTap()).toBe(true); // lapsed
    Object.defineProperty(navigator, 'onLine', { value: false, configurable: true });
    await refreshDriveUi();
    expect(needsTap()).toBe(false);
    Object.defineProperty(navigator, 'onLine', { value: true, configurable: true });
    updateDriveState((s) => {
      s.signedOut = true;
    });
    await refreshDriveUi();
    expect(needsTap()).toBe(false);
  });
});

describe('conflict notice', () => {
  it('is cleared by Got it', async () => {
    updateDriveState((s) => {
      s.linked = true;
      s.lastConflicts = 2;
      s.lastConflictIds = ['a', 'b'];
    });
    await refreshDriveUi();
    expect(driveUi.conflictIds).toEqual(['a', 'b']);
    await dismissConflicts();
    expect(driveUi.conflicts).toBe(0);
    expect(loadDriveState().lastConflictIds).toEqual([]);
  });
});
