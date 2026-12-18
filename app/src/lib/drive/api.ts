// A small Drive v3 client over `fetch` (no Google library). Everything lives in the app's hidden folder
// (`spaces=appDataFolder`). Design: docs/design/drive-security-review.md section 3.9.
//   - One Drive file per item, `appProperties` { kind, id, rev, v [, deleted] }.
//   - Files are created with an id from `files.generateIds`, so a retry after a timeout answers 409 and never makes a
//     duplicate.
//   - Rate limits and server errors are retried with truncated exponential backoff.
import { API_URL, UPLOAD_URL } from './config';
import { DriveError } from './errors';
import { bearer, dropToken } from './gis';

/// `goal`: the one goal of the person (id `goal`), a small JSON file like a session.
export type ItemKind = 'progress' | 'recording' | 'store' | 'goal';

export interface RemoteFile {
  fileId: string;
  kind: ItemKind;
  id: string;
  rev: number;
  deleted: boolean;
  /// A delete marker that means "only the Drive copy is gone": other devices keep their local copy and stop syncing it.
  keep: boolean;
  size: number;
  storeId?: string;
}

export const ID_RE = /^[A-Za-z0-9_-]{1,64}$/;
const FIELDS = 'id,size,appProperties';
const RESUMABLE_ABOVE = 5 * 1024 * 1024;
const MAX_TRIES = 5;

let sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
/// Test hook: replace the pause between retries.
export function setSleep(f: (ms: number) => Promise<void>) {
  sleep = f;
}
export const backoffMs = (n: number, jitter = Math.random() * 1000) =>
  Math.min(2 ** n * 1000 + jitter, 32000);

async function fail(res: Response): Promise<never> {
  let reason = '';
  try {
    const j = (await res.json()) as {
      error?: { errors?: { reason?: string }[]; status?: string };
    };
    reason = j.error?.errors?.[0]?.reason ?? j.error?.status ?? '';
  } catch {
    /* no body */
  }
  const s = res.status;
  if (s === 401) {
    dropToken();
    throw new DriveError('auth', 'Sign in with Google to continue.');
  }
  if (reason === 'storageQuotaExceeded')
    throw new DriveError('quota', 'Your Google storage is full.');
  if (
    s === 429 ||
    reason === 'userRateLimitExceeded' ||
    reason === 'rateLimitExceeded' ||
    reason === 'sharingRateLimitExceeded'
  )
    throw new DriveError('rate', 'Google is busy. Try again in a moment.');
  if (s === 403)
    throw new DriveError('forbidden', 'Google did not allow this.');
  if (s === 404) throw new DriveError('notfound', 'Not found in Google Drive.');
  if (s === 409) throw new DriveError('exists', 'Already in Google Drive.');
  if (s >= 500)
    throw new DriveError('server', 'Google Drive had a problem. Try again.');
  throw new DriveError('other', `Google Drive answered ${s}.`);
}

async function once(
  method: string,
  url: string,
  body?: BodyInit,
  headers: Record<string, string> = {},
): Promise<Response> {
  const t = bearer();
  if (!t) throw new DriveError('auth', 'Sign in with Google to continue.');
  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: { ...headers, Authorization: `Bearer ${t}` },
      body,
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
    });
  } catch {
    throw new DriveError('offline', 'You are offline.');
  }
  if (!res.ok) await fail(res);
  return res;
}

/// Run one request, retrying rate-limit and server errors with backoff, then give up.
export async function call(
  method: string,
  url: string,
  body?: BodyInit,
  headers?: Record<string, string>,
): Promise<Response> {
  for (let n = 0; ; n++) {
    try {
      return await once(method, url, body, headers);
    } catch (e) {
      if (e instanceof DriveError && e.retryable && n < MAX_TRIES - 1) {
        await sleep(backoffMs(n));
        continue;
      }
      throw e;
    }
  }
}

function parse(f: {
  id?: string;
  size?: string;
  appProperties?: Record<string, string>;
}): RemoteFile | null {
  const p = f.appProperties;
  if (!f.id || !p) return null;
  const kind = p.kind;
  if (kind !== 'progress' && kind !== 'recording' && kind !== 'store' && kind !== 'goal')
    return null;
  if (!p.id || !ID_RE.test(p.id)) return null;
  const rev = Number(p.rev);
  return {
    fileId: f.id,
    kind,
    id: p.id,
    rev: Number.isInteger(rev) && rev >= 0 ? rev : 0,
    deleted: p.deleted === '1',
    keep: p.keep === '1',
    size: Number(f.size ?? 0) || 0,
    storeId: kind === 'store' ? p.storeId : undefined,
  };
}

/// Every file of the app folder (all pages). Files that are not ours (no valid properties) are ignored.
export async function listAll(): Promise<RemoteFile[]> {
  const out: RemoteFile[] = [];
  let page = '';
  do {
    const q = new URLSearchParams({
      spaces: 'appDataFolder',
      pageSize: '1000',
      fields: `nextPageToken,files(${FIELDS})`,
    });
    if (page) q.set('pageToken', page);
    const j = (await (await call('GET', `${API_URL}/files?${q}`)).json()) as {
      files?: Parameters<typeof parse>[0][];
      nextPageToken?: string;
    };
    for (const f of j.files ?? []) {
      const r = parse(f);
      if (r) out.push(r);
    }
    page = j.nextPageToken ?? '';
  } while (page);
  return out;
}

/// The ids of every file in the app folder, whatever it is.
export async function listIds(): Promise<string[]> {
  const out: string[] = [];
  let page = '';
  do {
    const q = new URLSearchParams({
      spaces: 'appDataFolder',
      pageSize: '1000',
      fields: 'nextPageToken,files(id)',
    });
    if (page) q.set('pageToken', page);
    const j = (await (await call('GET', `${API_URL}/files?${q}`)).json()) as {
      files?: { id: string }[];
      nextPageToken?: string;
    };
    for (const f of j.files ?? []) out.push(f.id);
    page = j.nextPageToken ?? '';
  } while (page);
  return out;
}
export const countAll = async () => (await listIds()).length;

export async function generateId(): Promise<string> {
  const q = new URLSearchParams({ count: '1', space: 'appDataFolder' });
  const j = (await (
    await call('GET', `${API_URL}/files/generateIds?${q}`)
  ).json()) as { ids?: string[] };
  const id = j.ids?.[0];
  if (!id) throw new DriveError('other', 'Google Drive gave no file id.');
  return id;
}

export interface FileProps {
  kind: ItemKind;
  id: string;
  rev: number;
  deleted?: boolean;
  keep?: boolean;
  storeId?: string;
}
/// On an update a property is removed by sending null: a file that comes back to life must lose its "deleted" mark.
const props = (p: FileProps, create: boolean): Record<string, string | null> => ({
  kind: p.kind,
  id: p.id,
  rev: String(p.rev),
  v: '1',
  ...(p.deleted
    ? { deleted: '1', ...(p.keep ? { keep: '1' } : create ? {} : { keep: null }) }
    : create
      ? {}
      : { deleted: null, keep: null }),
  ...(p.storeId ? { storeId: p.storeId } : {}),
});
const nameOf = (p: FileProps) =>
  p.kind === 'store'
    ? 'store.json'
    : `${p.kind}-${p.id}${p.kind === 'recording' && !p.deleted ? '.pcm' : '.json'}`;

function multipart(meta: object, bytes: Uint8Array) {
  const b = `vocalotl${crypto.randomUUID().replaceAll('-', '')}`;
  const head = `--${b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${JSON.stringify(meta)}\r\n--${b}\r\nContent-Type: application/octet-stream\r\n\r\n`;
  return {
    body: new Blob([head, bytes as BlobPart, `\r\n--${b}--`]),
    type: `multipart/related; boundary=${b}`,
  };
}

/// Create (`create`) or replace (`!create`) a file's bytes and properties.
export async function upload(
  fileId: string,
  p: FileProps,
  bytes: Uint8Array,
  create: boolean,
): Promise<void> {
  const meta = create
    ? {
        id: fileId,
        name: nameOf(p),
        parents: ['appDataFolder'],
        appProperties: props(p, true),
      }
    : { name: nameOf(p), appProperties: props(p, false) };
  const base = create ? `${UPLOAD_URL}/files` : `${UPLOAD_URL}/files/${fileId}`;
  const method = create ? 'POST' : 'PATCH';
  if (bytes.byteLength <= RESUMABLE_ABOVE) {
    const m = multipart(meta, bytes);
    await call(method, `${base}?uploadType=multipart&fields=id`, m.body, {
      'Content-Type': m.type,
    });
    return;
  }
  // resumable: open a session with the metadata, then send the bytes in one request
  const start = await call(
    method,
    `${base}?uploadType=resumable&fields=id`,
    JSON.stringify(meta),
    {
      'Content-Type': 'application/json; charset=UTF-8',
      'X-Upload-Content-Type': 'application/octet-stream',
      'X-Upload-Content-Length': String(bytes.byteLength),
    },
  );
  const loc = start.headers.get('Location');
  if (!loc || !loc.startsWith(`${UPLOAD_URL}/`))
    throw new DriveError('other', 'Google Drive gave no upload address.');
  await call('PUT', loc, bytes as BodyInit, {
    'Content-Type': 'application/octet-stream',
  });
}

export async function download(fileId: string): Promise<Uint8Array> {
  const res = await call('GET', `${API_URL}/files/${fileId}?alt=media`);
  return new Uint8Array(await res.arrayBuffer());
}

/// A deleted file is gone for good (files of the app folder cannot be trashed). 404 counts as deleted.
export async function remove(fileId: string): Promise<void> {
  try {
    await call('DELETE', `${API_URL}/files/${fileId}`);
  } catch (e) {
    if (!(e instanceof DriveError && e.kind === 'notfound')) throw e;
  }
}

export const TOMBSTONE = new TextEncoder().encode('{"deleted":true}');
export const sameBytes = (a: Uint8Array, b: Uint8Array) =>
  a.byteLength === b.byteLength && a.every((x, i) => x === b[i]);
