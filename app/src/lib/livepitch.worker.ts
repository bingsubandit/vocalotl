// Worker of live pitch: the dsp WASM alone (not the aligner), so it is ready at once and the page stays responsive.
// Messages in: init {rate}, block {audio}. Out: frames {frames, revisedFrom, t} (t: performance.now() when the block that
// produced them arrived at the worker, to measure latency), ready.
import { loadDsp } from './dsp';
import { PitchStream } from './livepitch';

export type LiveIn =
  | { type: 'init'; rate: number }
  | { type: 'reset' }
  | { type: 'block'; audio: Float32Array; sent: number };

let stream: PitchStream | null = null;
const base = new URL(
  'data/',
  (self as unknown as { location: Location }).location.href.replace(
    /assets\/[^/]*$/,
    '',
  ),
);
const dsp = fetch(new URL('dsp.wasm', base).href)
  .then((r) => r.arrayBuffer())
  .then(loadDsp);
// The WASM is fetched as soon as the worker starts (when a practice screen opens), so listening needs no network.
void dsp.then(() =>
  self.postMessage({
    type: 'loaded',
    bytes: performance
      .getEntriesByType('resource')
      .filter((r) => /\/data\//.test(r.name))
      .reduce((a, r) => a + (r as PerformanceResourceTiming).decodedBodySize, 0),
  }),
);

self.onmessage = async (e: MessageEvent<LiveIn>) => {
  const m = e.data;
  const d = await dsp;
  if (m.type === 'reset') {
    stream = null;
    return;
  }
  if (m.type === 'init') {
    stream = new PitchStream((p, r) => d.f0Track(p, r), m.rate);
    self.postMessage({ type: 'ready' });
    return;
  }
  const u = stream?.push(m.audio);
  if (u) self.postMessage({ type: 'frames', ...u, sent: m.sent });
};
