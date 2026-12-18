// Copies the WASM modules and data the app needs into public/data (gitignored) and builds the reference-speaker table.
// The dsp WASM is built from source first: (cd ../crates/dsp && cargo build --release --target wasm32-unknown-unknown).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { readDspThresholds } from './dsp-thresholds.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '../..');
const out = path.join(here, '../public/data');
fs.mkdirSync(out, { recursive: true });

const copy = (from, to) => {
  const src = path.join(root, from);
  if (!fs.existsSync(src)) {
    throw new Error(
      `missing ${from}. Build the dsp crate first: (cd crates/dsp && cargo build --release --target wasm32-unknown-unknown)`,
    );
  }
  fs.copyFileSync(src, path.join(out, to));
};
copy(
  'crates/dsp/target/wasm32-unknown-unknown/release/vocalotl_dsp.wasm',
  'dsp.wasm',
);
fs.writeFileSync(
  path.join(out, 'thresholds.json'),
  JSON.stringify(readDspThresholds(root)),
);
copy('crates/align/models/vocalotl_align.wasm', 'align.wasm');
copy('crates/align/models/align.bin', 'align.bin');
// Every passage (crates/align/data/passages.json): its text and its word graph (train/make_passage_graphs.py).
copy('crates/align/data/passages.json', 'passages.json');
for (const p of JSON.parse(
  fs.readFileSync(path.join(root, 'crates/align/data/passages.json'), 'utf8'),
).passages) {
  copy(`crates/align/data/${p.graph}`, p.graph);
  copy(`crates/align/data/${p.text}`, p.text);
}
// M3c: the frozen voice-quality model (aggregates only), written by bench/m3/export_app.py and committed.
copy('bench/m3/m3_model.json', 'm3_model.json');

// Reference speakers: DEV-FOLD speakers only (folds 0 to 4 of data/splits/m3_speakers.json). The locked test fold
// ('test') never enters the app. Speaker ids are not carried; only the label of the corpus metadata, F0 and scale.
const split = JSON.parse(
  fs.readFileSync(path.join(root, 'data/splits/m3_speakers.json'), 'utf8'),
);
// Speakers with more than one voice under one id are excluded everywhere (data/validation/exclusions.json, fold 'excluded').
const excluded = new Set(
  Object.keys(
    JSON.parse(
      fs.readFileSync(
        path.join(root, 'data/validation/exclusions.json'),
        'utf8',
      ),
    ).speakers,
  ),
);
const dev = new Map();
for (const s of split.speakers) {
  const key = `${s.corpus}/${s.speaker}`;
  if (s.fold !== 'test' && s.fold !== 'excluded' && !excluded.has(key))
    dev.set(key, s.label);
}
// Playable clips: the speakers chosen by data/clips/select.py (rules in data/clips/README.md). A speaker without a clip gets ''.
const clipsOf = JSON.parse(
  fs.readFileSync(path.join(root, 'data/clips/selection.v2.json'), 'utf8'),
).clips;
const f0 = [],
  scale = [],
  lo = [],
  hi = [],
  label = [],
  corpus = [],
  clip = [],
  dur = [];
const corpusName = { librispeech: 'LibriSpeech', vctk: 'VCTK' };
let nTest = 0;
for (const file of ['librispeech', 'vctk']) {
  // Method 2 reference tables (fuse scale). No fallback to v1: a v1 table would mix methods in reference.json.
  const table = path.join(root, `data/cues/${file}.speakers.v3.jsonl`);
  if (!fs.existsSync(table))
    throw new Error(
      `prepare-data: missing ${path.relative(root, table)}. The method-2 reference tables (data/cues/*.speakers.v3.jsonl) must be built first; refusing to fall back to v1.`,
    );
  const text = fs.readFileSync(table, 'utf8');
  for (const line of text.split('\n')) {
    if (!line.trim()) continue;
    const r = JSON.parse(line);
    if (r.status !== 'ok') continue;
    const key = `${r.corpus}/${r.speaker}`;
    if (!dev.has(key)) {
      nTest++;
      continue;
    }
    const c = r.cues;
    if (!Number.isFinite(c.f0_median_hz) || !Number.isFinite(c.scale)) continue;
    f0.push(+c.f0_median_hz.toFixed(2));
    scale.push(+c.scale.toFixed(4));
    lo.push(+c.scale_ci95[0].toFixed(4));
    hi.push(+c.scale_ci95[1].toFixed(4));
    label.push(dev.get(key));
    corpus.push(corpusName[r.corpus]);
    dur.push(clipsOf[key]?.dur_s ?? 0);
    clip.push(clipsOf[key] ? `${r.corpus}-${r.speaker}` : '');
  }
}
fs.writeFileSync(
  path.join(out, 'reference.json'),
  JSON.stringify({
    schema: 'vocalotl-reference/1',
    source:
      'data/cues/*.speakers.v3.jsonl, dev folds of data/splits/m3_speakers.json',
    labels:
      'corpus metadata label (LibriSpeech SPEAKERS.TXT, VCTK speaker-info), not self-identification',
    n: f0.length,
    f0,
    scale,
    lo,
    hi,
    label,
    corpus,
    clip,
    dur,
  }),
);
console.log(
  `reference.json: ${f0.length} dev-fold speakers (${nTest} locked-test or unlisted speakers left out)`,
);

await import('./notices.mjs');
