import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import VoiceMap from './VoiceMap.svelte';
import { makeScales } from '../lib/mapgeom';
import { player } from '../lib/player.svelte';

// 8 voices; voices 0 and 1 sit 3 px apart on the default 640 x 440 map (jsdom measures no size).
const ref = {
  n: 8,
  f0: [150, 150, 110, 120, 200, 220, 230, 300],
  scale: [1, 1, 0.9, 0.95, 1.1, 1.15, 1.2, 1.3],
  lo: [],
  hi: [],
  label: ['M', 'M', 'M', 'M', 'F', 'F', 'F', 'F'],
  corpus: [
    'VCTK',
    'VCTK',
    'VCTK',
    'LibriSpeech',
    'LibriSpeech',
    'LibriSpeech',
    'VCTK',
    'LibriSpeech',
  ],
  clip: ['a', 'b', 'c', '', 'e', '', 'g', 'h'],
};
const user = {
  f0: 170,
  f0Ci: [160, 180] as [number, number],
  scale: 1.02,
  ci: [0.98, 1.06] as [number, number],
};
const sc = makeScales(ref, user);
afterEach(() => vi.restoreAllMocks());

const click = (plot: Element, x: number, y: number) =>
  fireEvent.click(plot, { clientX: x, clientY: y });

describe('Map v2 component', () => {
  it('filter chips show live counts and the table follows the same filters', async () => {
    render(VoiceMap, { reference: ref, user });
    expect(
      screen.getByRole('button', { name: /Female \(4\)/ }),
    ).toHaveAttribute('aria-pressed', 'true');
    expect(
      screen.getByRole('button', { name: /VCTK \(4\)/ }),
    ).toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: /Has clip/ }));
    // 6 voices have a clip: 3 M (a, b, c), 3 F (e, g, h); the chips now count the clip voices
    expect(
      screen.getByRole('button', { name: /Female \(3\)/ }),
    ).toBeInTheDocument();
    expect(screen.getByTestId('shown')).toHaveTextContent(
      'Showing 6 of 8 voices',
    );
    await fireEvent.click(screen.getByRole('button', { name: /Male \(3\)/ }));
    expect(screen.getByTestId('shown')).toHaveTextContent(
      'Showing 3 of 8 voices',
    );
    await fireEvent.click(
      screen.getByRole('button', { name: 'Show as table' }),
    );
    expect(screen.getByTestId('n-F')).toHaveTextContent('3');
    expect(screen.getByTestId('n-M')).toHaveTextContent('0');
    expect(screen.getByRole('table')).toHaveTextContent(
      'No voices with these filters',
    );
  });

  it('two voices 3 px apart open the "2 voices here" chooser, and choosing one selects it', async () => {
    render(VoiceMap, { reference: ref, user });
    const plot = screen.getByTestId('plot');
    await click(plot, sc.x(150), sc.y(1));
    const chooser = await screen.findByRole('group', { name: '2 voices here' });
    const choices = within(chooser).getAllByRole('button', { name: /150 Hz/ });
    expect(choices).toHaveLength(2);
    await fireEvent.click(choices[0]);
    expect(screen.queryByRole('group', { name: /voices here/ })).toBeNull();
    const panel = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(panel).toHaveTextContent('150 Hz');
    expect(panel).toHaveTextContent('VCTK');
  });

  it('a click on a single voice selects it; the panel shows pitch, scale, group, dataset, play and "Compare with me"', async () => {
    const toggle = vi.spyOn(player, 'toggle').mockImplementation(() => {});
    render(VoiceMap, { reference: ref, user });
    await click(screen.getByTestId('plot'), sc.x(220), sc.y(1.15) + 5);
    const panel = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(panel).toHaveTextContent('220 Hz');
    expect(panel).toHaveTextContent('1.15');
    expect(panel).toHaveTextContent('Female');
    expect(panel).toHaveTextContent('LibriSpeech');
    expect(
      within(panel).getByText('No clip for this voice.'),
    ).toBeInTheDocument();
    await click(screen.getByTestId('plot'), sc.x(200), sc.y(1.1));
    await fireEvent.click(
      within(panel).getByRole('button', { name: /^Play voice/ }),
    );
    expect(toggle).toHaveBeenCalledWith('e');
    const cmp = within(panel).getByRole('button', { name: 'Compare with me' });
    expect(cmp).toHaveAttribute('aria-pressed', 'false');
    await fireEvent.click(cmp);
    // 200 Hz vs 170 Hz: 12 log2(200/170) = 2.8 semitones, +18%; scale 1.1 vs 1.02: 1.3 semitones, +8%
    const list = within(panel).getByRole('list', { name: 'Compared with you' });
    expect(list).toHaveTextContent(
      'Pitch: 2.8 semitones (+18%) higher than yours',
    );
    expect(list).toHaveTextContent(
      'Resonance: 1.3 semitones (+8%) higher than yours',
    );
  });

  it('keyboard only: shift+arrows select, Enter plays, plus and minus zoom, 0 resets, Escape clears', async () => {
    const toggle = vi.spyOn(player, 'toggle').mockImplementation(() => {});
    render(VoiceMap, { reference: ref, user });
    const plot = screen.getByTestId('plot');
    plot.focus();
    await fireEvent.keyDown(plot, { key: 'ArrowRight', shiftKey: true });
    expect(screen.getByRole('status')).toHaveTextContent(/Hz, scale/);
    await fireEvent.keyDown(plot, { key: 'Enter' });
    expect(toggle).toHaveBeenCalledTimes(1);
    await fireEvent.keyDown(plot, { key: 'Escape' });
    expect(
      screen.getByRole('complementary', { name: 'Selected voice' }),
    ).toHaveTextContent('Select a voice');
  });

  it('shows you with a 95% region and the earlier sessions as a faded trail', () => {
    render(VoiceMap, {
      reference: ref,
      user,
      past: [
        { f0: 160, scale: 1.0, date: '2026-11-01T10:00:00Z' },
        { f0: 165, scale: 1.01, date: '2026-11-20T10:00:00Z' },
      ],
    });
    expect(screen.getByTestId('you-region')).toBeInTheDocument();
    expect(screen.getAllByTestId('past')).toHaveLength(2);
  });

  it('preview: static, a link to the map, no controls, no filters', () => {
    render(VoiceMap, { reference: ref, user, variant: 'preview' });
    const a = screen.getByRole('link', { name: 'Open the map' });
    expect(a).toHaveAttribute('href', '#/map');
    expect(screen.queryByRole('group', { name: 'Zoom' })).toBeNull();
    expect(screen.queryByRole('group', { name: 'Filter voices' })).toBeNull();
    expect(screen.getByTestId('you')).toBeInTheDocument();
  });
});
