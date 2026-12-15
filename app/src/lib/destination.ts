// Storage destinations (design: docs/design/storage-architecture.md). The app talks to the interface; "This browser" is
// the one implementation in this step and wraps the existing IndexedDB stores (`sessions`, `audio`).
import { FEATURES } from './features';
import { STORE_RATE } from './pcm';
import { savePlan, type StorageSettings } from './storageSettings';
import {
  db,
  deleteAudio,
  deleteSession,
  loadAudio,
  requestPersistence,
  saveSession,
  type RecordingOnlyRow,
  type Session,
} from './storage';

export type Kind = 'none' | 'local' | 'cloud';
export type DestinationStatus =
  | { state: 'connected' }
  | { state: 'needs-reconnect' }
  | { state: 'offline' }
  | { state: 'error'; message: string };

/// What a stored blob is. `progress` bytes are the session as UTF-8 JSON; `recording` bytes are 16 kHz mono Int16 PCM
/// (little endian, `pcm.ts`). `id` is the session id in both cases.
export interface BlobMeta {
  kind: 'recording' | 'progress';
  id: string;
  bytes?: number;
}

export interface StorageDestination {
  id: string;
  displayName: string;
  kind: Kind;
  needsConnection: boolean;
  status(): DestinationStatus;
  connect(): Promise<void>;
  disconnect(): Promise<void>;
  put(blobId: string, bytes: Uint8Array, meta: BlobMeta): Promise<void>;
  get(blobId: string): Promise<Uint8Array>;
  delete(blobId: string): Promise<void>;
  list(): Promise<BlobMeta[]>;
  usage?(): Promise<{ usedBytes: number; quotaBytes?: number }>;
}

export const blobId = (kind: BlobMeta['kind'], id: string) => `${kind}/${id}`;
function parseBlobId(b: string): { kind: BlobMeta['kind']; id: string } {
  const i = b.indexOf('/');
  const kind = b.slice(0, i);
  if (kind !== 'recording' && kind !== 'progress')
    throw new Error(`Unknown blob id: ${b}`);
  return { kind, id: b.slice(i + 1) };
}

const enc = new TextEncoder();
const dec = new TextDecoder();

/// This browser: IndexedDB on this device. A recording is a row of the `audio` store, progress a row of `sessions`.
export const browserDestination: StorageDestination = {
  id: 'browser',
  displayName: 'This browser',
  kind: 'local',
  needsConnection: false,
  status: () => ({ state: 'connected' }),
  connect: async () => {},
  disconnect: async () => {},
  async put(blob, bytes, meta) {
    const { kind, id } = parseBlobId(blob);
    if (kind !== meta.kind || id !== meta.id)
      throw new Error('The blob id does not match its metadata.');
    if (kind === 'progress') {
      await saveSession(
        JSON.parse(dec.decode(bytes)) as Session | RecordingOnlyRow,
      );
      return;
    }
    const pcm = new Int16Array(
      bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
    );
    await (await db()).put('audio', { id, rate: STORE_RATE, pcm });
    void requestPersistence();
  },
  async get(blob) {
    const { kind, id } = parseBlobId(blob);
    if (kind === 'progress') {
      const s = await (await db()).get('sessions', id);
      if (!s) throw new Error(`Not found: ${blob}`);
      return enc.encode(JSON.stringify(s));
    }
    const a = await loadAudio(id);
    if (!a) throw new Error(`Not found: ${blob}`);
    return new Uint8Array(a.pcm.buffer, a.pcm.byteOffset, a.pcm.byteLength);
  },
  async delete(blob) {
    const { kind, id } = parseBlobId(blob);
    if (kind === 'progress') await deleteSession(id);
    else await deleteAudio(id);
  },
  async list() {
    const d = await db();
    const out: BlobMeta[] = [];
    for (const k of await d.getAllKeys('sessions'))
      out.push({ kind: 'progress', id: k });
    for (const a of await d.getAll('audio'))
      out.push({ kind: 'recording', id: a.id, bytes: a.pcm.byteLength });
    return out;
  },
  async usage() {
    const e = await navigator.storage?.estimate?.();
    return { usedBytes: e?.usage ?? 0, quotaBytes: e?.quota };
  },
};

/// Google Drive as a placeholder row, registered only when `FEATURES.cloudStorage` is on. It cannot sign in yet.
const driveRow: StorageDestination = {
  id: 'drive',
  displayName: 'Google Drive',
  kind: 'cloud',
  needsConnection: true,
  status: () => ({ state: 'needs-reconnect' }),
  connect: () => Promise.reject(new Error('Not available yet.')),
  disconnect: async () => {},
  put: () => Promise.reject(new Error('Not available yet.')),
  get: () => Promise.reject(new Error('Not available yet.')),
  delete: () => Promise.reject(new Error('Not available yet.')),
  list: async () => [],
};

/// Every destination the build offers, in the order the UI lists them (This browser first, then cloud storage).
export function registeredDestinations(): StorageDestination[] {
  return FEATURES.cloudStorage
    ? [browserDestination, driveRow]
    : [browserDestination];
}

/// The active destination. An id this build does not know (a setting from a newer build) keeps data in this browser.
export function activeDestination(
  settings: Pick<StorageSettings, 'destinationId'>,
): StorageDestination {
  return (
    registeredDestinations().find((d) => d.id === settings.destinationId) ??
    browserDestination
  );
}

export interface TakeOutcome {
  /// The session is stored.
  progressSaved: boolean;
  /// The recording is stored.
  recordingSaved: boolean;
  /// The recording is stored without results: a minimal row stands for it (`RecordingOnlyRow`).
  recordingOnly: boolean;
  /// The recording was meant to be stored but the destination refused it (for example no space).
  recordingFailed: boolean;
}

/// Store a finished take as the settings say: the recording only if `keepRecordings`, the result only if `keepProgress`.
/// Anything not stored is not written anywhere (it stays in memory with the caller). A recording kept without progress
/// is stored on its own, without a session row. Throws when the result is meant to be stored and cannot be.
export async function saveTake(
  settings: Pick<
    StorageSettings,
    'keepRecordings' | 'keepProgress' | 'destinationId'
  >,
  session: Session,
  pcm: Int16Array | null,
  dest: StorageDestination = activeDestination(settings),
): Promise<TakeOutcome> {
  const plan = savePlan(settings);
  const out: TakeOutcome = {
    progressSaved: false,
    recordingSaved: false,
    recordingOnly: false,
    recordingFailed: false,
  };
  if (plan.recording && pcm) {
    try {
      await dest.put(
        blobId('recording', session.id),
        new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength),
        { kind: 'recording', id: session.id, bytes: pcm.byteLength },
      );
      out.recordingSaved = true;
    } catch {
      out.recordingFailed = true; // quota or a blocked store: the numbers can still be kept
    }
  }
  if (!plan.progress && out.recordingSaved) {
    // a recording kept without results: a minimal row, so it can be listed and deleted
    const row: RecordingOnlyRow = {
      id: session.id,
      createdAt: session.createdAt,
      source: session.source,
      fileName: session.fileName,
      device: session.device,
      appVersion: session.appVersion,
      recordingOnly: true,
      durationS: pcm!.length / STORE_RATE,
      audio: { rate: STORE_RATE, samples: pcm!.length, bytes: pcm!.byteLength },
    };
    try {
      await dest.put(
        blobId('progress', session.id),
        enc.encode(JSON.stringify(row)),
        { kind: 'progress', id: session.id },
      );
      out.recordingOnly = true;
    } catch (e) {
      await dest.delete(blobId('recording', session.id)).catch(() => {});
      out.recordingSaved = false;
      throw e;
    }
  }
  if (plan.progress) {
    const s: Session = out.recordingSaved
      ? {
          ...session,
          audio: {
            rate: STORE_RATE,
            samples: pcm!.length,
            bytes: pcm!.byteLength,
          },
        }
      : { ...session, audio: undefined };
    try {
      await dest.put(
        blobId('progress', session.id),
        enc.encode(JSON.stringify(s)),
        { kind: 'progress', id: session.id },
      );
      out.progressSaved = true;
    } catch (e) {
      if (out.recordingSaved)
        await dest.delete(blobId('recording', session.id)).catch(() => {});
      throw e;
    }
  }
  return out;
}

/// How a destination is named in a sentence: "this browser", or the provider's name ("Google Drive").
export const placeName = (
  d: Pick<StorageDestination, 'kind' | 'displayName'>,
) => (d.kind === 'local' ? d.displayName.toLowerCase() : d.displayName);
