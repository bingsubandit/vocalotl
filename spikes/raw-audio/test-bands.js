// Runs the page's pure band-limit and A/B checks on the stored real-device
// pauseBandDb arrays (device-results/*.json). No browser needed: the pure code
// sits between the <pure-analysis> markers in index.html and is evaluated here.
const fs = require('fs'),
  path = require('path'),
  vm = require('vm');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const m = html.match(/\/\/ <pure-analysis>([\s\S]*?)\/\/ <\/pure-analysis>/);
if (!m) throw new Error('pure-analysis block not found');
const ctx = {};
vm.createContext(ctx);
vm.runInContext(
  m[1] + ';this.bandFindings=bandFindings;this.abCompare=abCompare',
  ctx,
);
const dir = path.join(__dirname, 'device-results');
// expected: [file suffix, bandlimit status, voice-isolation flagged]
const want = [
  ['mac-chrome158-raw.json', 'pass', false],
  ['mac-chrome158-raw-voiceisolation.json', 'pass', false],
  ['mac-safari26.6-raw.json', 'pass', false],
  ['mac-chrome158-defaults.json', 'suspect', false],
  ['iphone-ios18.7-safari-raw-voiceisolation.json', 'suspect', true],
  ['iphone-ios18.7-safari-raw-standard.json', 'pass', false],
];
let bad = 0;
for (const [f, bl, vi] of want) {
  const r = JSON.parse(
    fs.readFileSync(path.join(dir, '2026-12-12-' + f), 'utf8'),
  );
  const out = ctx.bandFindings(
    r.analysis.pauseBandDb,
    r.analysis.sampleRateAnalysed,
  );
  const b = out.find((x) => x.id === 'bandlimit').status,
    v = out.some((x) => x.id === 'voice-isolation');
  const ok = b === bl && v === vi;
  if (!ok) bad++;
  console.log(
    `${ok ? 'ok  ' : 'FAIL'} ${f}: bandlimit=${b} voice-isolation=${v}\n     ${out[0].text}`,
  );
}
// A/B: Safari's default floor is higher than raw (stored report, floor only)
const sa = JSON.parse(
  fs.readFileSync(path.join(dir, '2026-12-12-mac-safari26.6-raw.json'), 'utf8'),
).ab;
const ab = ctx.abCompare(sa.raw, sa.defaults);
const abOk = ab.differ && /HIGHER/.test(ab.text);
if (!abOk) bad++;
console.log(`${abOk ? 'ok  ' : 'FAIL'} ab safari: ${ab.text}`);
const ab2 = ctx.abCompare(
  { floorDb: -59.1, hfDb: -62 },
  { floorDb: -62, hfDb: -120 },
);
const ab2Ok = ab2.differ && /less energy above 10 kHz/.test(ab2.text);
if (!ab2Ok) bad++;
console.log(
  `${ab2Ok ? 'ok  ' : 'FAIL'} ab chrome (floor 2.9 dB, highs 58 dB): ${ab2.text}`,
);
process.exit(bad ? 1 : 0);
