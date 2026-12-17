// Shared setup for the Drive unit tests: the fake Google (e2e/support/fakeGoogle.ts) behind `fetch` and the GIS script.
import { vi } from 'vitest';
import {
  FakeGoogle,
  GIS_SCRIPT,
  type Req,
} from '../../../e2e/support/fakeGoogle';

const enc = new TextEncoder();

export async function bodyBytes(b: unknown): Promise<Uint8Array> {
  if (!b) return new Uint8Array();
  if (typeof b === 'string') return enc.encode(b);
  if (b instanceof Blob) return new Uint8Array(await b.arrayBuffer());
  if (b instanceof Uint8Array) return b;
  return new Uint8Array(b as ArrayBuffer);
}

/// Route `fetch` to the fake. Anything not aimed at www.googleapis.com is a test failure (the app may call no other host).
export function installFetch(g: FakeGoogle) {
  const calls: string[] = [];
  globalThis.fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push(url);
    if (!url.startsWith('https://www.googleapis.com/'))
      throw new Error(`Unexpected request to ${url}`);
    const headers: Record<string, string> = {};
    for (const [k, v] of Object.entries((init?.headers ?? {}) as Record<string, string>))
      headers[k.toLowerCase()] = v;
    const r: Req = {
      method: init?.method ?? 'GET',
      url,
      headers,
      body: await bodyBytes(init?.body),
    };
    const res = g.handle(r);
    if (res.status === -1) throw new TypeError('network lost');
    const body = res.status === 204 ? null : (res.body as BodyInit | undefined);
    return new Response(body, { status: res.status, headers: res.headers });
  }) as typeof fetch;
  return calls;
}

export interface FakeGis {
  account: string;
  popup?: string;
  noScope?: boolean;
  expiresIn?: number;
  requests: { prompt?: string }[];
  revoked: string[];
  n: number;
}
/// Put the fake Identity Services on the page (as if the script had loaded). Returns its steering object.
export function installGis(): FakeGis {
  const w = globalThis as unknown as { __fakeGoogle?: unknown; google?: unknown };
  delete w.__fakeGoogle;
  delete w.google;
  (0, eval)(GIS_SCRIPT);
  return w.__fakeGoogle as FakeGis;
}
export function uninstallGis() {
  const w = globalThis as unknown as { __fakeGoogle?: unknown; google?: unknown };
  delete w.__fakeGoogle;
  delete w.google;
}
