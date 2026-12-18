// Web Worker: alignment and resonance analysis off the UI thread.
import { withHeldVoice } from './voicing';
import {
  analyzeRecording,
  detectPassage,
  createEngines,
  RATE,
  type Engines,
} from './analysis';
import { PASSAGES, type PassageId } from './passages';

export type Request =
  | { id: number; type: 'check'; audio: Float32Array; rate: number }
  | { id: number; type: 'analyze'; audio: Float32Array; rate: number; passage: PassageId }
  | { id: number; type: 'detect'; audio: Float32Array; rate: number; passage: PassageId }
  | { id: number; type: 'resample'; audio: Float32Array; rate: number };

let engines: Promise<Engines> | null = null;
const base = new URL(
  'data/',
  (self as unknown as { location: Location }).location.href.replace(
    /assets\/[^/]*$/,
    '',
  ),
);

/// Bytes of the files under data/ this thread has fetched (the preload report).
function dataBytes(): number {
  return performance
    .getEntriesByType('resource')
    .filter((r) => /\/data\//.test(r.name))
    .reduce((a, r) => a + (r as PerformanceResourceTiming).decodedBodySize, 0);
}

function load(): Promise<Engines> {
  engines ??= createEngines({
    dsp: new URL('dsp.wasm', base).href,
    alignWasm: new URL('align.wasm', base).href,
    alignModel: new URL('align.bin', base).href,
    // every passage's graph (about 1 KB each), so the choice on the reading screen needs no request at analysis time
    graphs: Object.fromEntries(
      PASSAGES.map((p) => [p.id, new URL(p.graph, base).href]),
    ),
  });
  engines.catch(() => (engines = null)); // a failed load is tried again at the next use
  return engines;
}

// The engines load as soon as the worker starts (the page starts it when it is idle, after load), so an analysis needs no network.
void load().then(
  () => self.postMessage({ warm: true, bytes: dataBytes() }),
  () => {},
);

// A file: the text is found by the gate on each passage graph, the last one used first; when none passes, it is analysed as
// the last one used and the usual wrong-text error or flags follow.
function detectAndAnalyze(eng: Engines, audio: Float32Array, rate: number, last: PassageId) {
  const order = [last, ...PASSAGES.map((p) => p.id).filter((id) => id !== last)];
  const passage = detectPassage(eng, audio, rate, order) ?? last;
  return { passage, result: analyzeRecording(eng, audio, rate, passage) };
}

self.onmessage = async (e: MessageEvent<Request>) => {
  const m = e.data;
  try {
    const eng = await load();
    const result =
      m.type === 'check'
        ? withHeldVoice(eng.dsp.check(m.audio, m.rate), eng.dsp.f0Track(m.audio, m.rate))
        : m.type === 'detect'
          ? detectAndAnalyze(eng, m.audio, m.rate, m.passage)
          : m.type === 'resample'
          ? eng.dsp.resample(m.audio, m.rate, RATE)
          : analyzeRecording(eng, m.audio, m.rate, m.passage);
    self.postMessage({ id: m.id, ok: true, result });
  } catch (err) {
    self.postMessage({
      id: m.id,
      ok: false,
      error: err instanceof Error ? err.message : String(err),
    });
  }
};
