// The state the Settings rows, the status line and the Drive row read: signed in or not, what is waiting, the last sync.
// Reactive (Svelte runes), refreshed by `refreshDriveUi()` after every save, sync, sign-in and connection change.
import { isFramed } from '../framed';
import { storageSettings } from '../settingsStore.svelte';
import { onAuthChange, hasToken } from './gis';
import { loadDriveState } from './state';
import { itemSynced, pendingParts, unenrolled } from './sync';

export const driveUi = $state({
  /// Signed in at least once, and not signed out since.
  linked: false,
  /// Signed out on purpose (the signed-out card shows what still waits here).
  signedOut: false,
  /// A token is held now (this page); false after a reload until the next click.
  signedIn: false,
  busy: false,
  pending: 0,
  pendingParts: { sessions: 0, recordings: 0 },
  lastSyncAt: null as number | null,
  error: null as { kind: string; message: string } | null,
  online: typeof navigator === 'undefined' ? true : navigator.onLine,
  conflicts: 0,
  conflictIds: [] as string[],
  /// Local items from before Drive was chosen (the Move offer).
  movable: { sessions: 0, recordings: 0 },
  moveDeclined: false,
  /// The page is inside another page: sign-in and deletes are off (no frame-ancestors in a meta policy).
  framed: false,
});

export async function refreshDriveUi() {
  const st = loadDriveState();
  driveUi.linked = st.linked && !st.signedOut;
  driveUi.signedOut = st.signedOut;
  driveUi.signedIn = hasToken();
  driveUi.lastSyncAt = st.lastSyncAt ?? null;
  driveUi.error = st.lastError ?? null;
  driveUi.conflicts = st.lastConflicts;
  driveUi.conflictIds = st.lastConflictIds;
  driveUi.moveDeclined = st.moveDeclined;
  driveUi.online = navigator.onLine;
  driveUi.framed = isFramed();
  try {
    // items wait here also before the first sign-in (Drive chosen, not yet signed in)
    driveUi.pendingParts = await pendingParts(storageSettings.keepRecordings);
    driveUi.pending = driveUi.pendingParts.sessions + driveUi.pendingParts.recordings;
    driveUi.movable = await unenrolled();
  } catch {
    /* storage unavailable */
  }
}

onAuthChange(() => {
  driveUi.signedIn = hasToken();
});
if (typeof addEventListener === 'function') {
  addEventListener('online', () => void refreshDriveUi());
  addEventListener('offline', () => void refreshDriveUi());
}

/// "Tap to sync": signed in before and linked, but this page holds no token (a reload, or it lapsed). A sync needs a tap
/// because the Google pop-up may only open from one.
export const needsTap = () =>
  driveUi.linked && !driveUi.signedIn && !driveUi.framed && driveUi.online;

export type SyncKey = 'ok' | 'pending' | 'failed' | 'reconnect' | 'offline';

const MONTHS = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];
const hm = (d: Date) =>
  `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
export function whenText(ms: number | null, now = new Date()): string {
  if (!ms) return '';
  const d = new Date(ms);
  const same = d.toDateString() === now.toDateString();
  return same ? `today at ${hm(d)}` : `${d.getDate()} ${MONTHS[d.getMonth()]} at ${hm(d)}`;
}

/// The one state the sync row shows (docs/design/mockups/settings-sync.html): title, a line under it, and its tone.
export function syncView(): { key: SyncKey; title: string; detail: string } {
  // the line under "Up to date" is only the time ("today at 07:59"); the longer form is for the failure note
  const when = driveUi.lastSyncAt ? whenText(driveUi.lastSyncAt) : 'Not synced yet';
  const last = driveUi.lastSyncAt ? `Last synced ${when}.` : 'Not synced yet.';
  if (!driveUi.online)
    return {
      key: 'offline',
      title: 'You are offline',
      detail: 'Uploads continue when you are online.',
    };
  if (!driveUi.signedIn)
    return {
      key: 'reconnect',
      title: 'Sign in again to continue',
      // a pop-up that was blocked, or a permission that was refused, says so here
      detail:
        driveUi.error && driveUi.error.kind !== 'auth'
          ? driveUi.error.message
          : 'Google signed you out. Sync is paused.',
    };
  if (driveUi.error && driveUi.error.kind !== 'auth')
    return {
      key: 'failed',
      title: 'Last sync failed',
      detail: `${driveUi.error.message} ${last}`,
    };
  if (driveUi.pending > 0)
    return {
      key: 'pending',
      title: `${driveUi.pending} ${driveUi.pending === 1 ? 'change' : 'changes'} waiting`,
      detail: when,
    };
  return {
    key: 'ok',
    title: 'Up to date',
    detail: when,
  };
}

/// Where one saved take stands in Drive, for the status line on its result: in Drive, waiting to upload, or failed.
export type TakeSync = 'synced' | 'waiting' | 'failed';
export async function takeSync(id: string): Promise<TakeSync> {
  if (await itemSynced(id)) return 'synced';
  const e = driveUi.error;
  return e && e.kind !== 'auth' && driveUi.signedIn && driveUi.online
    ? 'failed'
    : 'waiting';
}
