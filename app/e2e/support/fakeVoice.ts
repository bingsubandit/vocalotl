// Synthetic microphone for the practice specs: getUserMedia returns a stream from a Web Audio oscillator with 8 harmonics,
// whose pitch the test sets (0 = silence), so the pitch the app should read is known. Same constraints path as a real
// microphone (the app reads the stream through an AudioWorklet).
import type { Page } from '@playwright/test';

export interface Voice {
  /** Set the pitch now (Hz); 0 is silence. */
  set(hz: number): Promise<void>;
  /** A pitch for exactly `ms` (scheduled on the audio clock, no timer jitter), then back to `back`. */
  blip(hz: number, ms: number, back: number): Promise<void>;
  /** Play a pitch for `ms`, then the next. Resolves when the last one has ended. */
  play(steps: [number, number][]): Promise<void>;
}

export async function installFakeVoice(page: Page): Promise<Voice> {
  await page.addInitScript(() => {
    const md = navigator.mediaDevices;
    const orig = md.getUserMedia.bind(md);
    const w = window as unknown as { __voice: { set(hz: number): void; blip(hz: number, ms: number, back: number): void }; __mics: number };
    w.__mics = 0;
    md.getUserMedia = async (c) => {
      if (!c || !c.audio) return orig(c);
      w.__mics++;
      const ctx = new AudioContext();
      await ctx.resume();
      const n = 8;
      const real = new Float32Array(n + 1);
      const imag = new Float32Array(n + 1);
      for (let k = 1; k <= n; k++) imag[k] = 1 / k;
      const osc = ctx.createOscillator();
      osc.setPeriodicWave(ctx.createPeriodicWave(real, imag));
      osc.frequency.value = 190;
      const gain = ctx.createGain();
      gain.gain.value = 0;
      const dest = ctx.createMediaStreamDestination();
      osc.connect(gain).connect(dest);
      osc.start();
      w.__voice = {
        set(hz: number) {
          const t = ctx.currentTime;
          if (hz > 0) {
            osc.frequency.setValueAtTime(hz, t);
            gain.gain.setValueAtTime(0.2, t);
          } else gain.gain.setValueAtTime(0, t);
        },
        blip(hz: number, ms: number, back: number) {
          const t = ctx.currentTime;
          osc.frequency.setValueAtTime(hz, t);
          osc.frequency.setValueAtTime(back, t + ms / 1000);
        },
      };
      return dest.stream;
    };
  });
  const set = (hz: number) =>
    page.evaluate((h) => (window as unknown as { __voice: { set(h: number): void } }).__voice.set(h), hz);
  return {
    set,
    blip: (hz, ms, back) =>
      page.evaluate(([h, m, b]) => (window as unknown as { __voice: { blip(h: number, m: number, b: number): void } }).__voice.blip(h, m, b), [hz, ms, back]),
    async play(steps) {
      for (const [hz, ms] of steps) {
        await set(hz);
        await page.waitForTimeout(ms);
      }
    },
  };
}

/// A short WAV (mono, 16 kHz, 16-bit) of a tone, to stand in for a reference clip.
export function wavTone(hz = 190, seconds = 1): Buffer {
  const rate = 16000;
  const n = Math.round(rate * seconds);
  const b = Buffer.alloc(44 + 2 * n);
  b.write('RIFF', 0);
  b.writeUInt32LE(36 + 2 * n, 4);
  b.write('WAVEfmt ', 8);
  b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20);
  b.writeUInt16LE(1, 22);
  b.writeUInt32LE(rate, 24);
  b.writeUInt32LE(rate * 2, 28);
  b.writeUInt16LE(2, 32);
  b.writeUInt16LE(16, 34);
  b.write('data', 36);
  b.writeUInt32LE(2 * n, 40);
  for (let i = 0; i < n; i++) b.writeInt16LE(Math.round(8000 * Math.sin((2 * Math.PI * hz * i) / rate)), 44 + 2 * i);
  return b;
}
