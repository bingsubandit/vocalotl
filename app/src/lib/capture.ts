// Raw microphone capture: echo cancellation, noise suppression and automatic gain are all asked off (and Voice
// Isolation where the browser knows the constraint). Samples arrive from an AudioWorklet at the context's rate.
export const REQUESTED = {
  echoCancellation: false,
  noiseSuppression: false,
  autoGainControl: false,
} as const;

const WORKLET = `class R extends AudioWorkletProcessor{process(i){const c=i[0][0];if(c)this.port.postMessage(c.slice(0));return true}}registerProcessor('vl-rec',R);`;

export interface Recorder {
  /// Stop and return everything recorded since start.
  stop(): Float32Array;
}
export interface Mic {
  rate: number;
  settings: MediaTrackSettings;
  label: string;
  start(onLevel?: (rms: number) => void): Recorder;
  close(): void;
}

export async function openMic(): Promise<Mic> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported');
  const supported = navigator.mediaDevices.getSupportedConstraints() as Record<
    string,
    boolean
  >;
  const audio: Record<string, unknown> = { ...REQUESTED, channelCount: 1 };
  if (supported.voiceIsolation) audio.voiceIsolation = false;
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: audio as MediaTrackConstraints,
  });
  const track = stream.getAudioTracks()[0];
  const ctx = new AudioContext();
  await ctx.resume();
  const url = URL.createObjectURL(
    new Blob([WORKLET], { type: 'text/javascript' }),
  );
  await ctx.audioWorklet.addModule(url);
  URL.revokeObjectURL(url);
  const node = new AudioWorkletNode(ctx, 'vl-rec', { numberOfOutputs: 0 });
  ctx.createMediaStreamSource(stream).connect(node);
  const sinks = new Set<(c: Float32Array) => void>();
  node.port.onmessage = (e: MessageEvent<Float32Array>) =>
    sinks.forEach((s) => s(e.data));
  return {
    rate: ctx.sampleRate,
    settings: track.getSettings(),
    label: track.label,
    start(onLevel) {
      const chunks: Float32Array[] = [];
      const sink = (c: Float32Array) => {
        chunks.push(c);
        if (onLevel) {
          let s = 0;
          for (let i = 0; i < c.length; i++) s += c[i] * c[i];
          onLevel(Math.sqrt(s / c.length));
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
