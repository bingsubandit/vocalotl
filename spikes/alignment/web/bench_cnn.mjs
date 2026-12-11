// usage: node bench_cnn.mjs MODEL_DIR CLIP_PREFIX THROTTLE [runs]   (MODEL_DIR holds align_wasm.wasm cnn.bin classes.json prior.json)
import { createRequire } from 'node:module'; import path from 'node:path'; import fs from 'node:fs'; import { execSync } from 'node:child_process';
import { serve } from './serve.mjs';
const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const [mdir, clipPrefix, throttle = '1', runs = '3'] = process.argv.slice(2);
const here = path.dirname(new URL(import.meta.url).pathname);
const srv = await serve(8124, [here, path.resolve(mdir), path.dirname(path.resolve(clipPrefix))]);
const clip = JSON.parse(fs.readFileSync(clipPrefix + '.json'));
const browser = await chromium.launch(); const page = await browser.newPage();
const cdp = await page.context().newCDPSession(page);
await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(throttle) });
page.on('console', (m) => { if (m.type() === 'error') console.error('page:', m.text()); });
await page.goto('http://localhost:8124/index_cnn.html'); await page.waitForFunction('window.ready');
let peak = 0; const rss = () => { try { return Number(execSync("ps -eo rss,comm | awk '/chrom|headless/ {s+=$1} END {print s}'").toString()) / 1024; } catch { return 0; } };
const base = rss(); const timer = setInterval(() => { peak = Math.max(peak, rss()); }, 100);
const res = [];
for (let i = 0; i < Number(runs); i++) {
  const r = await page.evaluate((a) => window.runBench(a), { wasmUrl: '/align_wasm.wasm', modelUrl: '/cnn.bin', classesUrl: '/classes.json', priorUrl: '/prior.json', audioUrl: '/' + path.basename(clipPrefix) + '.f32', phones: clip.phones, alpha: 0.5, D: 4 });
  const d = []; r.seg.start.forEach((s, k) => { d.push(Math.abs(s - clip.ref_start[k])); d.push(Math.abs(r.seg.end[k] - clip.ref_end[k])); });
  r.within20 = d.filter((x) => x <= 0.0201).length / d.length; r.within40 = d.filter((x) => x <= 0.0401).length / d.length; delete r.seg;
  res.push(r);
}
clearInterval(timer);
console.log(JSON.stringify({ throttle: Number(throttle), baselineRssMB: Math.round(base), peakRssMB_allChromium: Math.round(peak), runs: res.map((r) => ({ ...r, load_ms: Math.round(r.load_ms), posteriors_ms: Math.round(r.posteriors_ms), viterbi_ms: Math.round(r.viterbi_ms) })) }, null, 1));
await browser.close(); srv.close();
