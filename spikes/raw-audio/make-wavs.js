// Generates synthetic 10 s test WAVs (48 kHz mono 16-bit): one clean, three "processed" variants.
const fs = require('fs'),
  path = require('path');
const SR = 48000,
  N = SR * 10;
let seed = 12345;
const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32;
const gauss = () =>
  Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
const dbAmp = (d) => 10 ** (d / 20);

function clean() {
  const x = new Float64Array(N);
  for (let i = 0; i < N; i++) {
    const t = i / SR;
    x[i] = gauss() * dbAmp(-58); // room/mic noise floor
    if (t >= 2 && t < 7) {
      const u = (t - 2) / 5,
        lvl = -42 + 27 * Math.sin(Math.PI * u); // soft -> loud (-15 dB) -> soft
      let s = 0;
      for (let h = 1; h <= 20; h++)
        s += Math.sin(2 * Math.PI * 200 * h * t) / h;
      x[i] += s * dbAmp(lvl) * 0.5;
    }
  }
  return x;
}
function agc(x) {
  // feedback AGC: target -20 dBFS RMS, fast attack, slow release (about 4 dB/s), max +30 dB
  const y = new Float64Array(x.length);
  let g = 1,
    env = 1e-4;
  for (let i = 0; i < x.length; i++) {
    y[i] = x[i] * g;
    const a = Math.abs(y[i]);
    env += (a > env ? 0.01 : 0.00005) * (a - env);
    const want = (dbAmp(-20) * 0.8) / Math.max(env, 1e-6);
    g *= want < g ? 1 - 1e-3 : 1 + 1e-5;
    g = Math.min(g, dbAmp(30));
  }
  return y;
}
function gate(x) {
  // hard noise gate: frames under -50 dBFS RMS zeroed, 100 ms hold
  const y = Float64Array.from(x),
    fl = 480,
    hold = 5;
  let open = 0;
  for (let f = 0; f + fl <= x.length; f += fl) {
    let s = 0;
    for (let i = 0; i < fl; i++) s += x[f + i] ** 2;
    if (10 * Math.log10(s / fl) > -50) open = hold;
    else open = Math.max(0, open - 1);
    if (!open) for (let i = 0; i < fl; i++) y[f + i] = 0;
  }
  return y;
}
function lowpass(x, fc, stages = 4) {
  // cascaded RBJ biquad lowpass (simulates 8 kHz resample / 4 kHz band limit)
  let y = x;
  for (let s = 0; s < stages; s++) {
    const w = (2 * Math.PI * fc) / SR,
      al = Math.sin(w) / (2 * 0.7071),
      c = Math.cos(w);
    const b0 = (1 - c) / 2,
      b1 = 1 - c,
      b2 = b0,
      a0 = 1 + al,
      a1 = -2 * c,
      a2 = 1 - al;
    const o = new Float64Array(y.length);
    let x1 = 0,
      x2 = 0,
      y1 = 0,
      y2 = 0;
    for (let i = 0; i < y.length; i++) {
      const v = (b0 * y[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0;
      x2 = x1;
      x1 = y[i];
      y2 = y1;
      y1 = v;
      o[i] = v;
    }
    y = o;
  }
  return y;
}
function writeWav(file, x) {
  const b = Buffer.alloc(44 + x.length * 2);
  b.write('RIFF', 0);
  b.writeUInt32LE(36 + x.length * 2, 4);
  b.write('WAVEfmt ', 8);
  b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20);
  b.writeUInt16LE(1, 22);
  b.writeUInt32LE(SR, 24);
  b.writeUInt32LE(SR * 2, 28);
  b.writeUInt16LE(2, 32);
  b.writeUInt16LE(16, 34);
  b.write('data', 36);
  b.writeUInt32LE(x.length * 2, 40);
  for (let i = 0; i < x.length; i++)
    b.writeInt16LE(
      Math.round(Math.max(-1, Math.min(1, x[i])) * 32767),
      44 + 2 * i,
    );
  fs.writeFileSync(file, b);
}
module.exports = function make(dir) {
  fs.mkdirSync(dir, { recursive: true });
  const c = clean(),
    out = {};
  const v = {
    clean: c,
    agc: agc(c),
    gate: gate(c),
    lowpass: lowpass(c, 3800, 8),
  };
  for (const [k, x] of Object.entries(v)) {
    out[k] = path.join(dir, k + '.wav');
    writeWav(out[k], x);
  }
  return out;
};
if (require.main === module)
  console.log(module.exports(process.argv[2] || 'wavs'));
