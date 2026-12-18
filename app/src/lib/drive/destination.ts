// Google Drive as a storage destination (docs/design/storage-architecture.md; security: docs/design/drive-security-review.md).
//
// The working copy of sessions stays in this browser (every screen reads it); Drive holds the synced copy. Recordings
// move: after a verified upload the local copy is removed and the recording is fetched from Drive when played.
// Nothing leaves this device until the person has signed in, and nothing is uploaded or deleted in Drive except as an
// effect of their own actions (a save, Sync now, Move, Delete).
import {
  browserDestination,
  parseBlobId,
  type BlobMeta,
  type DestinationStatus,
  type StorageDestination,
} from '../destinationBase';
import { setRemoteAudio, db, type AudioRecord, type StoredRow } from '../storage';
import { storageSettings } from '../settingsStore.svelte';
import { DriveError, isDriveError } from './errors';
import { hasToken, loadGis, requestToken, revokeToken } from './gis';
import {
  clearDriveState,
  itemKey,
  loadDriveState,
  updateDriveState,
} from './state';
import { driveUi, refreshDriveUi } from './store.svelte';
import {
  deleteEverythingInDrive,
  deleteRemoteRecordings,
  deleteRemoteItem,
  recordingOnlyInDrive,
  enroll,
  enrollAllLocal,
  fetchRemote,
  listRemoteItems,
  runSync,
} from './sync';
import { onGoalChange } from '../goalStore.svelte';
import { ID_RE } from './validate';

const framed = () => {
  try {
    return window.top !== window.self;
  } catch {
    return true;
  }
};

/// Sign in with Google. Call from a click handler. The first sign-in, and the first one after a sign-out, shows the
/// account chooser; later ones reconnect quietly.
export async function signIn(): Promise<void> {
  if (framed())
    throw new DriveError('framed', 'Open Vocalotl in its own tab to sign in.');
  const st = loadDriveState();
  await requestToken(!st.linked || st.signedOut ? 'select_account' : '');
  updateDriveState((s) => {
    s.allowSwitch = s.allowSwitch || s.signedOut;
    s.linked = true;
    s.signedOut = false;
    delete s.lastError;
  });
  await refreshDriveUi();
}

export type SyncOutcome = 'done' | 'needs-sign-in' | 'failed' | 'busy';

let inflight: Promise<unknown> | null = null;
let again = false;

/// Sync now. `interactive`: the call comes from a click, so a missing token may be requested. A sync that is already
/// running finishes first (this one then starts, so changes made before the call are included). Errors are recorded in
/// the state the Settings row shows; this never throws.
export async function syncNow(
  opts: { interactive?: boolean } = {},
): Promise<SyncOutcome> {
  while (inflight) await inflight.catch(() => {});
  const run = syncOnce(opts);
  inflight = run;
  try {
    return await run;
  } finally {
    inflight = null;
    if (again) {
      again = false;
      void autoSync();
    }
  }
}

async function syncOnce(opts: { interactive?: boolean }): Promise<SyncOutcome> {
  driveUi.busy = true;
  try {
    if (!hasToken()) {
      if (!opts.interactive) return 'needs-sign-in';
      await signIn();
    }
    if (!navigator.onLine) throw new DriveError('offline', 'You are offline.');
    await runSync({ allowAudio: storageSettings.keepRecordings });
    return 'done';
  } catch (e) {
    const err = isDriveError(e)
      ? e
      : new DriveError('other', 'Sync stopped. Try again.');
    // a closed popup and an expired token are not failures: the row says "Sign in again"
    if (err.kind === 'offline') {
      await refreshDriveUi();
      return 'failed';
    }
    if (err.kind !== 'auth' && err.kind !== 'popup-closed')
      updateDriveState((s) => {
        s.lastError = { kind: err.kind, message: err.message };
      });
    return err.kind === 'auth' || err.kind === 'popup-closed'
      ? 'needs-sign-in'
      : 'failed';
  } finally {
    driveUi.busy = false;
    await refreshDriveUi();
  }
}

/// After a save or a delete: sync in the background when signed in. A sync already running is followed by one more.
async function autoSync() {
  if (!(hasToken() && navigator.onLine)) return void (await refreshDriveUi());
  if (inflight) {
    again = true;
    return;
  }
  await syncNow();
}

// --- Immediate sync: the app syncs by itself when it opens, when the page is visible again and when the connection
// returns, but only while this page holds a token. Without one (a reload, or the token lapsed) nothing happens until the
// person taps "Tap to sync": a Google pop-up may only open from a tap, and no token or refresh token is stored.
export const LIVE_GAP_MS = 10_000;
let lastLive = 0;
/// One background sync, if signed in here and online. Debounced; never runs beside another sync.
export async function liveSync(
  now = Date.now(),
): Promise<'skipped' | SyncOutcome> {
  const st = loadDriveState();
  if (!st.linked || st.signedOut || !hasToken() || !navigator.onLine) {
    await refreshDriveUi();
    return 'skipped';
  }
  if (inflight) {
    again = true; // the sync running now is followed by one more
    return 'skipped';
  }
  if (now - lastLive < LIVE_GAP_MS) return 'skipped';
  lastLive = now;
  return syncNow();
}
/// Start the triggers (call once, when the app opens). Returns the function that stops them.
export function startLiveSync(): () => void {
  const onVisible = () => {
    if (document.visibilityState === 'visible') void liveSync();
  };
  const onOnline = () => void liveSync();
  document.addEventListener('visibilitychange', onVisible);
  window.addEventListener('online', onOnline);
  void refreshDriveUi().then(() => liveSync());
  return () => {
    document.removeEventListener('visibilitychange', onVisible);
    window.removeEventListener('online', onOnline);
  };
}
/// The "Tap to sync" tap: sign in, then sync.
export const tapSync = () => syncNow({ interactive: true });
export function resetLiveSync() {
  lastLive = 0;
}

/// A conflict notice was read: clear it.
export async function dismissConflicts() {
  updateDriveState((s) => {
    s.lastConflicts = 0;
    s.lastConflictIds = [];
  });
  await refreshDriveUi();
}

/// Sign out of this browser: the token is revoked (Google removes this app's access to the account) and dropped. What
/// is saved in Drive stays; what is waiting stays here.
export async function signOut(): Promise<void> {
  await revokeToken();
  updateDriveState((s) => {
    s.linked = false;
    s.signedOut = true;
  });
  await refreshDriveUi();
}

/// The items Drive holds, for the "View" list.
export const remoteItems = listRemoteItems;
export { fetchRemote, deleteRemoteRecordings };

/// "Delete everything", Drive part: delete every file in the app folder, check it is empty, then revoke access and forget
/// the link. Needs a token (the caller signs in first, from the click). Nothing is revoked if any file stays.
export async function deleteDriveData(): Promise<number> {
  if (!navigator.onLine)
    throw new DriveError('offline', 'You are offline. Google Drive was not touched.');
  if (!hasToken()) throw new DriveError('auth', 'Sign in with Google to continue.');
  const n = await deleteEverythingInDrive();
  await revokeToken();
  clearDriveState();
  await refreshDriveUi();
  return n;
}

/// Move: every item on this device joins the sync (recordings by this explicit choice), then a sync runs.
export async function moveAllToDrive(): Promise<SyncOutcome> {
  await enrollAllLocal();
  await refreshDriveUi();
  return syncNow({ interactive: true });
}
export async function keepHere() {
  updateDriveState((s) => {
    s.moveDeclined = true;
  });
  await refreshDriveUi();
}

/// Delete one item of Drive from the "View" list: only the Drive copy goes; sessions and recordings on this device stay.
export async function deleteItem(kind: 'progress' | 'recording', id: string) {
  if (!navigator.onLine)
    throw new DriveError('offline', 'You are offline. Google Drive was not touched.');
  if (!hasToken()) throw new DriveError('auth', 'Sign in with Google to continue.');
  await deleteRemoteItem(kind, id);
}
export { recordingOnlyInDrive };
function enrollForDelete(kind: BlobMeta['kind'], id: string) {
  // an item that arrived from another device may not be on the list yet: it must be, for its delete to reach Drive
  const st = loadDriveState();
  if (!st.items[itemKey(kind, id)]) enroll(kind, id);
}

// --- playback of a recording that lives only in Drive

const cache = new Map<string, AudioRecord>();
async function loadRemoteAudio(id: string): Promise<AudioRecord | null> {
  const st = loadDriveState();
  if (!st.linked) return null;
  const hit = cache.get(id);
  if (hit) return hit;
  const row = (await (await db()).get('sessions', id)) as StoredRow | undefined;
  if (!row?.audio) return null;
  if (!hasToken())
    throw new DriveError('auth', 'Sign in with Google to play this recording.');
  const bytes = await fetchRemote('recording', id);
  const rec: AudioRecord = {
    id,
    rate: row.audio.rate,
    pcm: new Int16Array(
      bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
    ),
  };
  cache.set(id, rec);
  if (cache.size > 3) cache.delete(cache.keys().next().value as string);
  return rec;
}
setRemoteAudio(loadRemoteAudio);
/// Drop cached recordings (sign-out, reset).
export const clearAudioCache = () => cache.clear();

function checkBlob(blob: string, meta?: BlobMeta) {
  const { kind, id } = parseBlobId(blob);
  if (!ID_RE.test(id)) throw new Error(`Not a valid item id: ${id}`);
  if (meta && (meta.kind !== kind || meta.id !== id))
    throw new Error('The blob id does not match its metadata.');
  return { kind, id };
}

export const driveDestination: StorageDestination = {
  id: 'drive',
  displayName: 'Google Drive',
  kind: 'cloud',
  needsConnection: true,
  status(): DestinationStatus {
    if (!driveUi.linked || !driveUi.signedIn)
      return { state: 'needs-reconnect' };
    if (!driveUi.online) return { state: 'offline' };
    if (driveUi.error && driveUi.error.kind !== 'auth')
      return { state: 'error', message: driveUi.error.message };
    return { state: 'connected' };
  },
  async connect() {
    await signIn();
    await syncNow();
  },
  disconnect: signOut,
  /// Saves here and joins the sync; the upload follows at once when signed in, else when the person signs in.
  async put(blob, bytes, meta) {
    const { kind, id } = checkBlob(blob, meta);
    await browserDestination.put(blob, bytes, meta);
    enroll(kind, id);
    await refreshDriveUi();
    void autoSync();
  },
  async get(blob) {
    const { kind, id } = checkBlob(blob);
    try {
      return await browserDestination.get(blob);
    } catch (e) {
      if (!driveUi.linked) throw e;
    }
    if (!hasToken())
      throw new DriveError('auth', 'Sign in with Google to continue.');
    return fetchRemote(kind, id);
  },
  async delete(blob) {
    const { kind, id } = checkBlob(blob);
    await browserDestination.delete(blob).catch(() => {});
    cache.delete(id);
    enrollForDelete(kind, id);
    await refreshDriveUi();
    void autoSync();
  },
  async list() {
    if (hasToken()) return remoteItems();
    return Object.values(loadDriveState().items)
      .filter((e) => e.kind !== 'goal')
      .map((e) => ({ kind: e.kind as 'progress' | 'recording', id: e.id }));
  },
};

// A changed goal syncs like a saved session: in the background, when signed in.
onGoalChange(() => {
  if (loadDriveState().linked) void autoSync();
});

export { loadGis };
