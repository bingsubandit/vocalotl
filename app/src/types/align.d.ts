declare module '@align/align.js' {
  export const HOP: number;
  export const T0: number;
  export const DEFAULTS: {
    alpha: number;
    d: number;
    skip: number;
    rep: number;
    back: number;
    garb: number;
    enter: number;
    garbOn: number;
  };
  export const STRICT: typeof DEFAULTS;
  export interface Seg {
    kind: 'sil' | 'garbage' | 'phone';
    word: number;
    variant: number;
    phone: number;
    start: number;
    end: number;
    conf: number;
    gop: number;
  }
  export interface Visit {
    word: number;
    variant: number;
    nPhones: number;
    start: number;
    end: number;
    conf: number;
    confMin: number;
  }
  export interface Aligner {
    nClasses: number;
    posteriors(audio: Float32Array): { T: number; lp: Float32Array };
    setGraph(words: number[][][], d?: number): number;
    align(
      lp: Float32Array,
      T: number,
      o?: Partial<typeof DEFAULTS>,
    ): { segs: Seg[]; visits: Visit[] };
  }
  export function loadAligner(
    wasmUrl: string,
    modelUrl: string,
  ): Promise<Aligner>;
}
