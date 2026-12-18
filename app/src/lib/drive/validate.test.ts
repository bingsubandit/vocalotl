import { describe, expect, it } from 'vitest';
import { EXPORT_FORMAT, exportJson, parseExportFull } from '../storage';
import { mkSession } from '../testkit';
import { ID_RE, parseRow, validateRow } from './validate';

const enc = new TextEncoder();
const ok = () => mkSession('s1', '2026-01-01T00:00:00Z');

describe('rows from Drive and from import files', () => {
  it('keeps the known fields and drops the rest', () => {
    const r = validateRow({ ...ok(), evil: '<img onerror=x>', device: { ...ok().device, extra: 1 } }) as unknown as Record<string, unknown>;
    expect(r.evil).toBeUndefined();
    expect((r.device as Record<string, unknown>).extra).toBeUndefined();
    expect(r.id).toBe('s1');
  });
  it('rejects ids that are not one safe pattern', () => {
    for (const id of ['../x', 'a/b', '', 'a'.repeat(65), 'a b', '<b>'])
      expect(() => validateRow({ ...ok(), id })).toThrow();
    expect(ID_RE.test('2f1c-AB_9')).toBe(true);
  });
  it('rejects a sample rate out of range or lengths that disagree', () => {
    expect(() => validateRow({ ...ok(), audio: { rate: 5, samples: 10, bytes: 20 } })).toThrow();
    expect(() => validateRow({ ...ok(), audio: { rate: 16000, samples: 10, bytes: 21 } })).toThrow();
    expect(() => validateRow({ ...ok(), audio: { rate: 16000, samples: 10, bytes: 20 } })).not.toThrow();
  });
  it('keeps the passage a session was read from, rejects an unknown one, and a session without one stays without', () => {
    expect((validateRow({ ...ok(), passage: 'wind' }) as { passage?: string }).passage).toBe('wind');
    expect(() => validateRow({ ...ok(), passage: 'moby-dick' })).toThrow();
    expect('passage' in (validateRow(ok()) as object)).toBe(false);
  });
  it('the passage goes through export and import (and so Drive sync, which stores the same row)', () => {
    const t = exportJson([{ ...ok(), passage: 'storm' }, { ...ok(), id: 's2' }]);
    const back = parseExportFull(t).sessions;
    expect(back.map((s) => s.passage)).toEqual(['storm', undefined]);
    const row = parseRow(enc.encode(JSON.stringify({ ...ok(), passage: 'bakery' })), 's1');
    expect((row as { passage?: string }).passage).toBe('bakery');
  });
  it('checks the id against the file it came from, and the size', () => {
    expect(() => parseRow(enc.encode(JSON.stringify(ok())), 'other')).toThrow();
    expect(() => parseRow(new Uint8Array(5 * 1024 * 1024), 's1')).toThrow(/too large/);
    expect(() => parseRow(enc.encode('not json'), 's1')).toThrow();
  });
});

describe('import files', () => {
  const file = (o: object) => JSON.stringify({ format: EXPORT_FORMAT, sessions: [], ...o });
  it('round-trips an export', () => {
    const t = exportJson([ok()]);
    expect(parseExportFull(t).sessions.map((s) => s.id)).toEqual(['s1']);
  });
  it('rejects a bad id, a recording with a bad rate, and drops unknown fields', () => {
    expect(() => parseExportFull(file({ sessions: [{ ...ok(), id: '../x' }] }))).toThrow(/not valid/);
    expect(() => parseExportFull(file({ sessions: [ok()], recordings: { s1: { rate: 3, pcm16: '' } } }))).toThrow(/not valid/);
    const t = parseExportFull(file({ sessions: [{ ...ok(), evil: 1 }] }));
    expect((t.sessions[0] as unknown as Record<string, unknown>).evil).toBeUndefined();
  });
});
