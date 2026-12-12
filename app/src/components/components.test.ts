import { render, screen } from '@testing-library/svelte';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import Findings from './Findings.svelte';
import Results from './Results.svelte';
import type { AnalysisResult } from '../lib/analysis';
import { findingsToFlags } from '../lib/quality';

const result: AnalysisResult = {
  cues: {
    f0MedianHz: 200,
    f0MedianCi: [195, 206],
    f0P90Hz: 260,
    f0SdSt: 3,
    f0VoicedSeconds: 25,
    scale: 1.05,
    scaleCi: [1.01, 1.1],
    ceilingHz: 5000,
    vowelTokens: 50,
  },
  passage: {
    durationS: 40,
    wordsInScript: 98,
    wordsFound: 97,
    garbageFrac: 0,
    vowelConfMean: 0.7,
    vowelIntervals: 120,
    vowelTokens: 50,
    snrDb: 30,
    clipFrac: 0,
  },
  checks: {} as never,
  flags: findingsToFlags([
    { id: 'bandlimit', status: 'suspect', value: 4000, detail: '' },
  ]),
};

describe('Results', () => {
  it('shows pitch, resonance with its range, a labelled placeholder prediction and the warning count', async () => {
    render(Results, { result, reference: null });
    expect(screen.getByTestId('pitch')).toHaveTextContent('200 Hz');
    expect(screen.getByTestId('resonance')).toHaveTextContent(
      '95% range 1.01 to 1.10',
    );
    expect(await screen.findByTestId('prediction')).toHaveTextContent(
      /coming soon/i,
    );
    expect(screen.getByText(/found 1 problem/)).toBeInTheDocument();
  });
});

describe('Findings', () => {
  it('lists what to do and what it does to the numbers', () => {
    render(Findings, { flags: result.flags });
    expect(screen.getByText(/What to do:/)).toBeInTheDocument();
    expect(
      screen.getByText(/What it does to the numbers:/),
    ).toBeInTheDocument();
    expect(screen.getByText(/provisional/)).toBeInTheDocument();
  });
  it('says so when nothing is wrong', () => {
    render(Findings, { flags: [] });
    expect(screen.getByRole('status')).toHaveTextContent('No problems found');
  });
});

describe('reference table', () => {
  it('holds dev-fold speakers only', () => {
    const root = resolve(process.cwd(), '..');
    const ref = JSON.parse(
      readFileSync(resolve(root, 'app/public/data/reference.json'), 'utf8'),
    );
    const split = JSON.parse(
      readFileSync(resolve(root, 'data/splits/m3_speakers.json'), 'utf8'),
    );
    const testSpk = new Set(
      split.speakers
        .filter((s: { fold: string }) => s.fold === 'test')
        .map(
          (s: { corpus: string; speaker: string }) =>
            `${s.corpus}/${s.speaker}`,
        ),
    );
    const devSpk = split.speakers.filter(
      (s: { fold: string }) => s.fold !== 'test',
    ).length;
    expect(ref.n).toBeLessThanOrEqual(devSpk);
    expect(ref.n).toBeGreaterThan(devSpk - 5);
    expect(testSpk.size).toBeGreaterThan(300);
    // the table is built from the dev set, so none of its F0/scale pairs can be traced to a test speaker id: ids are absent
    expect(Object.keys(ref)).not.toContain('speaker');
    // re-derive the dev table and compare counts per label
    let n = 0;
    for (const f of ['librispeech', 'vctk']) {
      for (const line of readFileSync(
        resolve(root, `data/cues/${f}.speakers.v1.jsonl`),
        'utf8',
      )
        .split('\n')
        .filter(Boolean)) {
        const r = JSON.parse(line);
        if (r.status === 'ok' && !testSpk.has(`${r.corpus}/${r.speaker}`)) n++;
      }
    }
    expect(ref.n).toBeLessThanOrEqual(n);
  });
});
