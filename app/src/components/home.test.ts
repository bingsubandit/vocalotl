import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Home from './Home.svelte';
import {
  deleteSession,
  listSessions,
  saveSession,
  type Session,
} from '../lib/storage';

const session = (day: number, scale: number): Session =>
  ({
    id: `s${day}`,
    createdAt: new Date(2026, 11, day).toISOString(),
    source: 'file',
    device: { userAgent: '', sampleRate: 16000 },
    appVersion: 't',
    result: {
      cues: {
        f0MedianHz: 200,
        f0MedianCi: [195, 206],
        f0P90Hz: 260,
        f0SdSt: 3,
        f0VoicedSeconds: 25,
        scale,
        scaleCi: [scale - 0.02, scale + 0.02],
        ceilingHz: 5000,
        vowelTokens: 50,
      },
      flags: [],
    },
  }) as unknown as Session;

const props = () => ({
  reference: null,
  onrecord: vi.fn(),
  onfile: vi.fn(),
  onopen: vi.fn(),
});

beforeEach(async () => {
  for (const s of await listSessions()) await deleteSession(s.id);
  localStorage.clear();
});

describe('Home without sessions', () => {
  it('is the onboarding hero: mic icon badge, one line, a primary Record and a small file link', async () => {
    const p = props();
    const { container } = render(Home, p);
    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'Measure your voice',
      }),
    ).toBeInTheDocument();
    expect(container.querySelector('[data-icon="mic"] svg')).not.toBeNull();
    const rec = screen.getByRole('button', { name: 'Record' });
    expect(rec).toHaveClass('primary');
    await fireEvent.click(rec);
    expect(p.onrecord).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('file-input')).toHaveAttribute(
      'accept',
      'audio/*',
    );
    expect(screen.getByText('Use a file')).toBeInTheDocument();
    expect(screen.queryByTestId('change')).toBeNull();
  });
});

describe('Home with sessions', () => {
  it('one session: the latest result, no change claim, a ghosted trend, Record again', async () => {
    await saveSession(session(3, 1.05));
    const p = props();
    render(Home, p);
    expect(await screen.findByTestId('home-pitch')).toHaveTextContent('200 Hz');
    expect(screen.getByTestId('home-resonance')).toHaveTextContent(
      '95% range 1.03 to 1.07',
    );
    expect(screen.getByTestId('change')).toHaveTextContent(
      'Record again on another day',
    );
    expect(screen.getByTestId('change')).not.toHaveTextContent(
      /reliable|higher|lower/,
    );
    expect(screen.getByTestId('sparkline')).toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'Record again' }));
    expect(p.onrecord).toHaveBeenCalledTimes(1);
    await fireEvent.click(screen.getByTestId('open-latest'));
    expect(p.onopen).toHaveBeenCalledWith(
      expect.objectContaining({ id: 's3' }),
    );
  });
  it('two sessions with a reliable change says so', async () => {
    await saveSession(session(1, 1.0));
    await saveSession(session(9, 1.15));
    render(Home, props());
    await waitFor(() =>
      expect(screen.getByTestId('change')).toHaveTextContent(
        'Resonance 15% higher',
      ),
    );
  });
  it('two sessions with a small change reports no reliable change', async () => {
    await saveSession(session(1, 1.0));
    await saveSession(session(9, 1.03));
    render(Home, props());
    await waitFor(() =>
      expect(screen.getByTestId('change')).toHaveTextContent(
        'No reliable change yet',
      ),
    );
  });
});

describe('banner', () => {
  it('is a dismissible chip that stays dismissed', async () => {
    const first = render(Home, props());
    await fireEvent.click(
      await screen.findByRole('button', { name: 'Dismiss this note' }),
    );
    expect(screen.queryByTestId('banner')).toBeNull();
    first.unmount();
    render(Home, props());
    await screen.findByRole('heading', { level: 1 });
    expect(screen.queryByTestId('banner')).toBeNull();
  });
});

describe('Progress empty state', () => {
  it('shows a chart icon badge, a ghosted chart, a Record action, and keeps the list', async () => {
    const { default: History } = await import('./History.svelte');
    const { container } = render(History, {
      sessions: [],
      onopen: vi.fn(),
      onchange: vi.fn(),
    });
    const empty = await screen.findByTestId('no-sessions');
    expect(empty.querySelector('[data-icon="chart-spline"] svg')).not.toBeNull();
    expect(empty).toHaveTextContent(
      'Record on two different days to see a trend',
    );
    expect(screen.getByRole('link', { name: 'Record' })).toHaveAttribute(
      'href',
      '#/',
    );
    expect(container.querySelector('[data-testid="sessions"]')).not.toBeNull();
  });
});
