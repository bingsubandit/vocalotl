// Web Worker: alignment and resonance analysis off the UI thread.
import { withHeldVoice } from './voicing';
import {
  analyzeRecording,
  createEngines,
  RATE,
  type Engines,
} from './analysis';

export type Request =
  | { id: number; type: 'check'; audio: Float32Array; rate: number }
  | { id: number; type: 'analyze'; audio: Float32Array; rate: number }
  | { id: number; type: 'resample'; audio: Float32Array; rate: number };

let engines: Promise<Engines> | null = null;
const base = new URL(
  'data/',
  (self as unknown as { location: Location }).location.href.replace(
    /assets\/[^/]*$/,
    '',
  ),
);

function load(): Promise<Engines> {
  engines ??= createEngines({
    dsp: new URL('dsp.wasm', base).href,
    alignWasm: new URL('align.wasm', base).href,
    alignModel: new URL('align.bin', base).href,
    graph: new URL('rainbow.graph', base).href,
  });
  return engines;
}

self.onmessage = async (e: MessageEvent<Request>) => {
  const m = e.data;
  try {
    const eng = await load();
    const result =
      m.type === 'check'
        ? withHeldVoice(eng.dsp.check(m.audio, m.rate), eng.dsp.f0Track(m.audio, m.rate))
        : m.type === 'resample'
          ? eng.dsp.resample(m.audio, m.rate, RATE)
          : analyzeRecording(eng, m.audio, m.rate);
    self.postMessage({ id: m.id, ok: true, result });
  } catch (err) {
    self.postMessage({
      id: m.id,
      ok: false,
      error: err instanceof Error ? err.message : String(err),
    });
  }
};
