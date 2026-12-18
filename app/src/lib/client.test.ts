import { afterEach, describe, expect, it, vi } from 'vitest';

// A worker whose script cannot be fetched (offline) fires `error` and never answers.
class DeadWorker {
  static all: DeadWorker[] = [];
  onmessage: ((e: unknown) => void) | null = null;
  onerror: (() => void) | null = null;
  constructor() {
    DeadWorker.all.push(this);
  }
  postMessage() {
    queueMicrotask(() => this.onerror?.());
  }
}

describe('analysis client', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
    DeadWorker.all = [];
  });
  it('rejects instead of hanging when the worker cannot start, and tries a new worker next time', async () => {
    vi.stubGlobal('Worker', DeadWorker);
    const { checkAudio } = await import('./client');
    await expect(checkAudio(new Float32Array(10), 16000)).rejects.toThrow('worker-failed');
    await expect(checkAudio(new Float32Array(10), 16000)).rejects.toThrow('worker-failed');
    expect(DeadWorker.all.length).toBe(2);
  });
});
