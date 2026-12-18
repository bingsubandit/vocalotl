import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import SoundCheck from './SoundCheck.svelte';
import { findingsToFlags } from '../lib/quality';
import type { CheckReport, Finding } from '../lib/dsp';

const pass = (id: string): Finding => ({ id, status: 'pass', value: 0, detail: '' });
const report = (findings: Finding[]) => ({ findings }) as unknown as CheckReport;
const props = { onskip() {}, onagain() {}, oncontinue() {} };

describe('sound check result', () => {
  it('loud steady noise with no voice: "Needs a look" and a "No voice" chip (B7)', () => {
    const findings: Finding[] = [
      pass('level'),
      pass('clipping'),
      pass('noise'),
      pass('gate'),
      { id: 'voice-held', status: 'suspect', value: 0, detail: '' },
    ];
    render(SoundCheck, {
      stage: 'result',
      report: report(findings),
      flags: findingsToFlags(findings),
      ...props,
    });
    expect(screen.getByTestId('check-result')).toHaveTextContent('Needs a look');
    expect(screen.getByTestId('chip-voice')).toHaveTextContent('No voice');
    expect(screen.getByText('No voice was heard.')).toBeInTheDocument();
  });

  it('a voice and clean checks: "All good"', () => {
    const findings = ['voice-held', 'level', 'clipping', 'noise', 'gate'].map(pass);
    render(SoundCheck, { stage: 'result', report: report(findings), flags: [], ...props });
    expect(screen.getByTestId('check-result')).toHaveTextContent('All good');
  });

  it('a problem has no text glyph glued to its title and the caveat is said once (B10)', () => {
    const findings: Finding[] = [
      pass('voice-held'),
      { id: 'noise', status: 'suspect', value: 5, detail: '' },
    ];
    const { container } = render(SoundCheck, {
      stage: 'result',
      report: report(findings),
      flags: findingsToFlags(findings),
      ...props,
    });
    expect(container.textContent).not.toContain('⚠');
    expect(screen.getAllByText(/still being tested/)).toHaveLength(1);
  });
});
