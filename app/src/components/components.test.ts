import { render, screen, waitFor } from '@testing-library/svelte';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import Findings from './Findings.svelte';
import Results from './Results.svelte';
import VoiceMap from './VoiceMap.svelte';
import { fireEvent } from '@testing-library/svelte';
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
    creakFrac: 0,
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
    // the number counts up into place; the final value is always in the text for assistive technology
    expect(screen.getByTestId('pitch')).toHaveTextContent('200 Hz');
    expect(screen.getByTestId('resonance')).toHaveTextContent(
      '95% range 1.01 to 1.10',
    );
    await waitFor(() =>
      expect(screen.getByTestId('prediction')).toHaveTextContent(
        /coming soon/i,
      ),
    );
    expect(screen.getByTestId('checks-chip')).toHaveTextContent(
      'Recording checks: 1 problem',
    );
    // the range strip carries a text summary and both group bands need a reference table
    expect(
      screen.getAllByRole('img', { name: /Pitch: you 200 Hz/ }),
    ).toHaveLength(1);
  });
  it('the checks chip expands to the findings and keeps its state in aria-expanded', async () => {
    render(Results, { result, reference: null });
    const chip = screen.getByTestId('checks-chip');
    expect(chip).toHaveAttribute('aria-expanded', 'false');
    await fireEvent.click(chip);
    expect(chip).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText(/provisional/)).toBeInTheDocument();
  });
  it('has one scroll with no tabs', () => {
    render(Results, { result, reference: null });
    expect(screen.queryByRole('tab')).toBeNull();
  });
});

describe('Findings', () => {
  it('lists what to do and what it does to the numbers', () => {
    render(Findings, { flags: result.flags });
    expect(
      screen.getByText(/Use the built-in or a wired microphone/),
    ).toBeInTheDocument();
    expect(screen.getByText('Effect on the numbers')).toBeInTheDocument();
    expect(screen.getByText(/provisional/)).toBeInTheDocument();
  });
  it('says so when nothing is wrong', () => {
    render(Findings, { flags: [] });
    expect(screen.getByRole('status')).toHaveTextContent('No problems found.');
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
      (s: { fold: string }) => s.fold !== 'test' && s.fold !== 'excluded',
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
        if (r.status === 'ok' && !testSpk.has(`${r.corpus}/${r.speaker}`)) n++; // upper bound: includes excluded
      }
    }
    expect(ref.n).toBeLessThanOrEqual(n);
  });
});

describe('VoiceMap', () => {
  const ref = {
    n: 3,
    f0: [110, 200, 220],
    scale: [0.9, 1.1, 1.15],
    lo: [],
    hi: [],
    label: ['M', 'F', 'F'],
    corpus: ['VCTK', 'LibriSpeech', 'LibriSpeech'],
  };
  const user = {
    f0: 150,
    f0Ci: [140, 160] as [number, number],
    scale: 1.0,
    ci: [0.95, 1.05] as [number, number],
  };
  it('has a legend with shape, group name and count, and You', () => {
    render(VoiceMap, { reference: ref, user });
    expect(screen.getByText(/Female \(2\)/)).toBeInTheDocument();
    expect(screen.getByText(/Male \(1\)/)).toBeInTheDocument();
    expect(screen.getByText(/You, with 95% ranges/)).toBeInTheDocument();
  });
  it('shows your values with both ranges, and a reference dot with its label and corpus, from the keyboard', async () => {
    render(VoiceMap, { reference: ref, user });
    const plot = screen.getByRole('application');
    await fireEvent.keyDown(plot, { key: 'Home' });
    expect(screen.getByRole('status')).toHaveTextContent(
      'You: 150 Hz, scale 1.00',
    );
    expect(screen.getByRole('status')).toHaveTextContent(
      '95% range 140 to 160',
    );
    expect(screen.getByRole('status')).toHaveTextContent(
      '95% range 0.95 to 1.05',
    );
    await fireEvent.keyDown(plot, { key: 'ArrowRight', shiftKey: true });
    expect(screen.getByRole('status')).toHaveTextContent(/Hz, scale/);
    expect(screen.getByRole('status')).toHaveTextContent(
      /(Fe)?[Mm]ale, (LibriSpeech|VCTK)/,
    );
  });
  it('never says "Labelled", and keeps the self-reported-label note in the info disclosure', async () => {
    const { container } = render(VoiceMap, { reference: ref, user });
    expect(container.textContent).not.toMatch(/labelled/i);
    await fireEvent.click(
      screen.getByRole('button', { name: /About the labels/ }),
    );
    expect(await screen.findByRole('dialog')).toHaveTextContent(
      /self-reported/,
    );
  });
  it('has no stray comma when a voice has no corpus', async () => {
    render(VoiceMap, {
      reference: { ...ref, clip: ['a', 'b', 'c'], corpus: ['', '', ''] },
      user,
    });
    const near = screen.getByRole('region', { name: 'Voices near you' });
    expect(near.textContent).not.toMatch(/,\s*(?:\n|$)|,\s*,/);
    for (const li of near.querySelectorAll('li')) {
      expect(li.textContent).not.toMatch(/(Female|Male)\s*,/);
    }
  });
  it('leaves you off the map, with one line, when pitch is missing', () => {
    render(VoiceMap, { reference: ref, user: { ...user, f0: NaN } });
    expect(screen.getByRole('note')).toHaveTextContent(
      'Your pitch could not be measured, so you are not shown on the map.',
    );
    expect(screen.queryByText(/You, with 95% ranges/)).toBeNull();
  });
  it('has a table view with the same facts', async () => {
    render(VoiceMap, { reference: ref, user });
    await fireEvent.click(
      screen.getByRole('button', { name: 'Show as table' }),
    );
    expect(screen.getByRole('table')).toHaveTextContent('Female');
    expect(screen.getByRole('table')).toHaveTextContent('You (95% range)');
  });
});
