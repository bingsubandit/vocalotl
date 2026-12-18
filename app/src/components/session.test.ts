import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  deleteAllAudio,
  deleteSession,
  listSessions,
  resetDb,
  saveSession,
  saveSessionWithAudio,
} from '../lib/storage';
import { checkTiles, compare, verdict } from '../lib/sessionview';
import { findingsToFlags } from '../lib/quality';
import { mkSession } from '../lib/testkit';
import NearVoices from './NearVoices.svelte';
import SessionPage from './SessionPage.svelte';

async function clean() {
  resetDb();
  await deleteAllAudio();
  for (const s of await listSessions()) await deleteSession(s.id);
  localStorage.clear();
  location.hash = '';
}
const days = (n: number) => new Date(Date.now() - n * 86_400_000).toISOString();
const noop = () => {};

describe('SessionPage, from memory (a session the browser would not store)', () => {
  it('shows the result: numbers with ranges, the coming-later prediction card, the checks chip that expands', async () => {
    const s = mkSession('t', days(0), {
      f0MedianHz: 200,
      scale: 1.05,
      scaleCi: [1.01, 1.1],
    });
    s.result.flags = findingsToFlags([
      { id: 'bandlimit', status: 'suspect', value: 4000, detail: '' },
    ]);
    render(SessionPage, {
      id: 't',
      reference: null,
      fresh: true,
      transient: s,
      note: 'This browser would not store the session.',
      onnew: noop,
    });
    expect(screen.getByTestId('session-title')).toHaveTextContent(
      'Your result today',
    );
    expect(screen.queryByTestId('saved-badge')).toBeNull();
    expect(screen.getByTestId('storage-status')).toHaveTextContent(
      'Nothing from this session is saved.',
    ); // a result that could not be stored says so
    expect(screen.getByTestId('pitch')).toHaveTextContent('200');
    expect(screen.getByTestId('resonance')).toHaveTextContent(
      '95% range 101–110 %',
    );
    expect(await screen.findByTestId('prediction')).toHaveTextContent(
      /not available yet/i,
    );
    expect(screen.getByTestId('saved-note')).toHaveTextContent(
      'would not store',
    );
    const chip = screen.getByTestId('checks-chip');
    expect(chip).toHaveAttribute('aria-expanded', 'false');
    await fireEvent.click(chip);
    expect(chip).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText(/still being tested/)).toBeInTheDocument();
    expect(
      screen.getByText(/Use the built-in microphone or a wired one/),
    ).toBeInTheDocument();
    expect(screen.queryByRole('tab')).toBeNull();
    // nothing is stored: no player, no navigation, no menu
    expect(screen.queryByTestId('waveform')).toBeNull();
    expect(screen.queryByTestId('session-menu')).toBeNull();
  });
});

describe('SessionPage, a stored session', () => {
  beforeEach(clean);
  const seed = async () => {
    await saveSession(
      mkSession('a', days(10), { f0MedianHz: 186, scale: 0.97 }),
    );
    await saveSessionWithAudio(
      mkSession('b', days(5), { f0MedianHz: 190, scale: 0.98, bytes: 64000 }),
      Int16Array.from({ length: 32000 }, (_, i) =>
        Math.round(9000 * Math.sin(i / 9)),
      ),
    );
    await saveSession(
      mkSession('c', days(0), { f0MedianHz: 193, scale: 0.99 }),
    );
  };

  it('a past session: its position, neighbours, the plain pitch difference and the noise verdict against the latest, the player', async () => {
    await seed();
    render(SessionPage, { id: 'b', reference: null, onnew: noop });
    expect(await screen.findByText(/Session 2 of 3/)).toBeInTheDocument();
    expect(screen.getByTestId('prev-session')).toHaveAttribute(
      'href',
      '#/session/a',
    );
    expect(screen.getByTestId('next-session')).toHaveAttribute(
      'href',
      '#/session/c',
    );
    const cmp = screen.getByTestId('compare');
    expect(cmp).toHaveTextContent('Change to latest');
    expect(screen.getByTestId('compare-pitch')).toHaveTextContent(
      'Pitch +0.3 st',
    );
    expect(screen.getByTestId('compare-pitch')).toHaveTextContent(
      '190 → 193 Hz · difference only',
    );
    expect(screen.getByTestId('compare-resonance')).toHaveTextContent(
      'small enough that it may be measurement error',
    );
    expect(await screen.findByTestId('waveform')).toBeInTheDocument();
    // the compare chip hides and shows the panel and keeps its state in aria-expanded
    const chip = screen.getByTestId('compare-chip');
    expect(chip).toHaveAttribute('aria-expanded', 'true');
    await fireEvent.click(chip);
    expect(chip).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByTestId('compare')).toBeNull();
  });

  it('the latest session compares with the previous one and has no compare chip; the first has no previous', async () => {
    await seed();
    const { unmount } = render(SessionPage, {
      id: 'c',
      reference: null,
      onnew: noop,
    });
    expect(await screen.findByTestId('compare')).toHaveTextContent(
      'Change since previous',
    );
    expect(screen.queryByTestId('compare-chip')).toBeNull();
    expect(screen.queryByTestId('next-session')).toBeNull();
    unmount();
    render(SessionPage, { id: 'a', reference: null, onnew: noop });
    expect(await screen.findByText(/Session 1 of 3/)).toBeInTheDocument();
    expect(screen.queryByTestId('prev-session')).toBeNull();
  });

  it('without a stored recording it says so in one line and keeps the numbers', async () => {
    await seed();
    render(SessionPage, { id: 'a', reference: null, onnew: noop });
    expect(await screen.findByTestId('no-recording')).toHaveTextContent(
      'No recording saved.',
    );
    expect(screen.queryByTestId('waveform')).toBeNull();
    expect(screen.getByTestId('pitch')).toHaveTextContent('186');
  });

  it('the result right after a recording has the status line and New recording', async () => {
    await seed();
    const onnew = vi.fn();
    render(SessionPage, {
      id: 'c',
      reference: null,
      fresh: true,
      status: 'results',
      onnew,
    });
    expect(await screen.findByTestId('storage-status')).toHaveTextContent(
      'Results saved to this browser.',
    );
    await fireEvent.click(screen.getByTestId('new-recording'));
    expect(onnew).toHaveBeenCalledTimes(1);
  });

  it('an unknown id says the session is not here', async () => {
    await seed();
    render(SessionPage, { id: 'zzz', reference: null, onnew: noop });
    expect(await screen.findByTestId('session-missing')).toHaveTextContent(
      'not found',
    );
  });

  it('delete asks first; the confirm removes the session and goes back to Progress', async () => {
    await seed();
    render(SessionPage, { id: 'b', reference: null, onnew: noop });
    await screen.findByTestId('waveform');
    await fireEvent.keyDown(screen.getByTestId('session-menu'), {
      key: 'Enter',
    });
    await fireEvent.click(await screen.findByTestId('delete-this-session'));
    expect(
      await screen.findByTestId('confirm-session-delete'),
    ).toHaveTextContent('Delete this session?');
    expect((await listSessions()).length).toBe(3); // nothing is deleted before the confirm
    await fireEvent.click(screen.getByTestId('confirm-session-delete-yes'));
    await vi.waitFor(async () =>
      expect((await listSessions()).map((s) => s.id)).toEqual(['c', 'a']),
    );
    expect(location.hash).toBe('#/progress');
  });
});

describe('session view helpers', () => {
  it('the eight checks come from the stored findings; a missing finding is not checked, never fine', () => {
    const s = mkSession('x', days(0));
    s.result.checks = {
      peak_db: -18.4,
      clip_frac: 0,
      snr_db: 31.2,
      findings: [
        { id: 'level', status: 'pass', value: -18.4, detail: '' },
        { id: 'clipping', status: 'pass', value: 0, detail: '' },
        { id: 'noise', status: 'pass', value: 31, detail: '' },
        { id: 'gate', status: 'pass', value: 0, detail: '' },
        { id: 'bandlimit', status: 'pass', value: NaN, detail: '' },
      ],
    } as never;
    const t = Object.fromEntries(checkTiles(s.result).map((x) => [x.id, x]));
    expect(t.level).toMatchObject({ status: 'ok', value: '−18 dB' });
    expect(t.clipping.value).toBe('none');
    expect(t.noise.value).toBe('Voice 31 dB louder than noise');
    expect(t.gate.status).toBe('ok');
    expect(t.agc).toMatchObject({ status: 'skip', value: 'not checked' });
    expect(t.band.value).toBe('present');
    expect(t.isolation.status).toBe('ok'); // the detector ran with the band check
    expect(t.creaky.status).toBe('ok');
  });

  it('a group verdict from the middle 80% of each reference group', () => {
    const b = (p10: number, p90: number) =>
      ({ p10, p25: p10, p50: p10, p75: p90, p90 }) as never;
    expect(verdict(190, b(160, 250), b(90, 150))).toBe('female');
    expect(verdict(120, b(160, 250), b(90, 150))).toBe('male');
    expect(verdict(155, b(150, 250), b(90, 160))).toBe('both'); // the ranges overlap
    expect(verdict(300, b(160, 250), b(90, 150))).toBe('above');
    expect(verdict(50, b(160, 250), b(90, 150))).toBe('below');
    expect(verdict(155, b(160, 250), b(90, 150))).toBe('between'); // in the gap
    expect(verdict(NaN, b(1, 2), b(1, 2))).toBeNull();
  });

  it('compare: pitch as a semitone difference only; a reliable resonance change needs more than the noise', () => {
    const a = mkSession('a', days(9), {
      f0MedianHz: 190,
      scale: 0.98,
      scaleCi: [0.96, 1.0],
    });
    const near = mkSession('b', days(0), {
      f0MedianHz: 193,
      scale: 0.99,
      scaleCi: [0.97, 1.01],
    });
    const far = mkSession('c', days(0), {
      f0MedianHz: 193,
      scale: 1.12,
      scaleCi: [1.1, 1.14],
    });
    expect(compare(a, near).pitch!.st).toBeCloseTo(0.27, 2);
    expect(compare(a, near).scale.change!.reliable).toBe(false);
    expect(compare(a, far).scale.change!.reliable).toBe(true);
    const nopitch = mkSession('d', days(0), { f0MedianHz: NaN });
    expect(compare(a, nopitch).pitch).toBeNull();
  });
});

describe('NearVoices rounding', () => {
  it('rounds as drawn and adds a digit only to rows that would read the same', () => {
    const ref = {
      n: 4,
      f0: [188.2, 191.2, 191.4, 100],
      scale: [0.981, 0.987, 0.989, 1.2],
      label: ['F', 'F', 'F', 'M'],
      corpus: ['LibriSpeech', 'VCTK', 'VCTK', 'LibriSpeech'],
      clip: ['a', 'b', 'c', 'd'],
      dur: [5.9, 3.1, 3.3, 4],
      lo: [],
      hi: [],
    } as never;
    render(NearVoices, {
      reference: ref,
      f0: 190,
      scale: 0.98,
      title: 'Voices near you',
    });
    const rows = screen
      .getAllByRole('listitem')
      .map((r) => r.textContent ?? '');
    expect(rows.some((t) => t.includes('188 Hz · 98 %'))).toBe(true);
    expect(rows.filter((t) => /191\.\d Hz · 98\.\d %/.test(t))).toHaveLength(2);
  });
});
