import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import MapInspector from './MapInspector.svelte';
import NearVoices from './NearVoices.svelte';
import { localPlayer } from '../lib/localplayer.svelte';

const ref = {
  n: 6,
  f0: [200, 204, 203, 150, 205, 210],
  scale: [1.1, 1.12, 1.09, 0.9, 1.11, 1.13],
  lo: [],
  hi: [],
  label: ['F', 'F', 'F', 'M', 'F', 'F'],
  corpus: [
    'LibriSpeech',
    'LibriSpeech',
    'VCTK',
    'VCTK',
    'LibriSpeech',
    'LibriSpeech',
  ],
  clip: ['c0', 'c1', 'c2', 'c3', 'c4', 'c5'],
  dur: [4.2, 5, 0, 3, 6, 7],
};
const user = {
  id: 's9',
  date: '2026-11-22T10:00:00Z',
  f0: 190,
  f0Ci: [184, 196] as [number, number],
  scale: 1.0,
  ci: [0.97, 1.03] as [number, number],
};

describe('MapInspector', () => {
  it('a reference voice: source, values, comparison with you and its neighbours', () => {
    render(MapInspector, {
      reference: ref,
      user,
      hasAudio: true,
      selected: { kind: 'ref', index: 0 },
      sheet: false,
      onclose: () => {},
      onpick: () => {},
    });
    const p = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(p).toHaveTextContent('Female voice');
    expect(p).toHaveTextContent('LibriSpeech · clip 4.2 s');
    expect(p).toHaveTextContent('Hz · G3');
    // 12 log2(200/190) = 0.9 semitones; scale 1.1: +10 points
    expect(within(p).getByTestId('cmp-pitch')).toHaveTextContent('+0.9 st');
    expect(within(p).getByTestId('cmp-res')).toHaveTextContent('+10 pts');
    expect(p).toHaveTextContent(
      'Higher pitch and brighter resonance than you.',
    );
    expect(
      within(p).getByRole('button', { name: 'Play mine, then this voice' }),
    ).toBeInTheDocument();
    const near = within(
      within(p).getByRole('region', { name: 'Near this voice' }),
    );
    expect(near.getAllByRole('button', { name: /^Play voice/ })).toHaveLength(
      3,
    );
  });

  it('"Play mine, then this voice" plays your recording, then the clip', async () => {
    const playThen = vi.spyOn(localPlayer, 'playThen').mockResolvedValue();
    render(MapInspector, {
      reference: ref,
      user,
      hasAudio: true,
      selected: { kind: 'ref', index: 0 },
      sheet: false,
      onclose: () => {},
      onpick: () => {},
    });
    await fireEvent.click(
      screen.getByRole('button', { name: 'Play mine, then this voice' }),
    );
    expect(playThen).toHaveBeenCalledWith('s9', expect.any(Function));
    playThen.mockRestore();
  });

  it('without a stored recording there is no "Play mine, then this voice"', () => {
    render(MapInspector, {
      reference: ref,
      user,
      hasAudio: false,
      selected: { kind: 'ref', index: 0 },
      sheet: false,
      onclose: () => {},
      onpick: () => {},
    });
    expect(
      screen.queryByRole('button', { name: 'Play mine, then this voice' }),
    ).toBeNull();
  });

  it('you: your session with both ranges and a link to its page', () => {
    render(MapInspector, {
      reference: ref,
      user,
      selected: { kind: 'you', index: 0 },
      sheet: false,
      onclose: () => {},
      onpick: () => {},
    });
    const p = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(p).toHaveTextContent('Your session');
    expect(p).toHaveTextContent('95% range 184 to 196');
    expect(
      within(p).getByRole('link', { name: 'Open session' }),
    ).toHaveAttribute('href', '#/session/s9');
  });

  it('as a sheet it is hidden until something is selected and shows the one-line comparison', async () => {
    const props = {
      reference: ref,
      user,
      selected: null as { kind: 'ref' | 'you'; index: number } | null,
      sheet: true,
      onclose: () => {},
      onpick: () => {},
    };
    const { rerender, container } = render(MapInspector, props);
    expect(container.querySelector('aside')).toHaveAttribute('hidden');
    await rerender({ ...props, selected: { kind: 'ref', index: 3 } });
    const p = screen.getByRole('complementary', { name: 'Selected voice' });
    expect(p).toHaveTextContent('Male voice');
    expect(within(p).getByTestId('vs-you')).toHaveTextContent(
      '−4.1 st · −10 pts vs you',
    );
  });

  it('the neighbour rows pick a voice on the map', async () => {
    const onpick = vi.fn();
    render(MapInspector, {
      reference: ref,
      user,
      selected: { kind: 'ref', index: 0 },
      sheet: false,
      onclose: () => {},
      onpick,
    });
    const rows = screen.getAllByRole('button', { name: /on the map$/ });
    await fireEvent.click(rows[0]);
    expect(onpick).toHaveBeenCalledTimes(1);
  });
});

describe('NearVoices locate', () => {
  it('each row links to the map with that voice and the session', () => {
    render(NearVoices, {
      reference: ref,
      f0: 200,
      scale: 1.1,
      title: 'Voices near this session',
      sessionId: 's9',
    });
    const links = screen.getAllByRole('link', { name: /on the map$/ });
    expect(links).toHaveLength(5);
    expect(links[0]).toHaveAttribute('href', '#/map?voice=c0&session=s9');
  });
});
