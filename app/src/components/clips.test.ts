import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ClipButton from './ClipButton.svelte';
import VoiceMap from './VoiceMap.svelte';
import { player } from '../lib/player.svelte';

const ref = {
  n: 7,
  f0: [110, 120, 200, 220, 230, 240, 130],
  scale: [0.9, 0.95, 1.1, 1.15, 1.2, 1.25, 1.0],
  lo: [],
  hi: [],
  label: ['M', 'M', 'F', 'F', 'F', 'F', 'M'],
  corpus: [
    'VCTK',
    'VCTK',
    'LibriSpeech',
    'LibriSpeech',
    'LibriSpeech',
    'LibriSpeech',
    'VCTK',
  ],
  clip: [
    'vctk-a',
    'vctk-b',
    'librispeech-1',
    'librispeech-2',
    'librispeech-3',
    'librispeech-4',
    '',
  ],
};
const user = {
  f0: 150,
  f0Ci: [140, 160] as [number, number],
  scale: 1.0,
  ci: [0.95, 1.05] as [number, number],
};

afterEach(() => vi.restoreAllMocks());

describe('ClipButton', () => {
  it('is a labelled button that plays and stops its clip', async () => {
    const play = vi.spyOn(player, 'toggle').mockImplementation(() => {});
    render(ClipButton, { clip: 'vctk-a', what: '110 Hz, scale 0.90' });
    const b = screen.getByRole('button', {
      name: 'Play voice: 110 Hz, scale 0.90',
    });
    expect(b).toHaveAttribute('aria-pressed', 'false');
    await fireEvent.click(b);
    expect(play).toHaveBeenCalledWith('vctk-a');
  });
});

describe('VoiceMap clips', () => {
  it('lists the five nearest voices with a clip, each with a play button', () => {
    render(VoiceMap, { reference: ref, user });
    expect(
      screen.getByRole('heading', { name: 'Voices near you' }),
    ).toBeInTheDocument();
    const near = within(
      screen.getByRole('region', { name: 'Voices near you' }),
    );
    const buttons = near.getAllByRole('button', { name: /^Play voice/ });
    expect(buttons).toHaveLength(5);
    // the speaker without a clip (index 6, 130 Hz, scale 1.0, nearest to you) is never offered
    expect(
      buttons.some((b) => /130 Hz/.test(b.getAttribute('aria-label') ?? '')),
    ).toBe(false);
  });
  it('plays the selected dot from the keyboard (Enter) and offers a play button in the tooltip', async () => {
    const toggle = vi.spyOn(player, 'toggle').mockImplementation(() => {});
    render(VoiceMap, { reference: ref, user });
    const plot = screen.getByRole('application');
    await fireEvent.keyDown(plot, { key: 'ArrowRight' });
    const tip = screen.getByRole('status');
    expect(tip.querySelector('button')).not.toBeNull();
    await fireEvent.keyDown(plot, { key: 'Enter' });
    expect(toggle).toHaveBeenCalledTimes(1);
    expect(toggle.mock.calls[0][0]).toMatch(/^(vctk|librispeech)-/);
  });
});
