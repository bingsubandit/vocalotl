// The deployed clip set must equal the clips reference.json names (scripts/clips.mjs, run by pages.yml after prepare-data).
import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { checkClips, compareClips, referencedClips } from '../../scripts/clips.mjs';

const reference = { clip: ['librispeech-1', 'vctk-p225', '', 'librispeech-2'] };

function folder(names: string[]) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'clips-'));
  for (const [fmt, ext] of [['webm', 'webm'], ['m4a', 'm4a']]) {
    fs.mkdirSync(path.join(dir, fmt));
    for (const n of names) fs.writeFileSync(path.join(dir, fmt, `${n}.${ext}`), 'x');
  }
  return dir;
}

describe('deployed clips', () => {
  it('references skip speakers without a clip', () => {
    expect([...referencedClips(reference)].sort()).toEqual(['librispeech-1', 'librispeech-2', 'vctk-p225']);
  });
  it('reports unreferenced and missing clips', () => {
    expect(compareClips(referencedClips(reference), ['librispeech-1', 'librispeech-9'])).toEqual({
      unreferenced: ['librispeech-9'],
      missing: ['librispeech-2', 'vctk-p225'],
    });
  });
  it('pruning removes only the unreferenced clips, in both formats', () => {
    const dir = folder(['librispeech-1', 'vctk-p225', 'librispeech-2', 'librispeech-9']);
    const r = checkClips(dir, reference, { prune: true });
    for (const fmt of ['webm', 'm4a']) {
      expect(r[fmt]).toMatchObject({ removed: 1, unreferenced: [], missing: [] });
      expect(fs.readdirSync(path.join(dir, fmt)).length).toBe(3);
    }
    expect(checkClips(dir, reference).webm.unreferenced).toEqual([]);
  });
  it('without pruning an extra clip stays reported; a missing clip is never hidden', () => {
    const dir = folder(['librispeech-1', 'librispeech-9']);
    const r = checkClips(dir, reference, { prune: true });
    expect(r.webm.missing).toEqual(['librispeech-2', 'vctk-p225']);
    const c = checkClips(folder(['librispeech-1', 'vctk-p225', 'librispeech-2', 'x-1']), reference);
    expect(c.m4a.unreferenced).toEqual(['x-1']);
  });
  it('the real build data: every referenced clip name is well formed', () => {
    const f = path.join(import.meta.dirname, '../../public/data/reference.json');
    if (!fs.existsSync(f)) return;
    const ref = JSON.parse(fs.readFileSync(f, 'utf8'));
    expect(ref.clip.length).toBe(ref.n);
    for (const c of ref.clip) expect(c === '' || /^(librispeech|vctk)-[\w]+$/.test(c)).toBe(true);
    expect(new Set(referencedClips(ref)).size).toBe(ref.clip.filter((c: string) => c !== '').length); // no clip shared by two speakers
  });
});
