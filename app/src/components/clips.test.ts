import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ClipPlayer } from '../lib/player.svelte';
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

describe('ClipButton ring', () => {
  class Fake {
    src = '';
    preload = '';
    currentTime = 0;
    duration = 10;
    #on = new Map<string, (() => void)[]>();
    canPlayType() {
      return 'probably';
    }
    addEventListener(n: string, f: () => void) {
      this.#on.set(n, [...(this.#on.get(n) ?? []), f]);
    }
    emit(n: string) {
      for (const f of this.#on.get(n) ?? []) f();
    }
    pause() {}
    play() {
      queueMicrotask(() => this.emit('playing'));
      return Promise.resolve();
    }
  }
  it('fills the ring to within 5% of currentTime / duration and shows the seconds left', async () => {
    const a = new Fake();
    const src = new ClipPlayer('/', () => a as unknown as HTMLAudioElement);
    render(ClipButton, { clip: 'c', what: 'x', source: src });
    const b = screen.getByRole('button', { name: 'Play voice: x' });
    await fireEvent.click(b);
    await vi.waitFor(() => expect(b).toHaveAttribute('data-state', 'playing'));
    expect(screen.getByRole('button', { name: 'Stop voice: x' })).toBe(b);
    const circ = 2 * Math.PI * 19;
    for (const t of [0, 2.5, 5, 7.5, 9.9]) {
      a.currentTime = t;
      await vi.waitFor(() => {
        const p = Number(b.getAttribute('data-progress'));
        expect(Math.abs(p - t / 10)).toBeLessThanOrEqual(0.05);
      });
      // the drawn ring agrees with the progress: dashoffset = circumference * (1 - p)
      const off = Number(
        b.querySelector('circle.fill')!.getAttribute('stroke-dashoffset'),
      );
      expect(Math.abs(1 - off / circ - t / 10)).toBeLessThanOrEqual(0.05);
    }
    expect(screen.getByText(/s left/)).toBeInTheDocument();
    a.emit('ended');
    await vi.waitFor(() => expect(b).toHaveAttribute('data-state', 'idle'));
    expect(b).toHaveAttribute('data-progress', '0.000');
  });
});

describe('VoiceMap clips', () => {
  it('lists up to three voices near the selected one with a clip, each with a play button, and never the voice itself', async () => {
    render(VoiceMap, { reference: ref, user });
    await fireEvent.keyDown(screen.getByRole('application'), {
      key: 'ArrowRight',
      shiftKey: true,
    });
    const near = within(
      screen.getByRole('region', { name: 'Near this voice' }),
    );
    const buttons = near.getAllByRole('button', { name: /^Play voice/ });
    expect(buttons).toHaveLength(3);
    // the speaker without a clip (index 6, 130 Hz, scale 1.0) is never offered
    expect(
      buttons.some((b) => /130 Hz/.test(b.getAttribute('aria-label') ?? '')),
    ).toBe(false);
    expect(near.getAllByRole('button', { name: /on the map$/ })).toHaveLength(
      3,
    );
  });
  it('plays the selected dot from the keyboard (Enter) and offers a play button in the selection panel', async () => {
    const toggle = vi.spyOn(player, 'toggle').mockImplementation(() => {});
    render(VoiceMap, { reference: ref, user });
    const plot = screen.getByRole('application');
    await fireEvent.keyDown(plot, { key: 'ArrowRight', shiftKey: true });
    const panel = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(
      within(panel).getAllByRole('button', { name: /^Play voice/ })[0],
    ).toBeInTheDocument();
    await fireEvent.keyDown(plot, { key: 'Enter' });
    expect(toggle).toHaveBeenCalledTimes(1);
    expect(toggle.mock.calls[0][0]).toMatch(/^(vctk|librispeech)-/);
  });
});
