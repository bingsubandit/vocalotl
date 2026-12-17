// Wrapper of the dsp WASM (crates/dsp/src/ffi.rs): plain C ABI, request and result as JSON.
export interface Finding {
  id: string;
  status: 'pass' | 'suspect' | 'inconclusive';
  value: number | null;
  detail: string;
}
export interface CheckReport {
  sample_rate: number;
  seconds: number;
  peak_db: number;
  peak_abs: number;
  clip_frac: number;
  voiced_seconds: number;
  noise_floor_db: number | null;
  snr_db: number | null;
  digital_silence_frac: number | null;
  pause_floor_change_db: number | null;
  pause_runs: [number, number][];
  band_db: number[];
  findings: Finding[];
  thresholds: { provisional: boolean } & Record<string, number | boolean>;
}
export interface Interval {
  label: string;
  start: number;
  end: number;
}
export interface AnalysisJson {
  duration_s: number;
  sample_rate: number;
  f0: {
    median_hz: number;
    median_st_re100: number;
    p90_st_re100: number;
    sd_st: number;
    voiced_frac: number;
    n_voiced: number;
    /** Voiced frames above the censoring limit (crates/dsp/src/f0.rs F0_CENSOR_HZ). */
    n_uncensored: number;
    /** Share of the voiced frames inside speech at or below the limit (creak), left out of the F0 numbers. */
    creak_frac: number;
    /** Share of the frames outside speech (pauses) tracked as voiced at or below the limit: mains hum. */
    hum_frac: number;
    /** Gated pitch per 10 ms frame in Hz (0 = not voiced, censored or outside speech); only when requested with `f0_track`. */
    track?: number[];
  };
  /** Mains hum found in the pauses (crates/dsp/src/hum.rs). */
  hum: {
    found: boolean;
    mains_hz: number | null;
    n_blocks: number;
    p_value: number;
    level_db: number | null;
  };
  formants: {
    scale: number;
    scale_ci95: [number, number];
    ceiling: number;
    tokens_used: number;
    tokens_skipped: number;
    method: string;
    /** Which criterion the scale comes from: "fuse" (scale_method 2), or "m0avg" (method 1, or the fallback of method 2). */
    criterion: string;
  };
  /** Weight measures (crates/dsp/src/weight.rs) and Praat-compatible CPPS (crates/dsp/src/cpps.rs). Numbers are null when not computable. */
  weight: {
    /** Medians over the voiced vowel frames, Iseli-Alwan corrected for F1 to F3 (dB). */
    h1h2_star_db: number | null;
    h2h4_star_db: number | null;
    h1a3_star_db: number | null;
    /** Voiced vowel frames with a corrected H1*-H2*, with H2*-H4*, with H1*-A3*; all frames. */
    n_frames_corrected: number;
    n_frames_h2h4_star: number;
    n_frames_h1a3_star: number;
    n_frames: number;
    n_tokens: number;
    /** Formant ceiling (Hz) the correction used. */
    formant_ceiling_hz: number | null;
    correction: string;
    /** CPPS (dB) over the frames centred in the vowel intervals, and over the whole recording (Praat's number); null when not computed. */
    cpps_praat_vowels_db: number | null;
    cpps_praat_all_db: number | null;
    /** The finite CPPS frames (2 ms step) behind each of the two. */
    cpps_praat_vowels_frames: number;
    cpps_praat_all_frames: number;
    /** Trend fit of the CPPS: "robust" (Praat's fast Robust), "robust_slow", "least_squares", or null when CPPS was off. */
    cpps_praat_fit: string | null;
  };
  /** Cues of the gender model that need the aligned tokens (crates/dsp/src/cues.rs `model_cues`); null when not computable. */
  cues: {
    f2_norm_median: number | null;
    vowel_dispersion: number | null;
    vowel_hull_area: number | null;
    vowel_n_categories: number;
    s_peak_hz_median: number | null;
    s_cog_hz_median: number | null;
    s_n_tokens: number;
    s_peak_edge_frac: number | null;
  };
  error?: string;
}
export interface QualityJson {
  snr_db: number | null;
  clip_frac: number;
  peak_abs: number;
}

interface Exports {
  memory: WebAssembly.Memory;
  vl_alloc(n: number): number;
  vl_free(p: number, n: number): void;
  vl_free_result(p: number): void;
  vl_analyze(
    pcm: number,
    n: number,
    rate: number,
    req: number,
    len: number,
  ): number;
  vl_check(pcm: number, n: number, rate: number): number;
  vl_quality(
    pcm: number,
    n: number,
    rate: number,
    req: number,
    len: number,
  ): number;
  vl_f0_track(pcm: number, n: number, rate: number): number;
  vl_resample(pcm: number, n: number, from: number, to: number): number;
}

export interface Dsp {
  analyze(pcm: Float32Array, rate: number, request: object): AnalysisJson;
  check(pcm: Float32Array, rate: number): CheckReport;
  quality(pcm: Float32Array, rate: number, request: object): QualityJson;
  resample(pcm: Float32Array, from: number, to: number): Float32Array;
  /** F0 in Hz per 10 ms frame, 0 = unvoiced. */
  f0Track(pcm: Float32Array, rate: number): Float32Array;
}

export async function loadDsp(wasm: ArrayBuffer | Uint8Array): Promise<Dsp> {
  const { instance } = await WebAssembly.instantiate(wasm as BufferSource, {});
  const w = instance.exports as unknown as Exports;
  const enc = new TextEncoder();
  const dec = new TextDecoder();

  const withPcm = <T>(pcm: Float32Array, f: (p: number) => T): T => {
    const p = w.vl_alloc(pcm.length * 4);
    new Float32Array(w.memory.buffer, p, pcm.length).set(pcm);
    try {
      return f(p);
    } finally {
      w.vl_free(p, pcm.length * 4);
    }
  };
  const readResult = (r: number): Uint8Array => {
    const len = new DataView(w.memory.buffer).getUint32(r, true);
    const bytes = new Uint8Array(w.memory.buffer.slice(r + 4, r + 4 + len));
    w.vl_free_result(r);
    return bytes;
  };
  const withReq = <T>(req: object, f: (q: number, len: number) => T): T => {
    const bytes = enc.encode(JSON.stringify(req));
    const q = w.vl_alloc(bytes.length);
    new Uint8Array(w.memory.buffer, q, bytes.length).set(bytes);
    try {
      return f(q, bytes.length);
    } finally {
      w.vl_free(q, bytes.length);
    }
  };
  return {
    analyze: (pcm, rate, request) =>
      JSON.parse(
        dec.decode(
          withPcm(pcm, (p) =>
            withReq(request, (q, l) =>
              readResult(w.vl_analyze(p, pcm.length, rate, q, l)),
            ),
          ),
        ),
      ),
    check: (pcm, rate) =>
      JSON.parse(
        dec.decode(
          withPcm(pcm, (p) => readResult(w.vl_check(p, pcm.length, rate))),
        ),
      ),
    quality: (pcm, rate, request) =>
      JSON.parse(
        dec.decode(
          withPcm(pcm, (p) =>
            withReq(request, (q, l) =>
              readResult(w.vl_quality(p, pcm.length, rate, q, l)),
            ),
          ),
        ),
      ),
    f0Track: (pcm, rate) => {
      const bytes = withPcm(pcm, (p) =>
        readResult(w.vl_f0_track(p, pcm.length, rate)),
      );
      return new Float32Array(
        bytes.buffer,
        bytes.byteOffset,
        bytes.byteLength / 4,
      );
    },
    resample: (pcm, from, to) => {
      const bytes = withPcm(pcm, (p) =>
        readResult(w.vl_resample(p, pcm.length, from, to)),
      );
      return new Float32Array(
        bytes.buffer,
        bytes.byteOffset,
        bytes.byteLength / 4,
      );
    },
  };
}
