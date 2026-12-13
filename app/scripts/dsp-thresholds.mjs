// The audio-check limits the live level meter must agree with, read from the dsp crate's own constants
// (crates/dsp/src/checks.rs QUIET_DBFS and CLIP_FRAC_LIMIT, crates/dsp/src/cues.rs clip_fraction): one source, no copy.
// A vitest test compares the result with what the compiled WASM reports.
import fs from 'node:fs';
import path from 'node:path';

export function readDspThresholds(root) {
  const checks = fs.readFileSync(
    path.join(root, 'crates/dsp/src/checks.rs'),
    'utf8',
  );
  const cues = fs.readFileSync(
    path.join(root, 'crates/dsp/src/cues.rs'),
    'utf8',
  );
  const num = (src, re, what) => {
    const m = re.exec(src);
    if (!m) throw new Error(`cannot find ${what} in the dsp crate`);
    return Number(m[1]);
  };
  return {
    quietDbfs: num(
      checks,
      /pub const QUIET_DBFS: f64 = (-?[\d.e-]+);/,
      'QUIET_DBFS',
    ),
    clipFracLimit: num(
      checks,
      /pub const CLIP_FRAC_LIMIT: f64 = ([\d.e-]+);/,
      'CLIP_FRAC_LIMIT',
    ),
    fullScale: num(cues, /v\.abs\(\) >= ([\d.]+)\)/, 'the full-scale level'),
  };
}
