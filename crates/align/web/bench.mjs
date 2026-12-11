// usage: node bench.mjs MODEL_DIR CLIP_PREFIX THROTTLE [runs]
//   MODEL_DIR holds vocalotl_align.wasm and align.bin; CLIP_PREFIX.f32 / .json come from train/make_clip.py
import { createRequire } from 'node:module'; import path from 'node:path'; import fs from 'node:fs'; import { execSync } from 'node:child_process';
import { serve } from './serve.mjs';
const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const [mdir, clipPrefix, throttle = '1', runs = '3'] = process.argv.slice(2);
const here = path.dirname(new URL(import.meta.url).pathname);
const srv = await serve(8125, [here, path.resolve(mdir), path.dirname(path.resolve(clipPrefix))]);
const clip = JSON.parse(fs.readFileSync(clipPrefix + '.json'));
const browser = await chromium.launch(); const page = await browser.newPage();
const cdp = await page.context().newCDPSession(page);
await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(throttle) });
page.on('console', (m) => { if (m.type() === 'error') console.error('page:', m.text()); });
await page.goto('http://localhost:8125/bench.html'); await page.waitForFunction('window.ready');
let peak = 0; const rss = () => { try { return Number(execSync("ps -eo rss,comm | awk '/chrom|headless/ {s+=$1} END {print s}'").toString()) / 1024; } catch { return 0; } };
const base = rss(); const timer = setInterval(() => { peak = Math.max(peak, rss()); }, 100);
const res = [];
for (let i = 0; i < Number(runs); i++) {
  const r = await page.evaluate((a) => window.runBench(a), { wasmUrl: '/vocalotl_align.wasm', modelUrl: '/align.bin', audioUrl: '/' + path.basename(clipPrefix) + '.f32', strictGraph: clip.strict_graph, wordGraph: clip.word_graph, alpha: clip.alpha, d: clip.d, robust: clip.robust });
  const acc = (segs) => { const d = []; segs.forEach((s) => { const k = s.word; d.push(Math.abs(s.start - clip.ref_start[k])); d.push(Math.abs(s.end - clip.ref_end[k])); }); return [d.filter((v) => v <= 0.0201).length / d.length, d.filter((v) => v <= 0.0401).length / d.length]; };
  r.strict_within20_40 = acc(r.out.strict.segs); r.words_found = r.out.robust.visits.length; r.n_words = clip.word_graph.length;
  for (const k of Object.keys(r.out)) { delete r.out[k].segs; delete r.out[k].visits; }
  res.push(r);
}
clearInterval(timer);
const rd = (v) => Math.round(v * 10) / 10;
console.log(JSON.stringify({ throttle: Number(throttle), baselineRssMB: Math.round(base), peakRssMB_allChromium: Math.round(peak), runs: res.map((r) => ({ audioSec: r.audioSec, wasmBytes: r.wasmBytes, modelBytes: r.modelBytes, load_ms: rd(r.load_ms), posteriors_ms: rd(r.posteriors_ms), strict: r.out.strict, robust: r.out.robust, wasmMemoryMB: rd(r.wasmMemoryMB), jsHeapMB: rd(r.jsHeapMB), strict_within20_40: r.strict_within20_40, words_found: r.words_found, n_words: r.n_words })) }, null, 1));
await browser.close(); srv.close();
