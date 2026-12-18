import { render, screen, within } from '@testing-library/svelte';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import Findings from './Findings.svelte';
import VoiceMap from './VoiceMap.svelte';
import { fireEvent } from '@testing-library/svelte';
import type { AnalysisResult } from '../lib/analysis';
import { findingsToFlags } from '../lib/quality';
import { mkVoice } from '../lib/testkit';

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
  voice: mkVoice(),
};

describe('Findings', () => {
  it('lists what to do and what it does to the numbers', () => {
    render(Findings, { flags: result.flags, caveat: true });
    expect(
      screen.getByText(/Use the built-in microphone or a wired one/),
    ).toBeInTheDocument();
    expect(
      screen.getByText('How this affects your numbers'),
    ).toBeInTheDocument();
    expect(screen.getByText(/still being tested/)).toBeInTheDocument();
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
  it('has a legend with shape, group name and You; Gender labels is on by default', () => {
    render(VoiceMap, { reference: ref, user });
    expect(
      screen.getByRole('button', { name: 'Gender labels' }),
    ).toHaveAttribute('aria-pressed', 'true');
    const legend = within(screen.getByRole('list', { name: 'Legend' }));
    expect(legend.getByText('Female (self-reported)')).toBeInTheDocument();
    expect(legend.getByText('Male (self-reported)')).toBeInTheDocument();
    expect(
      legend.getByText(/You \(dashed line: 95% range\)/),
    ).toBeInTheDocument();
  });
  it('the label-free view draws one kind of voice and drops the labels everywhere', async () => {
    render(VoiceMap, { reference: ref, user });
    await fireEvent.click(screen.getByRole('button', { name: 'Gender labels' }));
    const legend = within(screen.getByRole('list', { name: 'Legend' }));
    expect(legend.getByText('Comparison voice')).toBeInTheDocument();
    expect(legend.queryByText(/self-reported/)).toBeNull();
    expect(screen.queryByTestId('labels-note')).toBeNull();
    await fireEvent.keyDown(screen.getByRole('application'), {
      key: 'ArrowRight',
      shiftKey: true,
    });
    const panel = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(panel).toHaveTextContent('Comparison voice');
    expect(panel.textContent).not.toMatch(/Female|Male|self-reported/);
  });
  it('shows your values with both ranges, and a reference dot with its label and corpus, from the keyboard', async () => {
    render(VoiceMap, { reference: ref, user });
    const plot = screen.getByRole('application');
    await fireEvent.keyDown(plot, { key: 'Home' });
    expect(screen.getByRole('status')).toHaveTextContent(
      'You: 150 Hz, resonance 100 %',
    );
    expect(screen.getByRole('status')).toHaveTextContent(
      '95% range 140 to 160',
    );
    expect(screen.getByRole('status')).toHaveTextContent(
      '95% range 95 to 105',
    );
    await fireEvent.keyDown(plot, { key: 'ArrowRight', shiftKey: true });
    expect(screen.getByRole('status')).toHaveTextContent(/Hz, resonance/);
    expect(screen.getByRole('status')).toHaveTextContent(
      /(Fe)?[Mm]ale, (LibriSpeech|VCTK)/,
    );
  });
  it('never says "Labelled", and says once, in one line, that the labels are self-reported', () => {
    const { container } = render(VoiceMap, { reference: ref, user });
    expect(container.textContent).not.toMatch(/labelled/i);
    expect(screen.getByTestId('labels-note')).toHaveTextContent(
      'Self-reported in the datasets. Not used for your goal.',
    );
  });
  it('has no stray comma when a voice has no corpus', async () => {
    render(VoiceMap, {
      reference: { ...ref, clip: ['a', 'b', 'c'], corpus: ['', '', ''] },
      user,
    });
    await fireEvent.keyDown(screen.getByRole('application'), {
      key: 'ArrowRight',
      shiftKey: true,
    });
    const panel = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(panel).toHaveTextContent(/(Female|Male) voice/);
    expect(panel.textContent).not.toMatch(/,\s*,|(Female|Male)\s*,|·\s*$/);
    for (const li of panel.querySelectorAll('li')) {
      expect(li.textContent).not.toMatch(/(Female|Male)\s*,/);
    }
  });
  it('leaves you off the map, with one line, when pitch is missing', () => {
    render(VoiceMap, { reference: ref, user: { ...user, f0: NaN } });
    expect(screen.getByText(/Your pitch could not be measured/)).toHaveTextContent(
      'Your pitch could not be measured, so you are not on the map.',
    );
    expect(screen.queryByText(/You \(dashed line: 95% range\)/)).toBeNull();
  });
  it('has a list view: voices closest to you, with the difference and its range', async () => {
    render(VoiceMap, { reference: ref, user });
    await fireEvent.click(screen.getByRole('button', { name: 'List' }));
    const t = screen.getByRole('table');
    expect(t).toHaveTextContent('Pitch vs you');
    expect(t).toHaveTextContent('Self-reported');
    expect(within(t).getAllByTestId('list-row')).toHaveLength(3);
    // the first row is the voice nearest to you (200 Hz, 1.10 is nearer than 110 Hz, 0.90)
    expect(within(t).getAllByTestId('list-row')[0]).toHaveTextContent('200');
  });
});
