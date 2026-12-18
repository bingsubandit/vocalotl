import { describe, expect, it } from 'vitest';
import { explainError } from './errors';

const dom = (name: string, message: string) => Object.assign(new Error(message), { name });

describe('explainError', () => {
  it('explains a blocked microphone whatever the browser calls it', () => {
    for (const e of [dom('NotAllowedError', 'Permission denied'), dom('NotAllowedError', 'The request is not allowed by the user agent'), new Error('NotAllowedError')])
      expect(explainError(e)).toMatch(/microphone is blocked/);
  });
  it('explains a missing microphone by the error name (Chrome says "Requested device not found")', () => {
    expect(explainError(dom('NotFoundError', 'Requested device not found'))).toBe('No microphone found. Connect one, or use a file.');
  });
  it('explains a microphone another app holds', () => {
    expect(explainError(dom('NotReadableError', 'Could not start audio source'))).toMatch(/in use by another app/);
  });
  it('explains a file that is not audio', () => {
    expect(explainError(dom('EncodingError', 'Unable to decode audio data'))).toMatch(/cannot be read as audio/);
    expect(explainError(new Error('Unable to decode audio data'))).toMatch(/cannot be read as audio/);
  });
  it('keeps the specific messages and a generic fallback', () => {
    expect(explainError(new Error('too-short'))).toMatch(/too short/);
    expect(explainError(new Error('worker-failed'))).toMatch(/could not start/);
    expect(explainError(new Error('boom'))).toBe('Something went wrong. Try again. (boom)');
  });
});
