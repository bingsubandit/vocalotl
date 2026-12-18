// Everything that comes from Drive (or from an import file) is untrusted input: a stolen token could write to the
// folder, and a file can be edited by hand. Rows are checked and only known fields are copied
// (docs/design/drive-security-review.md section 3.10).
import { isPassageId } from '../passages';
import type { AudioRecord, RecordingOnlyRow, Session, StoredRow } from '../storage';

export const ID_RE = /^[A-Za-z0-9_-]{1,64}$/;
export const MIN_RATE = 8000;
export const MAX_RATE = 192000;
export const MAX_ROW_BYTES = 4 * 1024 * 1024;
export const MAX_RECORDING_BYTES = 200 * 1024 * 1024;
export const MAX_IMPORT_BYTES = 500 * 1024 * 1024;

const isObj = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);
const str = (v: unknown, max: number) =>
  typeof v === 'string' && v.length <= max;
const fin = (v: unknown): v is number =>
  typeof v === 'number' && Number.isFinite(v);

function audioMeta(v: unknown): Session['audio'] {
  if (!isObj(v)) throw new Error('audio');
  const { rate, samples, bytes } = v;
  if (
    !fin(rate) ||
    rate < MIN_RATE ||
    rate > MAX_RATE ||
    !fin(samples) ||
    !Number.isInteger(samples) ||
    samples < 0 ||
    !fin(bytes) ||
    bytes !== samples * 2 ||
    bytes > MAX_RECORDING_BYTES
  )
    throw new Error('audio');
  return { rate, samples, bytes };
}

function device(v: unknown): Session['device'] {
  if (!isObj(v) || !str(v.userAgent, 600) || !fin(v.sampleRate))
    throw new Error('device');
  return {
    userAgent: v.userAgent as string,
    sampleRate: v.sampleRate,
    ...(str(v.label, 300) ? { label: v.label as string } : {}),
    ...(isObj(v.settings) ? { settings: v.settings } : {}),
  };
}

/// Check a stored row (a session or a recording kept alone) and return a copy with the known fields only. Throws when
/// anything is off. `id`, when given, must be the row's own id.
export function validateRow(v: unknown, id?: string): StoredRow {
  try {
    if (!isObj(v)) throw new Error('row');
    if (typeof v.id !== 'string' || !ID_RE.test(v.id)) throw new Error('id');
    if (id !== undefined && v.id !== id) throw new Error('id');
    if (!str(v.createdAt, 40) || Number.isNaN(Date.parse(v.createdAt as string)))
      throw new Error('createdAt');
    if (v.source !== 'microphone' && v.source !== 'file')
      throw new Error('source');
    if (!str(v.appVersion, 40)) throw new Error('appVersion');
    const common = {
      id: v.id,
      createdAt: v.createdAt as string,
      source: v.source as 'microphone' | 'file',
      ...(str(v.fileName, 300) ? { fileName: v.fileName as string } : {}),
      device: device(v.device),
      appVersion: v.appVersion as string,
    };
    if (v.recordingOnly === true) {
      if (!fin(v.durationS) || v.durationS < 0) throw new Error('durationS');
      return {
        ...common,
        recordingOnly: true,
        durationS: v.durationS,
        audio: audioMeta(v.audio)!,
      } satisfies RecordingOnlyRow;
    }
    const cues = isObj(v.result) && isObj(v.result.cues) ? v.result.cues : null;
    if (!cues || !fin(cues.scale)) throw new Error('result');
    if (!fin(v.methodVersion)) throw new Error('methodVersion');
    if (v.sessionCheck !== undefined && !isObj(v.sessionCheck))
      throw new Error('sessionCheck');
    if (v.passage !== undefined && !isPassageId(v.passage))
      throw new Error('passage');
    return {
      ...common,
      ...(v.passage !== undefined ? { passage: v.passage } : {}),
      ...(v.sessionCheck ? { sessionCheck: v.sessionCheck as never } : {}),
      result: v.result as never,
      methodVersion: v.methodVersion,
      ...(v.audio ? { audio: audioMeta(v.audio) } : {}),
    } satisfies Session;
  } catch (e) {
    throw new Error(
      `A saved item is damaged (${e instanceof Error ? e.message : 'invalid'}).`,
    );
  }
}

/// Parse and check the bytes of a stored row.
export function parseRow(bytes: Uint8Array, id: string): StoredRow {
  if (bytes.byteLength > MAX_ROW_BYTES) throw new Error('A saved item is too large.');
  let v: unknown;
  try {
    v = JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    throw new Error('A saved item is damaged (not JSON).');
  }
  return validateRow(v, id);
}

/// Check the bytes of a recording: 16-bit samples, a sane size.
export function checkRecordingBytes(bytes: Uint8Array) {
  if (bytes.byteLength % 2 !== 0 || bytes.byteLength > MAX_RECORDING_BYTES)
    throw new Error('A saved recording is damaged.');
}

/// Check a recording read from an import file.
export function validateRecording(r: AudioRecord) {
  if (
    !ID_RE.test(r.id) ||
    !fin(r.rate) ||
    r.rate < MIN_RATE ||
    r.rate > MAX_RATE ||
    r.pcm.byteLength > MAX_RECORDING_BYTES
  )
    throw new Error('The export file is damaged (a recording is not valid).');
}
