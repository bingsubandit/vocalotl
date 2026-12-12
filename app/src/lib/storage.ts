// Local storage of sessions in IndexedDB, with JSON export and import. Everything stays on this device.
import { openDB, type DBSchema, type IDBPDatabase } from 'idb';
import type { AnalysisResult } from './analysis';
import type { CheckReport } from './dsp';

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
}

interface Schema extends DBSchema {
  sessions: { key: string; value: Session; indexes: { 'by-date': string } };
}

let dbp: Promise<IDBPDatabase<Schema>> | null = null;
export function db(name = 'vocalotl') {
  dbp ??= openDB<Schema>(name, 1, {
    upgrade(d) {
      d.createObjectStore('sessions', { keyPath: 'id' }).createIndex(
        'by-date',
        'createdAt',
      );
    },
  });
  return dbp;
}
/// Test hook: forget the opened connection.
export function resetDb() {
  dbp = null;
}

export async function saveSession(s: Session) {
  await (await db()).put('sessions', s);
}
export async function listSessions(): Promise<Session[]> {
  return (await (await db()).getAllFromIndex('sessions', 'by-date')).reverse();
}
export async function deleteSession(id: string) {
  await (await db()).delete('sessions', id);
}

export function newId(): string {
  return crypto.randomUUID();
}

export function exportJson(sessions: Session[]): string {
  return JSON.stringify(
    { format: EXPORT_FORMAT, exportedAt: new Date().toISOString(), sessions },
    null,
    1,
  );
}

/// Parse and validate an export file; throws a message fit to show the user.
export function parseExport(text: string): Session[] {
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
  return o.sessions as Session[];
}

/// Import: sessions with an id already stored are kept as they are. Returns how many were added.
export async function importSessions(sessions: Session[]): Promise<number> {
  const d = await db();
  let added = 0;
  for (const s of sessions) {
    if (!(await d.get('sessions', s.id))) {
      await d.put('sessions', s);
      added++;
    }
  }
  return added;
}
