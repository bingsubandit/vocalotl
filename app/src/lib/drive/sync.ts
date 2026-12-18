// The sync engine: this browser's rows (IndexedDB) against the app folder in Google Drive.
//
// Model (docs/design/storage-architecture.md rules 1-4, docs/design/drive-security-review.md section 3.9):
//   - Items are sessions ("progress") and recordings. Each has a stable id; each Drive file carries a revision.
//   - The list of what is synced (`state.ts`) records, per item, the revision and a fingerprint of the local copy at the
//     last sync. Comparing both sides to that record tells what changed where: no change log has to be kept.
//   - A delete is a tombstone on Drive (the file is replaced by a tiny "deleted" marker with a higher revision), so other
//     devices learn of it. Data that is merely missing on Drive is never deleted here: it is uploaded again.
//   - Conflicts (both sides changed): the Drive copy is kept; a change made here is dropped, except that an edit is never
//     lost to a delete, and a delete here never removes an item that changed on Drive.
//   - Every upload is read back and compared before the local recording is released.
//   - Recordings upload only when allowed (Keep recordings on, or chosen by Move); after a verified upload the local
//     copy is removed, the recording lives in Drive and is fetched when played.
import {
  db,
  deleteSession,
  isRecordingOnly,
  type StoredRow,
} from '../storage';
import * as api from './api';
import { DriveError } from './errors';
import { hasToken } from './gis';
import {
  fingerprint,
  itemKey,
  loadDriveState,
  updateDriveState,
  type Entry,
} from './state';
import { checkRecordingBytes, parseRow } from './validate';
import { loadGoal, parseGoal, saveGoal, type Goal } from '../goal';
import { reloadGoal } from '../goalStore.svelte';

export interface SyncSummary {
  pushed: number;
  pulled: number;
  removed: number;
  conflicts: number;
  /** Session ids of the conflicts (progress items only). */
  conflictIds: string[];
  skipped: number;
}

export type Action =
  | 'none'
  | 'push'
  | 'push-delete'
  | 'pull'
  | 'pull-delete'
  | 'drop';

export interface Decision {
  action: Action;
  conflict: boolean;
}

/// What to do with one item, from the local copy `L` (null: absent), the Drive file `R` (null: absent) and the last agreed
/// state `B` (null: never synced). Pure, so the rules are tested one by one.
export function decide(
  L: { hash: string } | null,
  R: { rev: number; deleted: boolean } | null,
  B: { rev: number; hash: string } | null,
): Decision {
  const lChanged = L ? !B || B.hash !== L.hash : false;
  const rChanged = R ? !B || R.rev !== B.rev : false;
  if (L && R && !R.deleted) {
    if (!lChanged && !rChanged) return { action: 'none', conflict: false };
    if (lChanged && !rChanged) return { action: 'push', conflict: false };
    if (!lChanged) return { action: 'pull', conflict: false };
    return { action: 'pull', conflict: true };
  }
  if (L && R) {
    // Drive holds a delete marker
    if (lChanged) return { action: 'push', conflict: !!B && B.rev > 0 };
    return { action: rChanged ? 'pull-delete' : 'push', conflict: false };
  }
  if (L) return { action: 'push', conflict: false }; // not on Drive (new, or wiped there): upload
  if (R && !R.deleted) {
    if (!B) return { action: 'pull', conflict: false };
    // deleted here: remove it there, unless it changed there since
    return rChanged
      ? { action: 'pull', conflict: true }
      : { action: 'push-delete', conflict: false };
  }
  return { action: 'drop', conflict: false }; // gone on both sides
}

const enc = new TextEncoder();

// The list of synced items can change under a running sync (a save enrols a new item): every change reads the list
// fresh and touches only its own item.
const setEntry = (key: string, e: Entry) =>
  void updateDriveState((s) => {
    s.items[key] = e;
  });
const dropEntry = (key: string) =>
  void updateDriveState((s) => {
    delete s.items[key];
  });

async function getRow(id: string): Promise<StoredRow | undefined> {
  return (await db()).get('sessions', id);
}
async function writeRow(row: StoredRow) {
  const d = await db();
  const tx = d.transaction(['sessions', 'audio'], 'readwrite');
  await Promise.all([
    tx.objectStore('sessions').put(row),
    // a row that no longer has a recording must not keep an old one
    row.audio ? Promise.resolve() : tx.objectStore('audio').delete(row.id),
    tx.done,
  ]);
}
const rowText = (r: StoredRow) => JSON.stringify(r);
const hasRecording = (r: StoredRow | undefined) => !!r?.audio;

let running: Promise<SyncSummary> | null = null;

/// Run one sync (one at a time here, and one at a time across tabs where the browser has Web Locks).
export function runSync(opts: { allowAudio: boolean }): Promise<SyncSummary> {
  if (running) return running;
  const go = () => doSync(opts);
  const locks = (navigator as { locks?: LockManager }).locks;
  running = (locks ? locks.request('vocalotl-drive-sync', go) : go()).finally(
    () => {
      running = null;
    },
  );
  return running;
}

async function doSync(opts: { allowAudio: boolean }): Promise<SyncSummary> {
  if (!hasToken())
    throw new DriveError('auth', 'Sign in with Google to continue.');
  const sum: SyncSummary = {
    pushed: 0,
    pulled: 0,
    removed: 0,
    conflicts: 0,
    conflictIds: [],
    skipped: 0,
  };
  const remote = await api.listAll();
  const byKey = new Map(remote.map((r) => [`${r.kind}/${r.id}`, r]));
  const st = loadDriveState(); // the state as the sync starts; entries are read from it, changes go through setEntry
  let storeId = st.storeId;

  // --- which Google account: a random store id, written to Drive once (no email, no extra scope)
  const store = remote.find((r) => r.kind === 'store' && r.storeId);
  if (store) {
    if (!storeId) storeId = store.storeId;
    else if (storeId !== store.storeId) {
      if (!st.allowSwitch)
        throw new DriveError(
          'account',
          'This is a different Google account from the one used before. Nothing was uploaded. Sign out, then sign in with the account you want.',
        );
      storeId = store.storeId; // the person signed out and chose another account on purpose
      updateDriveState((s) => {
        for (const e of Object.values(s.items)) {
          e.rev = 0;
          e.hash = '';
          delete e.fileId;
        }
      });
      for (const e of Object.values(st.items)) {
        e.rev = 0;
        e.hash = '';
        delete e.fileId;
      }
    }
  } else {
    storeId ??= crypto.randomUUID().replaceAll('-', '');
    const fileId = await api.generateId();
    await api.upload(
      fileId,
      { kind: 'store', id: 'store', rev: 1, storeId },
      enc.encode('{"v":1}'),
      true,
    );
  }
  updateDriveState((s) => {
    s.storeId = storeId;
    s.allowSwitch = false;
  });

  // --- sessions
  const ids = new Set<string>();
  for (const e of Object.values(st.items))
    if (e.kind === 'progress') ids.add(e.id);
  for (const r of remote) if (r.kind === 'progress') ids.add(r.id);
  for (const id of ids) {
    const key = itemKey('progress', id);
    const B = st.items[key] ?? null;
    const R = byKey.get(key) ?? null;
    const row = await getRow(id);
    if (R?.deleted && R.keep && (!B || B.rev > 0)) {
      // the Drive copy was deleted on purpose (the View list): the local copy stays and stops syncing
      if (B) dropEntry(key);
      continue;
    }
    const hash = row ? fingerprint(rowText(row)) : '';
    const d = decide(row ? { hash } : null, R, B);
    if (d.conflict) {
      sum.conflicts++;
      sum.conflictIds.push(id);
    }
    try {
      if (d.action === 'drop' || (d.action === 'none' && !B && !row)) {
        dropEntry(key);
      } else if (d.action === 'push' && row) {
        const rev = await put(
          key,
          'progress',
          id,
          enc.encode(rowText(row)),
          R,
          B,
        );
        setEntry(key, {
          ...(B ?? { kind: 'progress', id }),
          kind: 'progress',
          id,
          fileId: loadDriveState().items[key]?.fileId,
          rev,
          hash,
        });
        sum.pushed++;
      } else if (d.action === 'push-delete' && R) {
        await api.upload(
          R.fileId,
          { kind: 'progress', id, rev: R.rev + 1, deleted: true },
          api.TOMBSTONE,
          false,
        );
        dropEntry(key);
        sum.removed++;
      } else if (d.action === 'pull' && R) {
        const fresh = parseRow(await api.download(R.fileId), id);
        await writeRow(fresh);
        const back = await getRow(id);
        setEntry(key, {
          kind: 'progress',
          id,
          fileId: R.fileId,
          rev: R.rev,
          hash: fingerprint(rowText(back ?? fresh)),
        });
        sum.pulled++;
      } else if (d.action === 'pull-delete') {
        await deleteSession(id);
        dropEntry(key);
        sum.removed++;
      } else if (d.action === 'none' && B && row) {
        /* in step */
      }
    } catch (e) {
      if (!(e instanceof Error) || e instanceof DriveError) throw e;
      sum.skipped++; // a damaged item from Drive: left alone, the rest goes on
    }
  }

  // --- the goal
  await syncGoal(byKey, st, sum);

  // --- recordings (re-read: sessions above may have been pulled, and new items enrolled)
  const recs = Object.values(loadDriveState().items).filter(
    (e) => e.kind === 'recording',
  );
  for (const e of recs) {
    const key = itemKey('recording', e.id);
    const row = await getRow(e.id);
    const R = byKey.get(key) ?? null;
    if (R?.deleted && R.keep && e.rev > 0) {
      // deleted in Drive on purpose: a local recording stays and stops syncing; one that lived only in Drive is gone
      dropEntry(key);
      await forgetDriveOnlyRecording(e.id);
      continue;
    }
    if (!hasRecording(row)) {
      // the recording (or its session) was deleted here
      if (R && !R.deleted && e.rev > 0)
        await api.upload(
          R.fileId,
          { kind: 'recording', id: e.id, rev: R.rev + 1, deleted: true },
          api.TOMBSTONE,
          false,
        );
      dropEntry(key);
      continue;
    }
    const d = await db();
    const blob = await d.get('audio', e.id);
    if (!blob) continue; // already in Drive: fetched when played
    if (!(opts.allowAudio || e.explicit)) continue; // not allowed to upload it
    const bytes = new Uint8Array(
      blob.pcm.buffer.slice(
        blob.pcm.byteOffset,
        blob.pcm.byteOffset + blob.pcm.byteLength,
      ),
    );
    const rev = await put(
      key,
      'recording',
      e.id,
      bytes,
      R && !R.deleted ? R : null,
      e,
    );
    setEntry(key, { ...e, fileId: loadDriveState().items[key]?.fileId, rev });
    await d.delete('audio', e.id); // verified in Drive: the one copy is there
    sum.pushed++;
  }

  // a recording deleted in Drive on purpose that this device never fetched: its session no longer points at it
  for (const r of remote)
    if (r.kind === 'recording' && r.deleted && r.keep)
      await forgetDriveOnlyRecording(r.id);

  updateDriveState((s) => {
    s.lastSyncAt = Date.now();
    s.lastConflicts = sum.conflicts;
    s.lastConflictIds = sum.conflictIds.slice(0, 50);
    delete s.lastError;
  });
  return sum;
}

const GOAL_ITEM = itemKey('goal', 'goal');
const goalText = (g: Goal) => JSON.stringify(g);

/// The goal is one more item, id `goal`, moved by the same rules as a session (`decide`). Where both sides changed, the
/// newer goal (`updatedAt`) wins instead of always the Drive copy: it is one small object a person edits on purpose.
async function syncGoal(
  byKey: Map<string, api.RemoteFile>,
  st: ReturnType<typeof loadDriveState>,
  sum: SyncSummary,
) {
  const B = st.items[GOAL_ITEM] ?? null;
  const R = byKey.get(GOAL_ITEM) ?? null;
  const g = loadGoal();
  const hash = g ? fingerprint(goalText(g)) : '';
  let d = decide(g ? { hash } : null, R, B);
  let remote: Goal | null = null;
  const readRemote = async () => {
    if (!R) return null;
    try {
      remote = parseGoal(JSON.parse(new TextDecoder().decode(await api.download(R.fileId))));
    } catch {
      remote = null;
    }
    return remote;
  };
  try {
    if (d.action === 'pull' && d.conflict && g && R && !R.deleted) {
      const r = await readRemote();
      if (r && g.updatedAt > r.updatedAt) d = { action: 'push', conflict: true };
      else if (!r) d = { action: 'push', conflict: true }; // the Drive copy is unreadable: the one here is the one
    }
    if (d.conflict) sum.conflicts++;
    if (d.action === 'drop' || (d.action === 'none' && !B && !g)) {
      dropEntry(GOAL_ITEM);
    } else if (d.action === 'push' && g) {
      const rev = await put(GOAL_ITEM, 'goal', 'goal', enc.encode(goalText(g)), R, B);
      setEntry(GOAL_ITEM, {
        ...(B ?? { kind: 'goal', id: 'goal' }),
        kind: 'goal',
        id: 'goal',
        fileId: loadDriveState().items[GOAL_ITEM]?.fileId,
        rev,
        hash,
      });
      sum.pushed++;
    } else if (d.action === 'push-delete' && R) {
      await api.upload(R.fileId, { kind: 'goal', id: 'goal', rev: R.rev + 1, deleted: true }, api.TOMBSTONE, false);
      dropEntry(GOAL_ITEM);
      sum.removed++;
    } else if (d.action === 'pull' && R) {
      const fresh = remote ?? (await readRemote());
      if (!fresh) {
        sum.skipped++; // a damaged goal in Drive: left alone
        return;
      }
      saveGoal(fresh);
      reloadGoal();
      const back = loadGoal();
      setEntry(GOAL_ITEM, {
        kind: 'goal',
        id: 'goal',
        fileId: R.fileId,
        rev: R.rev,
        hash: fingerprint(goalText(back ?? fresh)),
      });
      sum.pulled++;
    } else if (d.action === 'pull-delete') {
      saveGoal(null);
      reloadGoal();
      dropEntry(GOAL_ITEM);
      sum.removed++;
    }
  } catch (e) {
    if (!(e instanceof Error) || e instanceof DriveError) throw e;
    sum.skipped++;
  }
}

/// 1 when the goal waits to go to Drive (changed, removed, or never uploaded), else 0. No network.
function goalPending(): number {
  const e = loadDriveState().items[GOAL_ITEM];
  const g = loadGoal();
  if (g) return !e || e.rev === 0 || e.hash !== fingerprint(goalText(g)) ? 1 : 0;
  return e && e.rev > 0 ? 1 : 0;
}

/// Upload `bytes` as the next revision, read them back and compare. Returns the new revision.
async function put(
  key: string,
  kind: 'progress' | 'recording' | 'goal',
  id: string,
  bytes: Uint8Array,
  R: api.RemoteFile | null,
  B: Entry | null,
): Promise<number> {
  const lost = !R && !!B && B.rev > 0; // it was on Drive and is gone: a new file id
  let fileId = R?.fileId ?? (lost ? undefined : B?.fileId);
  const rev = (R?.rev ?? B?.rev ?? 0) + 1;
  for (let attempt = 0; attempt < 2; attempt++) {
    fileId ??= await api.generateId();
    // remember the id first: a retry after a timeout reuses it and cannot make a duplicate
    setEntry(key, {
      ...(B ?? { kind, id, rev: 0, hash: '' }),
      kind,
      id,
      fileId,
    });
    const created = !R;
    try {
      await api.upload(fileId, { kind, id, rev }, bytes, created);
    } catch (e) {
      if (!(e instanceof DriveError && e.kind === 'exists' && created)) throw e;
      // the first try got through (a timeout hid the answer): replace it
      await api.upload(fileId, { kind, id, rev }, bytes, false);
    }
    if (api.sameBytes(await api.download(fileId), bytes)) return rev;
    if (created) {
      await api.remove(fileId).catch(() => {});
      fileId = undefined; // a fresh file next time
    }
  }
  throw new DriveError(
    'mismatch',
    'A copy in Google Drive did not match. Nothing was lost; try again.',
  );
}

// ---------------------------------------------------------------------------------------------------------------
// What is waiting, without the network.

export async function pendingParts(
  allowAudio: boolean,
): Promise<{ sessions: number; recordings: number }> {
  const st = loadDriveState();
  const d = await db();
  const n = { sessions: 0, recordings: 0 };
  for (const e of Object.values(st.items)) {
    if (e.kind === 'goal') continue; // counted below
    const row = (await d.get('sessions', e.id)) as StoredRow | undefined;
    if (e.kind === 'progress') {
      if (row) {
        if (e.rev === 0 || e.hash !== fingerprint(rowText(row))) n.sessions++;
      } else if (e.rev > 0) n.sessions++;
    } else if (!hasRecording(row)) {
      if (e.rev > 0) n.recordings++;
    } else if (await d.get('audio', e.id)) {
      if (allowAudio || e.explicit) n.recordings++;
    }
  }
  n.sessions += goalPending(); // the goal waits like one more progress item
  return n;
}

export async function pendingCount(allowAudio: boolean): Promise<number> {
  const p = await pendingParts(allowAudio);
  return p.sessions + p.recordings;
}

/// Is this item (a session id) fully in Drive? Used by the status line on the result: 'synced' | 'waiting'.
export async function itemSynced(id: string): Promise<boolean> {
  const st = loadDriveState();
  const p = st.items[itemKey('progress', id)];
  if (!p || p.rev === 0) return false;
  const row = await getRow(id);
  if (row && p.hash !== fingerprint(rowText(row))) return false;
  const r = st.items[itemKey('recording', id)];
  if (r && row?.audio && (await (await db()).get('audio', id))) return false;
  return true;
}

// ---------------------------------------------------------------------------------------------------------------
// Joining the sync, and reading what is in Drive.

/// Put an item on the list of what syncs. A new item (rev 0) uploads at the next sync.
export function enroll(
  kind: 'progress' | 'recording',
  id: string,
  explicit = false,
) {
  const key = itemKey(kind, id);
  updateDriveState((st) => {
    const old = st.items[key];
    st.items[key] = old
      ? { ...old, ...(explicit ? { explicit: true } : {}) }
      : { kind, id, rev: 0, hash: '', ...(explicit ? { explicit: true } : {}) };
  });
}

/// Local rows that are not on the sync list (data from before Drive was chosen).
export async function unenrolled(): Promise<{ sessions: number; recordings: number }> {
  const st = loadDriveState();
  const d = await db();
  let sessions = 0;
  let recordings = 0;
  for (const r of (await d.getAll('sessions')) as StoredRow[]) {
    if (!st.items[itemKey('progress', r.id)])
      if (isRecordingOnly(r)) {
        // a recording kept alone counts as a recording
        if (await d.get('audio', r.id)) recordings++;
      } else {
        sessions++;
        if (r.audio && (await d.get('audio', r.id))) recordings++;
      }
  }
  return { sessions, recordings };
}

/// Move: every local item joins the sync, recordings by explicit choice.
export async function enrollAllLocal() {
  const d = await db();
  const add: Entry[] = [];
  for (const r of (await d.getAll('sessions')) as StoredRow[]) {
    add.push({ kind: 'progress', id: r.id, rev: 0, hash: '' });
    if (r.audio && (await d.get('audio', r.id)))
      add.push({ kind: 'recording', id: r.id, rev: 0, hash: '', explicit: true });
  }
  updateDriveState((st) => {
    for (const e of add) {
      const k = itemKey(e.kind, e.id);
      if (!st.items[k]) st.items[k] = e;
      else if (e.explicit) st.items[k].explicit = true; // chosen on purpose now
    }
  });
}

export interface RemoteItem {
  kind: 'progress' | 'recording';
  id: string;
  bytes: number;
}

/// What Drive holds now (delete markers and the store file left out).
export async function listRemoteItems(): Promise<RemoteItem[]> {
  return (await api.listAll())
    .filter((r) => r.kind !== 'store' && r.kind !== 'goal' && !r.deleted)
    .map((r) => ({
      kind: r.kind as 'progress' | 'recording',
      id: r.id,
      bytes: r.size,
    }));
}

/// Whether the recording of a session exists only in Drive (moved there; no audio blob on this device).
export async function recordingOnlyInDrive(id: string): Promise<boolean> {
  const d = await db();
  const row = (await d.get('sessions', id)) as StoredRow | undefined;
  if (!row?.audio) return false;
  return (await d.getKey('audio', id)) === undefined;
}

/// A recording that lived only in Drive is gone: its session loses the pointer to it (the results stay).
async function forgetDriveOnlyRecording(id: string) {
  const d = await db();
  const row = (await d.get('sessions', id)) as StoredRow | undefined;
  if (row?.audio && (await d.getKey('audio', id)) === undefined) {
    if (isRecordingOnly(row)) await d.delete('sessions', id);
    else await d.put('sessions', { ...row, audio: undefined });
  }
}

/// Delete one item from Drive only: the Drive file becomes a "keep" delete marker, so other devices keep their local copy
/// and stop syncing it instead of uploading it again. Local sessions and local audio are never touched here. The one
/// local change: a recording that lived only in Drive is gone for good, so its session loses the pointer to it.
export async function deleteRemoteItem(
  kind: 'progress' | 'recording',
  id: string,
): Promise<void> {
  const f = (await api.listAll()).find((r) => r.kind === kind && r.id === id);
  if (f && !f.deleted)
    await api.upload(
      f.fileId,
      { kind, id, rev: f.rev + 1, deleted: true, keep: true },
      api.TOMBSTONE,
      false,
    );
  dropEntry(itemKey(kind, id));
  if (kind === 'recording') await forgetDriveOnlyRecording(id);
}

/// The bytes of one item in Drive.
export async function fetchRemote(
  kind: 'progress' | 'recording',
  id: string,
): Promise<Uint8Array> {
  const f = (await api.listAll()).find((r) => r.kind === kind && r.id === id);
  if (!f || f.deleted) throw new DriveError('notfound', 'Not found in Google Drive.');
  const bytes = await api.download(f.fileId);
  if (kind === 'recording') checkRecordingBytes(bytes);
  else parseRow(bytes, id);
  return bytes;
}

/// Delete every recording in Drive (their sessions stay, without a recording). Returns how many.
export async function deleteRemoteRecordings(): Promise<number> {
  const remote = (await api.listAll()).filter(
    (r) => r.kind === 'recording' && !r.deleted,
  );
  const d = await db();
  for (const r of remote) {
    await api.upload(
      r.fileId,
      { kind: 'recording', id: r.id, rev: r.rev + 1, deleted: true },
      api.TOMBSTONE,
      false,
    );
    dropEntry(itemKey('recording', r.id));
    const row = (await d.get('sessions', r.id)) as StoredRow | undefined;
    if (row?.audio) {
      const tx = d.transaction(['sessions', 'audio'], 'readwrite');
      if (isRecordingOnly(row)) await tx.objectStore('sessions').delete(r.id);
      else await tx.objectStore('sessions').put({ ...row, audio: undefined });
      await tx.objectStore('audio').delete(r.id);
      await tx.done;
    }
  }
  return remote.length;
}

/// Delete every file in the app folder (ours or not), check it is empty, and return how many were deleted. Throws with the
/// count left when something failed, so the caller does not revoke access too early.
export async function deleteEverythingInDrive(): Promise<number> {
  let n = 0;
  let failed = 0;
  for (const id of await api.listIds()) {
    try {
      await api.remove(id);
      n++;
    } catch (e) {
      if (e instanceof DriveError && (e.kind === 'auth' || e.kind === 'offline'))
        throw e;
      failed++;
    }
  }
  const left = await api.countAll();
  if (failed || left)
    throw new DriveError('other', `Some files were not deleted (${left} left).`);
  return n;
}
