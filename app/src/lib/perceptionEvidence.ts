// Evidence for the perception estimate, as shown on the in-app evidence page. Every number is copied from the scored reports in
// bench/m3/results/locked/ (test1_locked_fold.txt, test2_ears.txt, test3_saa.txt, test4_perception.txt); perceptionEvidence.test.ts
// checks them against those files. The model score runs from 0 (masculine-sounding reference voices) to 1 (feminine-sounding):
// it is shown here for reference voices only, never for a person's own recording.
import { BAND_TITLE } from './perception';

export const BAND_RANGE = ['below 0.10', '0.10 to 0.35', '0.35 to 0.65', '0.65 to 0.90', '0.90 and above'];

/** test1: per band n, mean score, labelled-female count (share is count / n). */
export const TEST1_BANDS = [
  { n: 834, mean: '0.019', f: 3 },
  { n: 25, mean: '0.204', f: 3 },
  { n: 17, mean: '0.535', f: 3 },
  { n: 16, mean: '0.822', f: 10 },
  { n: 362, mean: '0.984', f: 350 },
] as const;
export const pct1 = (f: number, n: number) => `${((f / n) * 100).toFixed(1)} %`;

/** test1 reliability: [step, n, mean score, share labelled female]. */
export const TEST1_STEPS: [number, number, string, string][] = [
  [1, 834, '0.019', '0.004'],
  [2, 13, '0.132', '0.154'],
  [3, 7, '0.251', '0.000'],
  [4, 7, '0.345', '0.143'],
  [5, 3, '0.444', '0.000'],
  [6, 8, '0.566', '0.250'],
  [7, 6, '0.630', '0.333'],
  [8, 2, '0.733', '1.000'],
  [9, 12, '0.864', '0.583'],
  [10, 362, '0.984', '0.967'],
];

export const TEST1_GROUPS = [
  ['All held-out voices', '1,254', '0.993', '0.026', '1.2 %'],
  ['Common Voice', '947', '0.992', '0.033', '1.3 %'],
  ['LibriSpeech', '303', '0.993', '0.012', '1.0 %'],
] as const;

export const EARS_SUMMARY = [
  ['AUC', '0.998'],
  ['Calibration error', '0.057'],
  ['… classes weighted equally', '0.047'],
  ['Limit set in advance', '0.10'],
  ['Less certain', '0'],
] as const;
/** test2 per band: [n, labelled female]. */
export const EARS_BANDS: [number, number][] = [
  [45, 2],
  [1, 1],
  [4, 4],
  [5, 5],
  [48, 48],
];

export const SAA_GROUPS = [
  ['English first language', '653', '0.994', '0.013'],
  ['Other first languages', '2,318', '0.996', '0.012'],
  ['All speakers', '2,971', '0.995', '0.007'],
] as const;
export const SAA_PITCH = [
  ['Below 145 Hz', '1,270', '15', '0.872', '0.012'],
  ['145 to 165 Hz', '205', '56', '0.931', '0.083'],
  ['165 Hz and above', '1,493', '1,443', '0.966', '0.008'],
] as const;

export const LISTENERS = [
  ['All rated voices', '299', '0.83', '0.80 to 0.86'],
  ['Labelled female', '139', '0.11', '−0.08 to 0.29'],
  ['Labelled male', '160', '0.41', '0.25 to 0.53'],
] as const;

export const RERUNS = [
  ['Pitch and resonance shifted together', '18 of 20', '0 of 20 unshifted'],
  ['Pitch only', '6 of 20', ''],
  ['Resonance only', '3 of 20', ''],
  ['Median pitch 116 to 207 Hz', '20 of 20 rise', ''],
  ['Blend toward the other voice: pitch / resonance / both', '19 / 20 / 20 of 20 rise', ''],
] as const;

export const bandTitle = (i: number) => BAND_TITLE[i];
