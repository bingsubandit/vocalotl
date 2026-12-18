// Offline core use after the page has loaded (docs/plan.md, privacy acceptance tests). When the page is idle after load
// it fetches everything the analysis and live practice need, so no request is made at analysis time: the analysis and
// live-pitch workers start now and keep what they load (dsp, aligner, the word graph of every passage), the recorder worklet is loaded in
// a spare audio context, and the data files of the screens (reference table, thresholds, every passage text, voice-quality
// model) are fetched into memory. Reference audio clips are not fetched: they stay play-on-demand. Same origin only.
import { warmAnalysis } from './client';
import { warmLive } from './liveclient';
import { prepareRecorder } from './capture';
import { loadM3Model } from './m3';

export interface PreloadReport {
  /** Bytes fetched under data/ by the page and both workers (decoded). */
  bytes: number;
  ready: boolean;
}

const dataBytes = () =>
  performance
    .getEntriesByType('resource')
    .filter((r) => /\/data\//.test(r.name))
    .reduce((a, r) => a + (r as PerformanceResourceTiming).decodedBodySize, 0);

let started: Promise<PreloadReport> | null = null;

/// Start the preload once. `waits` are the page's own data loads (they run at mount) so the report covers them.
export function preload(waits: Promise<unknown>[] = []): Promise<PreloadReport> {
  started ??= (async () => {
    const parts = await Promise.allSettled([
      warmAnalysis(),
      warmLive(),
      prepareRecorder(),
      loadM3Model(),
      ...waits,
    ]);
    const ready = parts.every((p) => p.status === 'fulfilled') && parts[2].status === 'fulfilled' && (parts[2] as PromiseFulfilledResult<boolean>).value;
    const bytes =
      dataBytes() +
      [parts[0], parts[1]].reduce(
        (a, p) => a + (p.status === 'fulfilled' ? (p.value as number) : 0),
        0,
      );
    (window as unknown as { __preload?: PreloadReport }).__preload = { bytes, ready };
    return { bytes, ready };
  })();
  return started;
}

/// Run `preload` when the page has loaded and the browser is idle (or shortly after).
export function preloadWhenIdle(waits: Promise<unknown>[] = []) {
  const go = () => void preload(waits);
  const idle = () =>
    'requestIdleCallback' in window
      ? window.requestIdleCallback(go, { timeout: 3000 })
      : setTimeout(go, 1000);
  if (document.readyState === 'complete') idle();
  else window.addEventListener('load', idle, { once: true });
}
