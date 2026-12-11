// usage: node bench.mjs MODEL_FILE CLIP_PREFIX THREADS THROTTLE [runs]
// Serves web/ + the model/clip dirs, drives headless Chromium via Playwright, prints JSON timings and RSS.
import { createRequire } from 'node:module'; import path from 'node:path'; import fs from 'node:fs'; import { execSync } from 'node:child_process';
import { serve } from './serve.mjs';
const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const [model, clipPrefix, threads = '1', throttle = '1', runs = '3'] = process.argv.slice(2);
const here = path.dirname(new URL(import.meta.url).pathname);
const srv = await serve(8123, [here, path.dirname(path.resolve(model)), path.dirname(path.resolve(clipPrefix))]);
const clip = JSON.parse(fs.readFileSync(clipPrefix + '.json'));
const browser = await chromium.launch(); const page = await browser.newPage();
const cdp = await page.context().newCDPSession(page);
await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(throttle) });
page.on('console', (m) => { if (m.type() === 'error') console.error('page:', m.text()); });
await page.goto('http://localhost:8123/index.html'); await page.waitForFunction('window.ready');
let peak = 0; const rss = () => { try { return Number(execSync("ps -eo rss,comm | awk '/chrom|headless/ {s+=$1} END {print s}'").toString()) / 1024; } catch { return 0; } };
const timer = setInterval(() => { peak = Math.max(peak, rss()); }, 200);
const res = [];
for (let i = 0; i < Number(runs); i++) {
  const r = await page.evaluate((a) => window.runBench(a), { modelUrl: '/' + path.basename(model), audioUrl: '/' + path.basename(clipPrefix) + '.f32', tokens: clip.tokens, threads: Number(threads) });
  // accuracy of this run against the reference
  const d = []; r.seg.start.forEach((s, k) => { d.push(Math.abs(s - clip.ref_start[k])); d.push(Math.abs(r.seg.end[k] - clip.ref_end[k])); });
  r.within20 = d.filter((x) => x <= 0.0201).length / d.length; r.within40 = d.filter((x) => x <= 0.0401).length / d.length; delete r.seg;
  res.push(r);
}
clearInterval(timer);
console.log(JSON.stringify({ model: path.basename(model), threads: Number(threads), throttle: Number(throttle), peakRssMB_allChromium: Math.round(peak), runs: res.map((r) => ({ ...r, fetch_ms: Math.round(r.fetch_ms), create_ms: Math.round(r.create_ms), infer_ms: Math.round(r.infer_ms), viterbi_ms: Math.round(r.viterbi_ms) })) }, null, 1));
await browser.close(); srv.close();
