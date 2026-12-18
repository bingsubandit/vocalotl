// Promise client of the analysis worker.
import type { AnalysisResult } from './analysis';
import type { CheckReport } from './dsp';
import type { PassageId } from './passages';

let worker: Worker | null = null;
let next = 1;
const pending = new Map<
  number,
  { ok: (v: never) => void; fail: (e: Error) => void }
>();

let warmDone: (bytes: number) => void = () => {};
/// Start the worker now and keep it: it loads the dsp, the aligner and the passage graph. Resolves with the bytes it fetched.
export function warmAnalysis(): Promise<number> {
  const done = new Promise<number>((ok) => (warmDone = ok));
  get();
  return done;
}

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
        warm?: boolean;
        bytes?: number;
      }>,
    ) => {
      if (e.data.warm) return warmDone(e.data.bytes ?? 0);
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
  type: 'check' | 'analyze' | 'detect' | 'resample',
  audio: Float32Array,
  rate: number,
  passage?: PassageId,
): Promise<T> {
  return new Promise<T>((ok, fail) => {
    const id = next++;
    pending.set(id, { ok: ok as (v: never) => void, fail });
    get().postMessage({ id, type, audio, rate, passage });
  });
}

export const checkAudio = (audio: Float32Array, rate: number) =>
  call<CheckReport>('check', audio, rate);
export const analyze = (audio: Float32Array, rate: number, passage: PassageId) =>
  call<AnalysisResult>('analyze', audio, rate, passage);
/// A file: its text is detected (`last` is tried first) and the result is of that text.
export const analyzeFile = (audio: Float32Array, rate: number, last: PassageId) =>
  call<{ passage: PassageId; result: AnalysisResult }>('detect', audio, rate, last);
/// The recording at 16 kHz, the rate it is stored and analysed at.
export const resample16k = (audio: Float32Array, rate: number) =>
  call<Float32Array>('resample', audio, rate);
