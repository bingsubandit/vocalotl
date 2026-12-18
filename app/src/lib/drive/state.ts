// What this browser remembers about Google Drive sync. Nothing here is a secret: no token, no account name, no
// address. The key is listed in `reset.ts` ("Delete everything" removes it).
export const DRIVE_STATE_KEY = 'vocalotl-drive';

/// One synced item. `rev` and `hash` describe the last state both sides agreed on: `rev` is the Drive revision
/// (0: never uploaded), `hash` a fingerprint of the local copy at that moment. A difference from the local copy now
/// means "changed here"; a different revision on Drive means "changed there".
export interface Entry {
  kind: 'progress' | 'recording' | 'goal';
  id: string;
  fileId?: string;
  rev: number;
  hash: string;
  /// Chosen on purpose (Move): its recording uploads even if Keep recordings is off now.
  explicit?: boolean;
}

export interface DriveState {
  /// Signed in at least once and not signed out since.
  linked: boolean;
  /// Signed out on purpose: the next sign-in shows the account chooser and may switch account.
  signedOut: boolean;
  /// Set by a sign-in that follows a sign-out: the first sync may adopt a different account.
  allowSwitch: boolean;
  /// Random id of this app folder (written to Drive as `store.json`), to notice a different Google account.
  storeId?: string;
  items: Record<string, Entry>;
  /// "Keep here" was chosen on the move offer.
  moveDeclined: boolean;
  lastSyncAt?: number;
  lastError?: { kind: string; message: string };
  /// Items where both sides changed in the last sync (the Drive copy was kept).
  lastConflicts: number;
  /// Session ids of those items, to name them in the notice.
  lastConflictIds: string[];
}

export const emptyState = (): DriveState => ({
  linked: false,
  signedOut: false,
  allowSwitch: false,
  items: {},
  moveDeclined: false,
  lastConflicts: 0,
  lastConflictIds: [],
});

export const itemKey = (kind: Entry['kind'], id: string) => `${kind}/${id}`;

export function parseState(text: string | null): DriveState {
  const s = emptyState();
  if (!text) return s;
  try {
    const o = JSON.parse(text) as Record<string, unknown>;
    if (typeof o !== 'object' || o === null) return s;
    const b = (k: 'linked' | 'signedOut' | 'allowSwitch' | 'moveDeclined') => {
      if (typeof o[k] === 'boolean') s[k] = o[k] as boolean;
    };
    b('linked');
    b('signedOut');
    b('allowSwitch');
    b('moveDeclined');
    if (typeof o.storeId === 'string') s.storeId = o.storeId;
    if (typeof o.lastSyncAt === 'number') s.lastSyncAt = o.lastSyncAt;
    if (typeof o.lastConflicts === 'number') s.lastConflicts = o.lastConflicts;
    if (Array.isArray(o.lastConflictIds))
      s.lastConflictIds = o.lastConflictIds.filter((x): x is string => typeof x === 'string').slice(0, 50);
    const e = o.lastError as { kind?: unknown; message?: unknown } | undefined;
    if (e && typeof e.kind === 'string' && typeof e.message === 'string')
      s.lastError = { kind: e.kind, message: e.message };
    if (typeof o.items === 'object' && o.items)
      for (const [k, v] of Object.entries(o.items)) {
        const x = v as Partial<Entry>;
        if (
          (x.kind === 'progress' || x.kind === 'recording' || x.kind === 'goal') &&
          typeof x.id === 'string' &&
          typeof x.rev === 'number' &&
          typeof x.hash === 'string'
        )
          s.items[k] = {
            kind: x.kind,
            id: x.id,
            rev: x.rev,
            hash: x.hash,
            ...(typeof x.fileId === 'string' ? { fileId: x.fileId } : {}),
            ...(x.explicit ? { explicit: true } : {}),
          };
      }
  } catch {
    /* damaged: start empty */
  }
  return s;
}

export function loadDriveState(): DriveState {
  try {
    return parseState(localStorage.getItem(DRIVE_STATE_KEY));
  } catch {
    return emptyState();
  }
}

export function saveDriveState(s: DriveState) {
  try {
    localStorage.setItem(DRIVE_STATE_KEY, JSON.stringify(s));
  } catch {
    /* blocked: the state lasts until the page closes only */
  }
}

/// Read, change, write.
export function updateDriveState(f: (s: DriveState) => void): DriveState {
  const s = loadDriveState();
  f(s);
  saveDriveState(s);
  return s;
}

export function clearDriveState() {
  try {
    localStorage.removeItem(DRIVE_STATE_KEY);
  } catch {
    /* blocked */
  }
}

/// A cheap fingerprint of a string (cyrb53), to tell whether a stored row changed. Not a security feature.
export function fingerprint(text: string): string {
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 2654435761);
    h2 = Math.imul(h2 ^ c, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}
