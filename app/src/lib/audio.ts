// Decoding of uploaded files to mono float samples at the file's own rate.
export interface Pcm {
  samples: Float32Array;
  rate: number;
}

/// Mix channels down to mono (mean).
export function toMono(channels: Float32Array[]): Float32Array {
  if (channels.length === 1) return channels[0];
  const out = new Float32Array(channels[0].length);
  for (const c of channels)
    for (let i = 0; i < out.length; i++) out[i] += c[i] / channels.length;
  return out;
}

/// WAV (PCM 8/16/24/32 bit or float32) parser, no browser codec needed; other formats go through decodeAudioData.
export function parseWav(buf: ArrayBuffer): Pcm | null {
  const v = new DataView(buf);
  const tag = (o: number) =>
    String.fromCharCode(
      v.getUint8(o),
      v.getUint8(o + 1),
      v.getUint8(o + 2),
      v.getUint8(o + 3),
    );
  if (buf.byteLength < 44 || tag(0) !== 'RIFF' || tag(8) !== 'WAVE')
    return null;
  let o = 12;
  let fmt: { format: number; ch: number; rate: number; bits: number } | null =
    null;
  while (o + 8 <= buf.byteLength) {
    const id = tag(o);
    const size = v.getUint32(o + 4, true);
    if (id === 'fmt ') {
      fmt = {
        format: v.getUint16(o + 8, true),
        ch: v.getUint16(o + 10, true),
        rate: v.getUint32(o + 12, true),
        bits: v.getUint16(o + 22, true),
      };
    } else if (id === 'data' && fmt) {
      const n = Math.min(size, buf.byteLength - o - 8);
      const bytes = fmt.bits / 8;
      const frames = Math.floor(n / (bytes * fmt.ch));
      const chans = Array.from(
        { length: fmt.ch },
        () => new Float32Array(frames),
      );
      const base = o + 8;
      for (let i = 0; i < frames; i++) {
        for (let c = 0; c < fmt.ch; c++) {
          const p = base + (i * fmt.ch + c) * bytes;
          let x: number;
          if (fmt.format === 3 && fmt.bits === 32) x = v.getFloat32(p, true);
          else if (fmt.bits === 16) x = v.getInt16(p, true) / 32768;
          else if (fmt.bits === 8) x = (v.getUint8(p) - 128) / 128;
          else if (fmt.bits === 24)
            x =
              ((v.getUint8(p) |
                (v.getUint8(p + 1) << 8) |
                (v.getInt8(p + 2) << 16)) as number) / 8388608;
          else if (fmt.bits === 32) x = v.getInt32(p, true) / 2147483648;
          else return null;
          chans[c][i] = x;
        }
      }
      return { samples: toMono(chans), rate: fmt.rate };
    }
    o += 8 + size + (size & 1);
  }
  return null;
}

export async function decodeFile(file: File): Promise<Pcm> {
  const buf = await file.arrayBuffer();
  const wav = parseWav(buf);
  if (wav) return wav;
  const ctx = new AudioContext();
  try {
    const a = await ctx.decodeAudioData(buf);
    return {
      samples: toMono(
        Array.from({ length: a.numberOfChannels }, (_, c) =>
          a.getChannelData(c).slice(),
        ),
      ),
      rate: a.sampleRate,
    };
  } finally {
    void ctx.close();
  }
}
