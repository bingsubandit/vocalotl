// Promise client of the analysis worker.
import type { AnalysisResult } from './analysis';
import type { CheckReport } from './dsp';

let worker: Worker | null = null;
let next = 1;
const pending = new Map<
  number,
  { ok: (v: never) => void; fail: (e: Error) => void }
>();

function get(): Worker {
  if (!worker) {
    worker = new Worker(new URL('./worker.ts', import.meta.url), {
      type: 'module',
    });
    worker.onmessage = (
      e: MessageEvent<{
        id: number;
        ok: boolean;
        result?: never;
        error?: string;
      }>,
    ) => {
      const p = pending.get(e.data.id);
      pending.delete(e.data.id);
      if (e.data.ok) p?.ok(e.data.result as never);
      else p?.fail(new Error(e.data.error));
    };
    // The worker script is fetched on first use: offline (or after a failed load) it never starts, and every waiting
    // call would hang. Fail them, and let the next call try a new worker.
    worker.onerror = () => {
      worker = null;
      for (const p of pending.values()) p.fail(new Error('worker-failed'));
      pending.clear();
    };
  }
  return worker;
}

function call<T>(
  type: 'check' | 'analyze' | 'resample',
  audio: Float32Array,
  rate: number,
): Promise<T> {
  return new Promise<T>((ok, fail) => {
    const id = next++;
    pending.set(id, { ok: ok as (v: never) => void, fail });
    get().postMessage({ id, type, audio, rate });
  });
}

export const checkAudio = (audio: Float32Array, rate: number) =>
  call<CheckReport>('check', audio, rate);
export const analyze = (audio: Float32Array, rate: number) =>
  call<AnalysisResult>('analyze', audio, rate);
/// The recording at 16 kHz, the rate it is stored and analysed at.
export const resample16k = (audio: Float32Array, rate: number) =>
  call<Float32Array>('resample', audio, rate);
