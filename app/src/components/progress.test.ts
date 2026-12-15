import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { LocalPlayer } from '../lib/localplayer.svelte';
import { TARGETS_KEY } from '../lib/progress';
import {
  deleteAllAudio,
  deleteSession,
  listSessions,
  resetDb,
  saveSession,
  saveSessionWithAudio,
} from '../lib/storage';
import { mkSession } from '../lib/testkit';
import Progress from './Progress.svelte';
import RecomputeNotice from './RecomputeNotice.svelte';
import Waveform from './Waveform.svelte';

async function clean() {
  resetDb();
  await deleteAllAudio();
  for (const s of await listSessions()) await deleteSession(s.id);
  localStorage.clear();
}
const weeks = (n: number) =>
  new Date(Date.now() - n * 7 * 86_400_000).toISOString();

describe('Progress page', () => {
  beforeEach(clean);

  it('with one session shows the ghosted-chart message and no charts', async () => {
    await saveSession(mkSession('a', weeks(1)));
    render(Progress, { onopen: vi.fn() });
    expect(await screen.findByTestId('one-session')).toHaveTextContent(
      'Make a new recording on another day to see a trend',
    );
    expect(screen.queryByTestId('charts')).toBeNull();
    expect(screen.getAllByTestId('session-row')).toHaveLength(1);
  });

  it('draws one point per session in both charts, flags a pitch rise, shows the target and a trend only when reliable', async () => {
    for (const [i, o] of [
      {
        f0MedianHz: 200,
        scale: 1.0,
        scaleCi: [0.98, 1.02] as [number, number],
      },
      {
        f0MedianHz: 205,
        scale: 1.04,
        scaleCi: [1.02, 1.06] as [number, number],
      },
      {
        f0MedianHz: 262,
        scale: 1.1,
        scaleCi: [1.08, 1.12] as [number, number],
      },
      {
        f0MedianHz: 210,
        scale: 1.14,
        scaleCi: [1.12, 1.16] as [number, number],
      },
    ].entries())
      await saveSession(mkSession('s' + i, weeks(4 - i), o));
    localStorage.setItem(
      TARGETS_KEY,
      JSON.stringify({ pitch: null, scale: [1.1, 1.3] }),
    );
    render(Progress, { onopen: vi.fn() });
    await screen.findByTestId('charts');
    expect(screen.getAllByTestId('pt-pitch')).toHaveLength(4);
    const res = screen.getAllByTestId('pt-scale');
    expect(res).toHaveLength(4);
    expect(res.map((g) => g.dataset.flag)).toEqual([
      'false',
      'false',
      'true',
      'false',
    ]);
    expect(screen.getByTestId('flag-note')).toHaveTextContent(
      'Your pitch was more than 2 semitones higher than at the start. Resonance may read slightly high.',
    );
    expect(screen.getByTestId('target-scale')).toBeInTheDocument();
    expect(screen.queryByTestId('target-pitch')).toBeNull();
    // 1.0 -> 1.14 is a 14% rise, above both the noise and the 5.65% SDC
    expect(screen.getByTestId('trend-scale')).toHaveTextContent(
      'Resonance: clear change, 14% higher',
    );
    // pitch is a plain difference with no verdict (no pitch SDC yet)
    expect(screen.getByTestId('trend-pitch')).toHaveTextContent(
      'Pitch: +10 Hz since you started',
    );
    expect(screen.getByTestId('trend-pitch')).toHaveTextContent(
      'There is no check yet for whether it is a real change',
    );
    expect(screen.getAllByTestId('session-row')).toHaveLength(4);
    expect(screen.getByTestId('calendar')).toHaveTextContent(
      '4 sessions on 4 days',
    );
  });

  it('says nothing about a trend when the change is within the noise', async () => {
    await saveSession(mkSession('a', weeks(3)));
    await saveSession(mkSession('b', weeks(1), { scale: 1.02 }));
    render(Progress, { onopen: vi.fn() });
    await screen.findByTestId('charts');
    expect(screen.getByTestId('trend-scale')).toHaveTextContent(
      'Resonance: no clear change yet',
    );
    expect(screen.getByTestId('trend-scale')).toHaveTextContent(
      'The change may be measurement error',
    );
  });

  it('keyboard: arrow keys select a session and the tooltip names it; Escape clears', async () => {
    await saveSession(mkSession('a', weeks(3)));
    await saveSession(
      mkSession('b', weeks(1), { scale: 1.2, scaleCi: [1.18, 1.22] }),
    );
    render(Progress, { onopen: vi.fn() });
    const chart = (await screen.findByTestId('chart-scale')).querySelector(
      '[role="group"]',
    )!;
    await fireEvent.keyDown(chart, { key: 'ArrowRight' });
    await fireEvent.keyDown(chart, { key: 'ArrowRight' });
    expect(await screen.findByTestId('tip-scale')).toHaveTextContent('1.20');
    // one card shows both values, and how to open the session
    expect(screen.getByTestId('tip-scale')).toHaveTextContent('200 Hz');
    expect(screen.getByTestId('tip-scale')).toHaveTextContent('Open session');
    // only the chart being used shows a tooltip; the selection (guide line) is shared
    expect(screen.queryByTestId('tip-pitch')).toBeNull();
    await fireEvent.keyDown(chart, { key: 'Escape' });
    expect(screen.queryByTestId('tip-scale')).toBeNull();
  });

  it('Enter opens the selected session from a chart', async () => {
    await saveSession(mkSession('a', weeks(3)));
    await saveSession(mkSession('b', weeks(1), { scale: 1.2 }));
    const onopen = vi.fn();
    render(Progress, { onopen });
    const chart = (await screen.findByTestId('chart-pitch')).querySelector(
      '[role="group"]',
    )!;
    await fireEvent.keyDown(chart, { key: 'Enter' });
    expect(onopen).not.toHaveBeenCalled(); // nothing selected yet
    await fireEvent.keyDown(chart, { key: 'End' });
    await fireEvent.keyDown(chart, { key: 'Enter' });
    expect(onopen).toHaveBeenCalledTimes(1);
    expect(onopen.mock.calls[0][0].id).toBe('b');
  });

  it('the time range hides older sessions from the charts but not from the list', async () => {
    await saveSession(mkSession('old', weeks(20)));
    await saveSession(mkSession('new', weeks(1)));
    render(Progress, { onopen: vi.fn() });
    await screen.findByTestId('charts');
    expect(screen.getAllByTestId('pt-pitch')).toHaveLength(1); // 3M default
    await fireEvent.click(screen.getByRole('button', { name: 'All' }));
    expect(screen.getAllByTestId('pt-pitch')).toHaveLength(2);
    expect(screen.getAllByTestId('session-row')).toHaveLength(2);
  });

  it('a filled calendar day opens its session', async () => {
    await saveSession(mkSession('a', weeks(3)));
    await saveSession(mkSession('b', weeks(1)));
    const onopen = vi.fn();
    render(Progress, { onopen });
    const days = await screen.findAllByRole('button', {
      name: /^Open session, /,
    });
    expect(days).toHaveLength(2);
    await fireEvent.click(days[1]);
    expect(onopen.mock.calls[0][0].id).toBe('b');
  });

  it('target editor: saves a target, rejects a reversed one with a sentence, clears', async () => {
    await saveSession(mkSession('a', weeks(3)));
    await saveSession(mkSession('b', weeks(1)));
    render(Progress, { onopen: vi.fn() });
    await fireEvent.click(await screen.findByTestId('set-target'));
    const lo = await screen.findByTestId('t-scale-lo');
    await fireEvent.input(lo, { target: { value: '1.3' } });
    await fireEvent.input(screen.getByTestId('t-scale-hi'), {
      target: { value: '1.1' },
    });
    await fireEvent.click(screen.getByTestId('t-save'));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'lower number must be below',
    );
    await fireEvent.input(lo, { target: { value: '1.1' } });
    await fireEvent.input(screen.getByTestId('t-scale-hi'), {
      target: { value: '1.3' },
    });
    await fireEvent.click(screen.getByTestId('t-save'));
    await screen.findByTestId('target-scale');
    expect(JSON.parse(localStorage.getItem(TARGETS_KEY)!)).toEqual({
      pitch: null,
      scale: [1.1, 1.3],
    });
  });

  it('rows are links to the session; the menu holds the size and deletes only after a confirm', async () => {
    await saveSessionWithAudio(mkSession('a', weeks(3)), new Int16Array(16000));
    await saveSession(mkSession('b', weeks(1)));
    render(Progress, { onopen: vi.fn() });
    const rows = await screen.findAllByTestId('session-row');
    expect(within(rows[1]).getByTestId('has-recording')).toBeInTheDocument();
    expect(within(rows[0]).queryByTestId('has-recording')).toBeNull();
    // every row is a link to that session's page
    expect(within(rows[0]).getByTestId('open-session')).toHaveAttribute(
      'href',
      '#/session/b',
    );
    expect(within(rows[1]).getByTestId('open-session')).toHaveAttribute(
      'href',
      '#/session/a',
    );
    // the size appears only in the menu
    expect(within(rows[1]).queryByTestId('rec-size')).toBeNull();
    await fireEvent.keyDown(within(rows[1]).getByTestId('row-menu'), {
      key: 'Enter',
    });
    expect(await screen.findByTestId('rec-size')).toHaveTextContent('31 KB');
    await fireEvent.click(screen.getByTestId('delete-recording'));
    // nothing is deleted until the confirm
    expect(await screen.findByTestId('confirm-row')).toHaveTextContent(
      'Delete this recording?',
    );
    expect(within(rows[1]).getByTestId('has-recording')).toBeInTheDocument();
    await fireEvent.click(screen.getByTestId('confirm-row-yes'));
    await vi.waitFor(() =>
      expect(screen.queryAllByTestId('has-recording')).toHaveLength(0),
    );
    expect(screen.getAllByTestId('session-row')).toHaveLength(2);
  });
});

describe('recompute notice', () => {
  it('is absent when the methods are current, offers the recompute when not, and reports', async () => {
    const a = mkSession('a', weeks(2), { bytes: 100 });
    const b = mkSession('b', weeks(1));
    const { unmount } = render(RecomputeNotice, {
      sessions: [a, b],
      current: 1,
      ondone: vi.fn(),
    });
    expect(screen.queryByTestId('recompute-notice')).toBeNull();
    unmount();
    const run = vi.fn();
    const ondone = vi.fn();
    render(RecomputeNotice, { sessions: [a, b], current: 2, run, ondone });
    const n = screen.getByTestId('recompute-notice');
    expect(n).toHaveTextContent('1 session was measured with the old version');
    expect(n).toHaveTextContent('1 session has no saved recording');
    expect(screen.getByTestId('recompute')).toBeEnabled();
  });
});

describe('recompute button', () => {
  beforeEach(clean);
  it('recomputes stored sessions (state proxies are cloned safely) and reports', async () => {
    await saveSessionWithAudio(
      mkSession('a', weeks(2), { methodVersion: 1 }),
      new Int16Array(1600),
    );
    const fresh = mkSession('x', weeks(2), { scale: 1.3 }).result;
    const run = vi.fn(async () => fresh);
    const ondone = vi.fn();
    const sessions = await listSessions();
    render(RecomputeNotice, { sessions, current: 2, run, ondone });
    await fireEvent.click(screen.getByTestId('recompute'));
    expect(await screen.findByTestId('recompute-done')).toHaveTextContent(
      'Measured 1 session again.',
    );
    expect(run).toHaveBeenCalledTimes(1);
    const [s] = await listSessions();
    expect(s.methodVersion).toBe(2);
    expect(s.result.cues.scale).toBe(1.3);
    expect(ondone).toHaveBeenCalled();
  });
});

describe('waveform', () => {
  beforeEach(clean);
  it('shows peaks and a slider; a key press seeks the player; missing audio says so', async () => {
    await saveSessionWithAudio(
      mkSession('a', weeks(1)),
      Int16Array.from({ length: 32000 }, (_, i) =>
        Math.round(12000 * Math.sin(i / 9)),
      ),
    );
    const seek = vi.fn();
    const src = new LocalPlayer(async () => null);
    src.seek = seek;
    render(Waveform, { id: 'a', source: src });
    const slider = await screen.findByRole('slider', {
      name: 'Position in your recording',
    });
    expect(slider).toHaveAttribute('aria-valuemax', '2');
    expect(
      document.querySelectorAll('[data-testid="waveform"] .scrub rect'),
    ).toHaveLength(120);
    await fireEvent.keyDown(slider, { key: 'ArrowRight' });
    expect(seek).toHaveBeenLastCalledWith('a', 1);
    await fireEvent.keyDown(slider, { key: 'Home' });
    expect(seek).toHaveBeenLastCalledWith('a', 0);
  });
  it('says no recording is stored', async () => {
    render(Waveform, { id: 'nope' });
    expect(await screen.findByTestId('no-recording')).toBeInTheDocument();
  });
});
