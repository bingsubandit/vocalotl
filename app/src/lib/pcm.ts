// Stored recording format: mono, 16 kHz, 16-bit signed integers (the rate the analysis works at, so a recompute sees
// the same samples it would have seen). About 1.9 MB per minute; a passage reading of about a minute is 2 to 2.5 MB.
// Opus through WebCodecs would be about 20 times smaller but is lossy, so a recompute would not see the original
// samples, and support is uneven (Safari, Firefox); Int16 keeps the numbers reproducible and works everywhere.
export const STORE_RATE = 16000;

/// Float samples (-1..1) to Int16 with clipping.
export function toInt16(x: Float32Array): Int16Array {
  const out = new Int16Array(x.length);
  for (let i = 0; i < x.length; i++) {
    const v = Math.max(-1, Math.min(1, x[i]));
    out[i] = Math.round(v < 0 ? v * 32768 : v * 32767);
  }
  return out;
}

export function fromInt16(x: Int16Array): Float32Array {
  const out = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) out[i] = x[i] / 32768;
  return out;
}

/// Peak of the absolute value in `n` equal bins, scaled so the loudest bin is 1 (a quiet recording stays visible).
export function peaks(x: Int16Array, n: number): number[] {
  const out = new Array<number>(n).fill(0);
  if (!x.length) return out;
  let max = 0;
  for (let b = 0; b < n; b++) {
    const a = Math.floor((b * x.length) / n);
    const e = Math.max(a + 1, Math.floor(((b + 1) * x.length) / n));
    let m = 0;
    for (let i = a; i < e && i < x.length; i++) {
      const v = Math.abs(x[i]);
      if (v > m) m = v;
    }
    out[b] = m;
    if (m > max) max = m;
  }
  return max > 0 ? out.map((v) => v / max) : out;
}

/// A 16-bit mono PCM WAV file, for the audio element.
export function encodeWav(x: Int16Array, rate = STORE_RATE): Uint8Array {
  const n = x.length * 2;
  const buf = new ArrayBuffer(44 + n);
  const v = new DataView(buf);
  const tag = (o: number, s: string) =>
    [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  tag(0, 'RIFF');
  v.setUint32(4, 36 + n, true);
  tag(8, 'WAVE');
  tag(12, 'fmt ');
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  tag(36, 'data');
  v.setUint32(40, n, true);
  for (let i = 0; i < x.length; i++) v.setInt16(44 + i * 2, x[i], true);
  return new Uint8Array(buf);
}

export function toBase64(x: Int16Array): string {
  const b = new Uint8Array(x.buffer, x.byteOffset, x.byteLength);
  let s = '';
  for (let i = 0; i < b.length; i += 0x8000)
    s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
}

export function fromBase64(s: string): Int16Array {
  const bin = atob(s);
  const b = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i);
  return new Int16Array(b.buffer, 0, b.length >> 1);
}

export function formatBytes(n: number): string {
  if (n < 1024 * 1024) return `${Math.max(1, Math.round(n / 1024))} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}
