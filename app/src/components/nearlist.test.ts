import { render, screen, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import NearList from './NearList.svelte';

const mk = (f0: number[], scale: number[]) => ({
  n: f0.length,
  f0,
  scale,
  lo: [],
  hi: [],
  label: f0.map((_, i) => (i % 2 ? 'M' : 'F')),
  corpus: f0.map((_, i) => (i % 2 ? 'VCTK' : 'LibriSpeech')),
  clip: f0.map((_, i) => `c${i}`),
  dur: f0.map((_, i) => (i % 2 ? 0 : 5.2)),
});

describe('NearList', () => {
  it('shows a dataset badge, group and clip length, and no "Play" word', () => {
    render(NearList, {
      reference: mk(
        [191.2, 150, 200, 220, 130, 240],
        [0.99, 1, 1.1, 1.15, 0.9, 1.2],
      ),
      f0: 190,
      scale: 1,
    });
    const region = within(
      screen.getByRole('region', { name: 'Voices near you' }),
    );
    expect(region.getAllByRole('listitem')).toHaveLength(5);
    expect(region.getAllByText('LibriSpeech').length).toBeGreaterThan(0);
    expect(region.getAllByText('VCTK').length).toBeGreaterThan(0);
    expect(region.getAllByText('5.2 s').length).toBeGreaterThan(0);
    expect(region.queryByText('Play')).toBeNull();
    expect(region.getAllByRole('button', { name: /^Play voice/ })).toHaveLength(
      5,
    );
  });
  it('adds a digit when rows would show the same numbers', () => {
    render(NearList, {
      reference: mk(
        [191.1, 190.9, 191.3, 191.2, 191.4, 300],
        [0.994, 0.992, 0.996, 0.995, 0.993, 1.3],
      ),
      f0: 191,
      scale: 0.994,
    });
    const rows = screen.getAllByRole('listitem').map((l) => l.textContent);
    expect(new Set(rows).size).toBe(rows.length);
    expect(screen.getAllByText(/Hz, resonance 99\.\d %$/).length).toBe(5);
  });
});
