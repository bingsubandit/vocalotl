import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { loadDsp } from './dsp';
import { withHeldVoice } from './voicing';
import { CHECK_S, LEAD_S, TAIL_S, VOWEL_S } from './level';

// The sound check was 2.5 s quiet + 4 s "aaah" + 2.5 s quiet (9 s). It is now shorter; the check reads the noise floor
// as the median 20 ms level of its pause frames (crates/dsp/src/checks.rs), so the question is whether the shorter
// pauses give the same floor and the same SNR. Synthetic takes only: a harmonic vowel (about -20 dBFS) in noise.
const OLD = { lead: 2.5, vowel: 4, tail: 2.5 };
const NEW = { lead: LEAD_S, vowel: VOWEL_S, tail: TAIL_S };
/// Smallest step any check threshold uses is 3 dB (agc_rise_db); the floor must agree within 1 dB, a third of it.
const TOL_DB = 1;

class Rng {
  constructor(private s: number) {}
  next() {
    this.s = (Math.imul(this.s, 1664525) + 1013904223) >>> 0;
    return this.s / 2 ** 31 - 1;
  }
}
type Colour = 'white' | 'brown-ish' | 'hum';
function take(
  p: { lead: number; vowel: number; tail: number },
  sr: number,
  noiseDb: number,
  colour: Colour,
  seed: number,
  late = 0,
): Float32Array {
  const g = new Rng(seed);
  const n = Math.round((p.lead + p.vowel + p.tail) * sr);
  const x = new Float32Array(n);
  const nz = 10 ** (noiseDb / 20);
  let lp = 0;
  for (let i = 0; i < n; i++) {
    const t = i / sr;
    let v = nz * 1.7 * g.next(); // uniform +-1 has rms 0.577
    if (colour === 'brown-ish') {
      lp = 0.95 * lp + 0.05 * v;
      v = lp * 4.5;
    }
    if (colour === 'hum') v += nz * 1.2 * Math.sin(2 * Math.PI * 50 * t);
    const v0 = p.lead + late;
    if (t >= v0 && t < p.lead + p.vowel) {
      let h = 0;
      for (let k = 1; k <= 12; k++) h += Math.sin(2 * Math.PI * 150 * k * t) / k;
      v += 0.1 * h;
    }
    x[i] = v;
  }
  return x;
}

describe('sound check length', () => {
  it('is about 2 s of quiet instead of 5 s', () => {
    expect(CHECK_S).toBeCloseTo(LEAD_S + VOWEL_S + TAIL_S, 9);
    expect(LEAD_S + TAIL_S).toBeLessThanOrEqual(2.2);
    expect(CHECK_S).toBeLessThanOrEqual(5.5);
  });

  it('keeps the noise floor and the SNR within 1 dB of the 9 s check', async () => {
    const dsp = await loadDsp(
      readFileSync(resolve(process.cwd(), 'public/data/dsp.wasm')),
    );
    const rows: string[] = [];
    let worstFloor = 0;
    let worstSnr = 0;
    for (const sr of [16000, 48000]) {
      for (const noiseDb of [-70, -60, -50, -40, -30]) {
        for (const colour of ['white', 'brown-ish', 'hum'] as Colour[]) {
          for (const seed of [1, 2, 3]) {
            const late = seed === 3 ? 0.4 : 0; // a late start of "aaah"
            const a = dsp.check(take(OLD, sr, noiseDb, colour, seed, late), sr);
            const b = dsp.check(take(NEW, sr, noiseDb, colour, seed, late), sr);
            const verdict = (r: typeof a) =>
              r.findings.find((f) => f.id === 'noise')?.status;
            expect(a.noise_floor_db).not.toBeNull();
            expect(b.noise_floor_db).not.toBeNull();
            const df = Math.abs(b.noise_floor_db! - a.noise_floor_db!);
            const ds = Math.abs(b.snr_db! - a.snr_db!);
            worstFloor = Math.max(worstFloor, df);
            worstSnr = Math.max(worstSnr, ds);
            expect(df, `${sr} ${noiseDb} ${colour} ${seed}`).toBeLessThanOrEqual(TOL_DB);
            expect(ds).toBeLessThanOrEqual(TOL_DB);
            expect(verdict(b)).toBe(verdict(a));
            if (seed === 1 && sr === 48000)
              rows.push(
                `${String(noiseDb).padStart(4)} dBFS ${colour.padEnd(9)} floor ${a.noise_floor_db!.toFixed(1)} -> ${b.noise_floor_db!.toFixed(1)}  snr ${a.snr_db!.toFixed(1)} -> ${b.snr_db!.toFixed(1)}`,
              );
          }
        }
      }
    }
    console.log(
      `old ${OLD.lead + OLD.tail} s quiet (9 s), new ${LEAD_S + TAIL_S} s quiet (${CHECK_S} s)\n${rows.join('\n')}\nworst |floor diff| ${worstFloor.toFixed(2)} dB, worst |snr diff| ${worstSnr.toFixed(2)} dB`,
    );
  });

  it('still runs every check on the shorter take', async () => {
    const dsp = await loadDsp(
      readFileSync(resolve(process.cwd(), 'public/data/dsp.wasm')),
    );
    const r = dsp.check(take(NEW, 48000, -60, 'white', 1), 48000);
    const status = (id: string) => r.findings.find((f) => f.id === id)?.status;
    for (const id of ['level', 'clipping', 'noise', 'gate', 'agc-release'])
      expect(status(id), id).toBe('pass');
    expect(r.findings.find((f) => f.id === 'voice')).toBeUndefined();
  });
});

describe('voice in the "aaah" window', () => {
  const heldVoice = async (x: Float32Array, sr: number) => {
    const dsp = await loadDsp(
      readFileSync(resolve(process.cwd(), 'public/data/dsp.wasm')),
    );
    const r = withHeldVoice(dsp.check(x, sr), dsp.f0Track(x, sr));
    return r.findings.find((f) => f.id === 'voice-held')!;
  };
  /// Loud steady noise for the whole take, no speech (the B7 case: it used to read "All good").
  const noiseOnly = (sr: number, amp: number) => {
    const g = new Rng(7);
    const x = new Float32Array(Math.round(CHECK_S * sr));
    for (let i = 0; i < x.length; i++) x[i] = amp * g.next();
    return x;
  };

  it('loud steady noise with no speech has no voice', async () => {
    for (const sr of [16000, 48000])
      for (const amp of [0.05, 0.3, 0.9]) {
        const f = await heldVoice(noiseOnly(sr, amp), sr);
        expect(f.status, `${sr} ${amp}`).toBe('suspect');
        expect(f.value).toBeLessThan(0.2);
      }
  });

  it('a held vowel in noise has a voice, also when it starts late', async () => {
    for (const sr of [16000, 48000])
      for (const late of [0, 0.4]) {
        const f = await heldVoice(take(NEW, sr, -50, 'white', 1, late), sr);
        expect(f.status, `${sr} ${late}`).toBe('pass');
      }
  });

  it('a steady tone that is already voiced in the opening quiet part is not a voice', async () => {
    const sr = 16000;
    const x = new Float32Array(Math.round(CHECK_S * sr));
    for (let i = 0; i < x.length; i++) x[i] = 0.05 * Math.sin((2 * Math.PI * 120 * i) / sr);
    expect((await heldVoice(x, sr)).status).toBe('suspect');
  });
});
