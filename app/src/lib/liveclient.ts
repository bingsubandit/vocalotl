// Main-thread side of live pitch: sends microphone blocks to the worker, keeps the frames of the last seconds and the
// readings the screen shows. Nothing is stored; the worker holds about two seconds of audio and drops it as it goes.
import type { Mic, Recorder } from './capture';
import { Classifier, HOP_S, type Frame } from './livepitch';

let shared: Worker | null = null;
/** The one live-pitch worker. Opening a practice screen creates it, which starts loading the dsp WASM at once. */
export function warmUp(): Worker {
  shared ??= new Worker(new URL('./livepitch.worker.ts', import.meta.url), {
    type: 'module',
  });
  return shared;
}
/** Called when a practice screen is left. The worker stays (it holds only the dsp, about 0.4 MB) so the next practice needs no network offline. */
export function dropWorker() {
  if (shared) shared.onmessage = null;
}
/** Start the worker and resolve with the bytes it fetched. */
export function warmLive(): Promise<number> {
  const w = warmUp();
  return new Promise((ok) => {
    const prev = w.onmessage;
    w.onmessage = (e: MessageEvent) => {
      if ((e.data as { type?: string }).type === 'loaded') {
        w.onmessage = prev;
        ok((e.data as { bytes?: number }).bytes ?? 0);
      } else prev?.call(w, e);
    };
  });
}

export class LiveSession {
  /** All frames of this session, the newest last (trimmed to `keepS`). */
  frames: Frame[] = [];
  /** Frame number of frames[0]. */
  first = 0;
  /** Latency samples (ms) of the session, for the e2e measurement. */
  latencies: number[] = [];
  #worker: Worker;
  #rec: Recorder | null = null;
  #ready: Promise<void>;
  constructor(
    private readonly mic: Mic,
    private readonly onChange: () => void,
    private readonly keepS = 40,
    keepAudio = false,
  ) {
    this.#worker = warmUp();
    this.#ready = new Promise((ok) => {
      this.#worker.onmessage = (e: MessageEvent) => {
        const m = e.data as
          | { type: 'ready' }
          | { type: 'loaded' }
          | {
              type: 'frames';
              frames: Frame[];
              revisedFrom: number | null;
              sent: number;
            };
        if (m.type === 'ready') return ok();
        if (m.type === 'loaded') return;
        this.#apply(m.frames, m.revisedFrom);
        const end = performance.now();
        const ms = end - m.sent;
        this.latencies.push(ms);
        if (this.latencies.length > 400) this.latencies.shift();
        // readable from tests and devtools: performance.getEntriesByName('vl-live-latency')
        performance.measure('vl-live-latency', { start: m.sent, end });
        this.onChange();
      };
    });
    this.#worker.postMessage({ type: 'init', rate: mic.rate });
    this.#keepAudio = keepAudio;
  }
  #keepAudio: boolean;

  #apply(add: Frame[], revisedFrom: number | null) {
    if (revisedFrom !== null)
      for (const f of this.frames) if (f.i >= revisedFrom && f.st !== 'gap' && f.st !== 'ok' && !(f.f <= 0)) f.st = 'ok';
    this.frames.push(...add);
    const maxN = Math.round(this.keepS / HOP_S);
    if (this.frames.length > maxN) {
      this.frames.splice(0, this.frames.length - maxN);
    }
    this.first = this.frames[0]?.i ?? 0;
  }

  /** Start listening. Resolves when the worker is ready. With `keepAudio` the audio is also collected (a drill attempt) and returned by `stop()`. */
  async start(onLevel?: (rms: number, clipped: number, n: number) => void) {
    await this.#ready;
    performance.clearMeasures('vl-live-latency');
    this.#rec = this.mic.start(
      onLevel,
      (block) => {
        const audio = block;
        this.#worker.postMessage({ type: 'block', audio, sent: performance.now() }, [audio.buffer]);
      },
      this.#keepAudio,
    );
  }

  /** Stop listening and end the worker. Returns the audio only when `keepAudio` was set. */
  stop(): Float32Array {
    const a = this.#rec?.stop() ?? new Float32Array(0);
    this.#rec = null;
    this.#worker.onmessage = null;
    this.#worker.postMessage({ type: 'reset' });
    return a;
  }
}

/** The classifier is exported so a screen can classify frames of a replay the same way. */
export { Classifier };
