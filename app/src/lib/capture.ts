// Raw microphone capture: echo cancellation, noise suppression and automatic gain are all asked off (and Voice
// Isolation where the browser knows the constraint). Samples arrive from an AudioWorklet at the context's rate.
export const REQUESTED = {
  echoCancellation: false,
  noiseSuppression: false,
  autoGainControl: false,
} as const;

export interface Recorder {
  /// Stop and return everything recorded since start.
  stop(): Float32Array;
}
export interface Mic {
  rate: number;
  settings: MediaTrackSettings;
  label: string;
  /// `onLevel` gets, per block, its RMS, the number of samples at full scale and the block length.
  start(
    onLevel?: (rms: number, clipped: number, n: number) => void,
    /// Every block as it arrives (a copy the caller owns). Live pitch listens with this and keeps nothing.
    onBlock?: (block: Float32Array) => void,
    /// False: the blocks are not collected, `stop()` returns an empty array (nothing is recorded; live pitch).
    keep?: boolean,
  ): Recorder;
  close(): void;
}

const workletUrl = () =>
  new URL(`${import.meta.env.BASE_URL}recorder-worklet.js`, document.baseURI)
    .href;
let spare: Promise<AudioContext> | null = null;
let spareCtx: AudioContext | null = null;
/// An audio context with the recorder worklet already loaded, kept for the next recording so it needs no network (a
/// service worker is not used). Taken by `openMic`, which asks for a new one. Quietly nothing where the browser refuses.
export function prepareRecorder(): Promise<boolean> {
  if (spare || typeof AudioContext === "undefined") return Promise.resolve(!!spare);
  const ctx = new AudioContext();
  spareCtx = ctx;
  const p = ctx.audioWorklet.addModule(workletUrl()).then(() => ctx);
  spare = p;
  return p.then(
    () => true,
    () => {
      if (spare === p) {
        spare = null;
        spareCtx = null;
      }
      void ctx.close().catch(() => {});
      return false;
    },
  );
}

/// Open the microphone: `deviceId` picks an input; if that device is gone the default one is used and the saved choice
/// is dropped (`onFallback`).
export async function openMic(
  deviceId?: string,
  onFallback?: () => void,
  fullScale = 0.999,
): Promise<Mic> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("unsupported");
  // iOS Safari starts a context made outside a tap suspended, and only a resume inside the tap's call stack counts: do it
  // here, before any await. A fresh context (no spare) is made here too, for the same reason.
  const takenSpare = spare;
  const early = takenSpare ? spareCtx : null;
  const fresh = early ? null : new AudioContext();
  void (early ?? fresh)!.resume().catch(() => {});
  spare = null;
  spareCtx = null;
  const giveUp = () => {
    // not opened: keep the spare for next time, close a context made here
    if (early && takenSpare && !spare) {
      spare = takenSpare;
      spareCtx = early;
    }
    if (fresh) void fresh.close().catch(() => {});
  };
  const supported = navigator.mediaDevices.getSupportedConstraints() as Record<
    string,
    boolean
  >;
  const audio: Record<string, unknown> = { ...REQUESTED, channelCount: 1 };
  if (supported.voiceIsolation) audio.voiceIsolation = false;
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: (deviceId
        ? { ...audio, deviceId: { exact: deviceId } }
        : audio) as MediaTrackConstraints,
    });
  } catch (e) {
    const gone =
      deviceId &&
      e instanceof DOMException &&
      (e.name === "OverconstrainedError" || e.name === "NotFoundError");
    if (!gone) {
      giveUp();
      throw e;
    }
    onFallback?.();
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: audio as MediaTrackConstraints,
      });
    } catch (e2) {
      giveUp();
      throw e2;
    }
  }
  const track = stream.getAudioTracks()[0];
  let ctx: AudioContext;
  if (early && takenSpare && (await takenSpare.then(() => true, () => false))) ctx = early;
  else {
    if (early) void early.close().catch(() => {});
    ctx = fresh ?? new AudioContext();
    await ctx.resume();
    await ctx.audioWorklet.addModule(workletUrl());
  }
  void prepareRecorder(); // the next recording's context
  const node = new AudioWorkletNode(ctx, "vl-rec", { numberOfOutputs: 0 });
  ctx.createMediaStreamSource(stream).connect(node);
  const sinks = new Set<(c: Float32Array) => void>();
  node.port.onmessage = (e: MessageEvent<Float32Array>) =>
    sinks.forEach((s) => s(e.data));
  return {
    rate: ctx.sampleRate,
    settings: track.getSettings(),
    label: track.label,
    start(onLevel, onBlock, keep = true) {
      const chunks: Float32Array[] = [];
      const sink = (c: Float32Array) => {
        if (keep) chunks.push(c);
        onBlock?.(c.slice(0));
        if (onLevel) {
          let s = 0;
          let clipped = 0;
          for (let i = 0; i < c.length; i++) {
            s += c[i] * c[i];
            if (Math.abs(c[i]) >= fullScale) clipped++;
          }
          onLevel(Math.sqrt(s / c.length), clipped, c.length);
        }
      };
      sinks.add(sink);
      return {
        stop() {
          sinks.delete(sink);
          const out = new Float32Array(
            chunks.reduce((a, c) => a + c.length, 0),
          );
          let o = 0;
          for (const c of chunks) {
            out.set(c, o);
            o += c.length;
          }
          return out;
        },
      };
    },
    close() {
      node.disconnect();
      stream.getTracks().forEach((t) => t.stop());
      void ctx.close();
    },
  };
}
