// The gender prediction is not ready (M3 pending). The app talks to it only through this interface, so the M3 model
// plugs in by implementing `Predictor` and replacing `predictor` below; nothing else in the UI changes.
import type { Cues } from './analysis';

export type PredictionResult =
  | { status: 'unavailable'; message: string }
  | {
      status: 'ok';
      /// Probability (0 to 1) that listeners hear the voice as a given way, with its 95% range; the M3 model defines it.
      probability: number;
      interval: [number, number];
      explanation: string;
    };

export interface Predictor {
  id: string;
  label: string;
  predict(cues: Cues): Promise<PredictionResult>;
}

export const placeholder: Predictor = {
  id: 'placeholder',
  label: 'Prediction (not available yet)',
  async predict() {
    return {
      status: 'unavailable',
      message: 'Not available yet.',
    };
  },
};

export let predictor: Predictor = placeholder;
export function setPredictor(p: Predictor) {
  predictor = p;
}

// M3c: the frozen M3 model is scored by `estimateM3` in ./m3 (screens stay unwired until the mockups are approved).
export { estimateM3, loadM3Model } from './m3';
