// Writes public/THIRD-PARTY-NOTICES.txt: the licence texts the site must carry (production npm packages, Outfit OFL,
// CMUdict) and the CC BY credits for the corpora behind the reference clips. Run by prepare-data.mjs.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const app = path.join(here, '..');
const read = (p) => fs.readFileSync(p, 'utf8').trim();

const dirs = execFileSync('npm', ['ls', '--omit=dev', '--all', '--parseable'], {
  cwd: app,
  encoding: 'utf8',
  maxBuffer: 1 << 26,
})
  .split('\n')
  .filter((d) => d.includes('node_modules'));
const pkgs = new Map();
for (const d of dirs) {
  const j = JSON.parse(read(path.join(d, 'package.json')));
  if (j.name.startsWith('@types/')) continue; // types only, not in the bundle
  const file = fs
    .readdirSync(d)
    .find((f) => /^(licen[cs]e|copying)(\.|$)/i.test(f));
  pkgs.set(`${j.name}@${j.version}`, {
    license: typeof j.license === 'string' ? j.license : 'see text',
    text: file ? read(path.join(d, file)) : null,
  });
}

const rule = '='.repeat(78);
const out = [
  'THIRD-PARTY NOTICES for Vocalotl',
  '',
  'Vocalotl itself is MIT-licensed (Copyright (c) 2026 Vocalotl contributors).',
  'This file carries the notices that third-party material in the site requires.',
  'Full inventory: docs/assets-inventory.md in the source repository.',
  '',
  rule,
  'REFERENCE VOICES (CC BY 4.0)',
  rule,
  'The playable reference clips and the reference-speaker table are made from',
  '  - LibriSpeech ASR corpus: Panayotov, Chen, Povey, Khudanpur (2015), openslr.org/12, CC BY 4.0.',
  '  - CSTR VCTK Corpus 0.92: Yamagishi, Veaux, MacDonald (2019), University of Edinburgh,',
  '    doi.org/10.7488/ds/2645, CC BY 4.0.',
  'Licence: https://creativecommons.org/licenses/by/4.0/',
  'Changes made: one clip per speaker (up to 15 s: one utterance, or consecutive utterances of the',
  'speaker joined with 0.3 s gaps), loudness-normalised (EBU R128, -18 LUFS), mono, re-encoded to',
  'Opus (WebM) and AAC (MP4) at 24 kbit/s. The aligner model was trained on LibriSpeech with other',
  'open data (see docs/assets-inventory.md), using phone labels we made with Montreal Forced Aligner',
  '(MIT) and its english_us_arpa v3.0.0 acoustic model and dictionary (McAuliffe and Sonderegger',
  '2024, CC BY 4.0); the labels are published under CC BY 4.0. The vowel norms and the speaker',
  'table are measurements derived from these corpora. The female and male labels are those of the corpora metadata.',
  'The perception model (data/m3_model.json) holds aggregate statistics (class means and covariances,',
  'no per-speaker values) measured on LibriSpeech, VCTK and Common Voice English (CC0-1.0).',
  'The licensors do not endorse Vocalotl.',
  '',
  rule,
  'READING TEXTS',
  rule,
  '  - Rainbow: the first paragraph of the Rainbow Passage (Fairbanks, 1960).',
  '  - North Wind: "The North Wind and the Sun", in the wording of George Fyler Townsend, Three Hundred',
  '    Aesop\'s Fables (1867), Project Gutenberg eBook #21. Public domain; the moral is left out.',
  '  - Bakery and Storm: written for Vocalotl, MIT licence with the rest of the source.',
  '',
  rule,
  'CMU PRONOUNCING DICTIONARY (pronunciations in the passage word graph)',
  rule,
  read(path.join(here, 'notices/CMUdict-LICENSE.txt')),
  '',
  rule,
  'OUTFIT FONT (SIL Open Font License 1.1)',
  rule,
  read(path.join(app, 'src/assets/fonts/OFL-Outfit.txt')),
  '',
  rule,
  `NPM PACKAGES IN THE APP BUNDLE (${pkgs.size})`,
  rule,
];
for (const [name, p] of [...pkgs].sort(([a], [b]) => a.localeCompare(b))) {
  out.push(
    '',
    `--- ${name} (${p.license})`,
    p.text ??
      '(the package ships no licence file; its package.json declares the licence named above)',
  );
}
fs.mkdirSync(path.join(app, 'public'), { recursive: true });
fs.writeFileSync(
  path.join(app, 'public/THIRD-PARTY-NOTICES.txt'),
  out.join('\n') + '\n',
);
console.log(`THIRD-PARTY-NOTICES.txt: ${pkgs.size} packages`);
