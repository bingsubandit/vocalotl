// Which reference clips the site deploys. The release `clips-v2` holds a clip for every speaker chosen by data/clips/select.py,
// including speakers later excluded from the reference table (data/validation/exclusions.json). The app only plays the clips that
// reference.json names, so the build keeps exactly those: `pruneClips` deletes the rest from the working copy (never from the
// release) and `compareClips` is the check that both sets are equal.
import fs from 'node:fs';
import path from 'node:path';

export const CLIP_FORMATS = { webm: 'webm', m4a: 'm4a' };

/** Clip names that reference.json refers to (its `clip` column, '' = no clip). */
export function referencedClips(reference) {
  return new Set(reference.clip.filter((c) => c !== ''));
}

/** Differences between the referenced names and the file names (without extension) found in one format folder. */
export function compareClips(referenced, deployed) {
  const have = new Set(deployed);
  return {
    unreferenced: [...have].filter((n) => !referenced.has(n)).sort(),
    missing: [...referenced].filter((n) => !have.has(n)).sort(),
  };
}

function listClips(dir, ext) {
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith(`.${ext}`))
    .map((f) => f.slice(0, -ext.length - 1));
}

/** Check (and with `prune`, first delete the unreferenced clips of) `<clipsDir>/<format>/`. Returns a report per format. */
export function checkClips(clipsDir, reference, { prune = false } = {}) {
  const referenced = referencedClips(reference);
  const report = {};
  for (const [dir, ext] of Object.entries(CLIP_FORMATS)) {
    const folder = path.join(clipsDir, dir);
    let { unreferenced, missing } = compareClips(referenced, listClips(folder, ext));
    const removed = prune ? unreferenced : [];
    for (const n of removed) fs.rmSync(path.join(folder, `${n}.${ext}`));
    if (prune) unreferenced = [];
    report[dir] = { referenced: referenced.size, removed: removed.length, unreferenced, missing };
  }
  return report;
}

if (process.argv[1] === new URL(import.meta.url).pathname) {
  // node scripts/clips.mjs prune [clipsDir]   delete unreferenced clips, then check
  // node scripts/clips.mjs check [clipsDir]   check only (for example dist/clips)
  const [mode = 'check', dir] = process.argv.slice(2);
  const root = path.resolve(import.meta.dirname, '..');
  const clipsDir = path.resolve(dir ?? path.join(root, 'public/clips'));
  const reference = JSON.parse(fs.readFileSync(path.join(root, 'public/data/reference.json'), 'utf8'));
  const report = checkClips(clipsDir, reference, { prune: mode === 'prune' });
  let bad = false;
  for (const [fmt, r] of Object.entries(report)) {
    console.log(`clips/${fmt}: ${r.referenced} referenced, ${r.removed} unreferenced removed, ${r.unreferenced.length} unreferenced left, ${r.missing.length} missing`);
    if (r.unreferenced.length || r.missing.length) bad = true;
  }
  if (bad) {
    for (const [fmt, r] of Object.entries(report))
      console.error(`clips/${fmt}: unreferenced ${r.unreferenced.slice(0, 5).join(', ')}; missing ${r.missing.slice(0, 5).join(', ')}`);
    console.error('clips: deployed clips and reference.json differ');
    process.exit(1);
  }
}
