// The storage destination interface (design: docs/design/storage-architecture.md) and "This browser", the destination
// that wraps the IndexedDB stores (`sessions`, `audio`). Kept apart from the registry so that a cloud destination can
// build on the local stores without a circular import.
import { STORE_RATE } from './pcm';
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
export function parseBlobId(b: string): { kind: BlobMeta['kind']; id: string } {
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

