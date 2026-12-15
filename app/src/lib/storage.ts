// Local storage of sessions in IndexedDB, with JSON export and import. Everything stays on this device.
import { openDB, type DBSchema, type IDBPDatabase } from 'idb';
import type { AnalysisResult } from './analysis';
import type { CheckReport } from './dsp';
import { fromBase64, STORE_RATE, toBase64 } from './pcm';

export const EXPORT_FORMAT = 'vocalotl-sessions/1';

export interface Session {
  id: string;
  createdAt: string;
  source: 'microphone' | 'file';
  fileName?: string;
  device: {
    userAgent: string;
    label?: string;
    settings?: Record<string, unknown>;
    sampleRate: number;
  };
  /// Check at the start of the session (microphone only).
  sessionCheck?: CheckReport;
  result: AnalysisResult;
  appVersion: string;
  /// Measurement method that produced `result` (`method.ts`); absent in sessions saved before versioning: 1.
  methodVersion?: number;
  /// Criterion the scale came from (`formants.criterion`): "fuse", or "m0avg" when method 2 fell back to it. Absent: unknown.
  scaleCriterion?: string;
  /// Present when the recording is stored on this device (object store `audio`, same id).
  audio?: { rate: number; samples: number; bytes: number };
}

/// A recording kept without its results (Keep recordings on, Keep progress off): a minimal row in the `sessions`
/// store so the recording can be listed and deleted. It has no measurements; `listSessions` leaves it out, so no
/// list, chart or export ever meets a session without a result. `listRecordingOnly` lists these rows.
export interface RecordingOnlyRow {
  id: string;
  createdAt: string;
  source: 'microphone' | 'file';
  fileName?: string;
  device: Session['device'];
  appVersion: string;
  recordingOnly: true;
  durationS: number;
  audio: { rate: number; samples: number; bytes: number };
}
export type StoredRow = Session | RecordingOnlyRow;
export const isRecordingOnly = (r: StoredRow): r is RecordingOnlyRow =>
  'recordingOnly' in r && r.recordingOnly === true;

/// The stored recording: mono 16 kHz Int16 (`pcm.ts`).
export interface AudioRecord {
  id: string;
  rate: number;
  pcm: Int16Array;
}

interface Schema extends DBSchema {
  sessions: { key: string; value: StoredRow; indexes: { 'by-date': string } };
  audio: { key: string; value: AudioRecord };
}

let dbp: Promise<IDBPDatabase<Schema>> | null = null;
export function db(name = 'vocalotl') {
  // Version 1: sessions. Version 2: the `audio` store; existing sessions load unchanged (no audio, method version 1).
  dbp ??= openDB<Schema>(name, 2, {
    upgrade(d, oldVersion) {
      if (oldVersion < 1)
        d.createObjectStore('sessions', { keyPath: 'id' }).createIndex(
          'by-date',
          'createdAt',
        );
      if (oldVersion < 2) d.createObjectStore('audio', { keyPath: 'id' });
    },
  });
  return dbp;
}
/// Test hook: forget the opened connection.
export function resetDb() {
  dbp = null;
}

export async function saveSession(s: StoredRow) {
  await (await db()).put('sessions', s);
}
async function allRows(): Promise<StoredRow[]> {
  return (await (await db()).getAllFromIndex('sessions', 'by-date')).reverse();
}
/// Every measured session, newest first (recordings kept without results are not sessions: `listRecordingOnly`).
export async function listSessions(): Promise<Session[]> {
  return (await allRows()).filter((r): r is Session => !isRecordingOnly(r));
}
export async function listRecordingOnly(): Promise<RecordingOnlyRow[]> {
  return (await allRows()).filter(isRecordingOnly);
}

/// The recording of the take on screen when it is not stored (Keep recordings off, or Delete just pressed): memory only,
/// gone when the page closes. `loadAudio` looks here first, so the player works the same.
export const memoryAudio = new Map<string, AudioRecord>();
export async function deleteSession(id: string) {
  const d = await db();
  const tx = d.transaction(['sessions', 'audio'], 'readwrite');
  await Promise.all([
    tx.objectStore('sessions').delete(id),
    tx.objectStore('audio').delete(id),
    tx.done,
  ]);
}

/// Save a session with its recording. If the browser refuses the recording (quota), the session is saved without it;
/// the result says which happened.
export async function saveSessionWithAudio(
  s: Session,
  pcm: Int16Array | null,
): Promise<{ audioSaved: boolean }> {
  if (pcm) {
    const withAudio: Session = {
      ...s,
      audio: { rate: STORE_RATE, samples: pcm.length, bytes: pcm.byteLength },
    };
    try {
      const d = await db();
      const tx = d.transaction(['sessions', 'audio'], 'readwrite');
      await Promise.all([
        tx.objectStore('sessions').put(withAudio),
        tx.objectStore('audio').put({ id: s.id, rate: STORE_RATE, pcm }),
        tx.done,
      ]);
      void requestPersistence();
      return { audioSaved: true };
    } catch {
      /* quota or a blocked store: keep the numbers without the recording */
    }
  }
  await saveSession({ ...s, audio: undefined });
  return { audioSaved: false };
}

export async function loadAudio(id: string): Promise<AudioRecord | null> {
  const m = memoryAudio.get(id);
  if (m) return m;
  return (await (await db()).get('audio', id)) ?? null;
}

/// Delete one session's recording; its numbers stay.
export async function deleteAudio(id: string) {
  const d = await db();
  const tx = d.transaction(['sessions', 'audio'], 'readwrite');
  const s = await tx.objectStore('sessions').get(id);
  if (s && isRecordingOnly(s))
    await tx.objectStore('sessions').delete(id); // nothing else is left of it
  else if (s?.audio)
    await tx.objectStore('sessions').put({ ...s, audio: undefined });
  await Promise.all([tx.objectStore('audio').delete(id), tx.done]);
}

/// Delete every recording; the sessions' numbers stay. Returns how many were deleted.
export async function deleteAllAudio(): Promise<number> {
  const d = await db();
  const tx = d.transaction(['sessions', 'audio'], 'readwrite');
  const n = await tx.objectStore('audio').count();
  const store = tx.objectStore('sessions');
  for (const s of await store.getAll())
    if (isRecordingOnly(s)) await store.delete(s.id);
    else if (s.audio) await store.put({ ...s, audio: undefined });
  await Promise.all([tx.objectStore('audio').clear(), tx.done]);
  return n;
}

/// What this browser holds: counts and sizes from IndexedDB, and the browser's own estimate for the whole site
/// (`navigator.storage.estimate`, absent in some browsers).
export interface StorageStats {
  sessions: number;
  /// Stored recordings: those of sessions and those kept alone (`recordingOnly`).
  recordings: number;
  /// How many of the recordings are kept without results.
  recordingOnly: number;
  sessionBytes: number;
  recordingBytes: number;
  usage?: number;
  quota?: number;
  persisted?: boolean;
}
export async function storageStats(): Promise<StorageStats> {
  const all = await listSessions();
  const alone = await listRecordingOnly();
  const kept = [...all.filter((s) => s.audio), ...alone];
  const sessionBytes = new Blob([
    JSON.stringify(all.map((s) => ({ ...s, audio: undefined }))),
  ]).size;
  const out: StorageStats = {
    sessions: all.length,
    recordings: kept.length,
    recordingOnly: alone.length,
    sessionBytes,
    recordingBytes: kept.reduce((a, s) => a + (s.audio?.bytes ?? 0), 0),
  };
  try {
    const e = await navigator.storage?.estimate?.();
    if (e) {
      out.usage = e.usage;
      out.quota = e.quota;
    }
    out.persisted = await navigator.storage?.persisted?.();
  } catch {
    /* not supported: only the IndexedDB numbers are shown */
  }
  return out;
}

/// Ask the browser not to evict our storage; best effort, nothing happens where unsupported.
export async function requestPersistence() {
  try {
    await navigator.storage?.persist?.();
  } catch {
    /* ignore */
  }
}

export function newId(): string {
  return crypto.randomUUID();
}

/// Recordings in an export file (optional field `recordings`, id -> 16 kHz Int16 as base64); files without it,
/// including every file exported before audio was stored, stay valid.
export interface ExportedRecording {
  rate: number;
  pcm16: string;
}

/// `recordingOnly`: recordings kept without results (`RecordingOnlyRow`); they are written, with their audio, only
/// when `recordings` is given, because without the audio there is nothing of them to keep.
export function exportJson(
  sessions: Session[],
  recordings?: AudioRecord[],
  recordingOnly: RecordingOnlyRow[] = [],
): string {
  const out: Record<string, unknown> = {
    format: EXPORT_FORMAT,
    exportedAt: new Date().toISOString(),
    sessions: sessions.map((s) =>
      recordings?.some((r) => r.id === s.id) ? s : { ...s, audio: undefined },
    ),
  };
  const alone = recordings ? recordingOnly : [];
  if (alone.length) out.recordingOnly = alone;
  if (recordings?.length)
    out.recordings = Object.fromEntries(
      recordings.map((r) => [
        r.id,
        { rate: r.rate, pcm16: toBase64(r.pcm) } satisfies ExportedRecording,
      ]),
    );
  return JSON.stringify(out, null, 1);
}

export async function listAudio(): Promise<AudioRecord[]> {
  return (await db()).getAll('audio');
}

/// Parse and validate an export file; throws a message fit to show the user.
export function parseExport(text: string): Session[] {
  return parseExportFull(text).sessions;
}

export function parseExportFull(text: string): {
  sessions: Session[];
  recordings: AudioRecord[];
  recordingOnly: RecordingOnlyRow[];
} {
  let v: unknown;
  try {
    v = JSON.parse(text);
  } catch {
    throw new Error('This file is not a valid export (it is not JSON).');
  }
  const o = v as { format?: string; sessions?: unknown };
  if (o?.format !== EXPORT_FORMAT || !Array.isArray(o.sessions))
    throw new Error('This file is not a vocalotl export.');
  for (const s of o.sessions as Session[]) {
    if (
      typeof s?.id !== 'string' ||
      typeof s.createdAt !== 'string' ||
      typeof s.result?.cues?.scale !== 'number'
    ) {
      throw new Error('The export file is damaged (a session is incomplete).');
    }
  }
  const rec = (v as { recordings?: Record<string, ExportedRecording> })
    .recordings;
  const recordings: AudioRecord[] = [];
  if (rec && typeof rec === 'object')
    for (const [id, r] of Object.entries(rec)) {
      if (typeof r?.pcm16 !== 'string' || typeof r.rate !== 'number')
        throw new Error(
          'The export file is damaged (a recording is incomplete).',
        );
      recordings.push({ id, rate: r.rate, pcm: fromBase64(r.pcm16) });
    }
  const alone = (v as { recordingOnly?: unknown }).recordingOnly;
  const recordingOnly = (Array.isArray(alone) ? alone : []).filter(
    (r): r is RecordingOnlyRow =>
      typeof r?.id === 'string' &&
      typeof r.createdAt === 'string' &&
      r.recordingOnly === true,
  );
  return { sessions: o.sessions as Session[], recordings, recordingOnly };
}

/// Import: sessions with an id already stored are kept as they are. Returns how many were added.
export async function importSessions(
  sessions: Session[],
  recordings: AudioRecord[] = [],
  recordingOnly: RecordingOnlyRow[] = [],
): Promise<number> {
  const d = await db();
  const byId = new Map(recordings.map((r) => [r.id, r]));
  let added = 0;
  // recordings kept without results come back as they were, when their audio is in the file
  for (const row of recordingOnly) {
    const r = byId.get(row.id);
    if (!r || (await d.get('sessions', row.id))) continue;
    try {
      const tx = d.transaction(['sessions', 'audio'], 'readwrite');
      await Promise.all([
        tx.objectStore('sessions').put(row),
        tx.objectStore('audio').put(r),
        tx.done,
      ]);
      added++;
    } catch {
      /* quota: skipped */
    }
  }
  for (const s of sessions) {
    if (await d.get('sessions', s.id)) continue;
    const r = byId.get(s.id);
    if (r) {
      const meta = {
        rate: r.rate,
        samples: r.pcm.length,
        bytes: r.pcm.byteLength,
      };
      try {
        const tx = d.transaction(['sessions', 'audio'], 'readwrite');
        await Promise.all([
          tx.objectStore('sessions').put({ ...s, audio: meta }),
          tx.objectStore('audio').put(r),
          tx.done,
        ]);
        added++;
        continue;
      } catch {
        /* quota: import the numbers without the recording */
      }
    }
    await d.put('sessions', { ...s, audio: undefined });
    added++;
  }
  return added;
}
