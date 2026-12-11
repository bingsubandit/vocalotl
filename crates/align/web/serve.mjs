// Static server for the bench. COOP/COEP headers on so SharedArrayBuffer (multi-thread wasm) can be tested.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const root = process.argv[2] || '.', extra = JSON.parse(process.argv[4] || '{}');
const mime = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm', '.html': 'text/html', '.json': 'application/json' };
export function serve(port, dirs) {
  return new Promise((res) => {
    const s = http.createServer((q, r) => {
      const u = decodeURIComponent(q.url.split('?')[0]);
      for (const d of dirs) { const f = path.join(d, u === '/' ? 'index.html' : u); if (f.startsWith(d) && fs.existsSync(f) && fs.statSync(f).isFile()) {
        r.writeHead(200, { 'content-type': mime[path.extname(f)] || 'application/octet-stream', 'cross-origin-opener-policy': 'same-origin', 'cross-origin-embedder-policy': 'require-corp', 'content-length': fs.statSync(f).size });
        return fs.createReadStream(f).pipe(r); } }
      r.writeHead(404); r.end();
    }).listen(port, () => res(s));
  });
}
