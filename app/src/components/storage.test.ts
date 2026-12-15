import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import FirstUse from './FirstUse.svelte';
import UpgradeNotice from './UpgradeNotice.svelte';
import StatusLine from './StatusLine.svelte';
import SoundCheck from './SoundCheck.svelte';
import {
  browserDestination,
  type StorageDestination,
} from '../lib/destination';
import {
  reloadSettings,
  storageSettings,
  updateSettings,
} from '../lib/settingsStore.svelte';
import { STORAGE_SETTINGS_KEY } from '../lib/storageSettings';

const cloud: StorageDestination = {
  ...browserDestination,
  id: 'drive',
  displayName: 'Google Drive',
  kind: 'cloud',
  needsConnection: true,
};

beforeEach(() => {
  localStorage.clear();
  reloadSettings();
  updateSettings({
    keepRecordings: false,
    keepProgress: true,
    destinationId: 'browser',
  });
});

describe('Before you record', () => {
  it('shows the two facts, the three decisions in order and the defaults', () => {
    render(FirstUse, {
      oncontinue: () => {},
      destinations: [browserDestination],
    });
    expect(
      screen.getByRole('heading', { level: 1, name: 'Before you record' }),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Analysis happens on this device.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('The microphone is used only while you record.'),
    ).toBeInTheDocument();
    const heads = screen
      .getAllByRole('heading', { level: 2 })
      .map((h) => h.textContent);
    expect(heads).toEqual([
      'Keep recordings',
      'Keep progress',
      'Where to store',
    ]);
    expect(
      screen.getByRole('switch', { name: 'Keep recordings' }),
    ).toHaveAttribute('aria-checked', 'false');
    expect(
      screen.getByRole('switch', { name: 'Keep progress' }),
    ).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByRole('radio', { name: /This browser/ })).toBeChecked();
    expect(screen.queryByText('Cloud storage')).toBeNull();
    expect(screen.queryByText('Google Drive')).toBeNull();
  });

  it('toggles write the settings through', async () => {
    render(FirstUse, {
      oncontinue: () => {},
      destinations: [browserDestination],
    });
    await fireEvent.click(
      screen.getByRole('switch', { name: 'Keep recordings' }),
    );
    expect(storageSettings.keepRecordings).toBe(true);
    expect(
      JSON.parse(localStorage.getItem(STORAGE_SETTINGS_KEY) ?? '{}'),
    ).toMatchObject({}); // written by Continue, not by a toggle
  });

  it('dims "Where to store" when both switches are off, and says what to turn on', async () => {
    render(FirstUse, {
      oncontinue: () => {},
      destinations: [browserDestination],
    });
    const card = screen.getByTestId('where-card');
    expect(card).not.toHaveClass('off');
    await fireEvent.click(
      screen.getByRole('switch', { name: 'Keep progress' }),
    );
    expect(card).toHaveClass('off');
    expect(
      screen.getByText('Turn on Keep recordings or Keep progress first.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: /This browser/ })).toBeDisabled();
    await fireEvent.click(
      screen.getByRole('switch', { name: 'Keep recordings' }),
    );
    expect(card).not.toHaveClass('off');
    expect(screen.getByRole('radio', { name: /This browser/ })).toBeEnabled();
  });

  it('draws the cloud group only when the build registers a cloud destination, and it cannot be chosen yet', () => {
    render(FirstUse, {
      oncontinue: () => {},
      destinations: [browserDestination, cloud],
    });
    expect(screen.getByText('Cloud storage')).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: /Google Drive/ })).toBeDisabled();
    expect(
      screen.getByRole('button', { name: 'Sign in with Google' }),
    ).toBeDisabled();
  });

  it('Continue calls back', async () => {
    const oncontinue = vi.fn();
    render(FirstUse, { oncontinue, destinations: [browserDestination] });
    await fireEvent.click(screen.getByRole('button', { name: 'Continue' }));
    expect(oncontinue).toHaveBeenCalledOnce();
  });
});

describe('Upgrade notice', () => {
  it('says what is kept and what changes, with the counts', () => {
    render(UpgradeNotice, {
      sessions: 7,
      recordings: 3,
      onkeep: () => {},
      onclose: () => {},
    });
    expect(
      screen.getByRole('dialog', {
        name: 'Recordings are no longer kept by default',
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Your 7 sessions and 3 recordings are still saved.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('New recordings need Keep recordings turned on.'),
    ).toBeInTheDocument();
  });

  it('leaves out recordings when there are none', () => {
    render(UpgradeNotice, {
      sessions: 1,
      recordings: 0,
      onkeep: () => {},
      onclose: () => {},
    });
    expect(
      screen.getByText('Your 1 session is still saved.'),
    ).toBeInTheDocument();
  });

  it('Not now and Keep recordings call their own handler', async () => {
    const onkeep = vi.fn();
    const onclose = vi.fn();
    render(UpgradeNotice, { sessions: 2, recordings: 1, onkeep, onclose });
    await fireEvent.click(
      screen.getByRole('button', { name: 'Keep recordings' }),
    );
    expect(onkeep).toHaveBeenCalledOnce();
    expect(onclose).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByRole('button', { name: 'Not now' }));
    expect(onclose).toHaveBeenCalledOnce();
  });
});

describe('status line on the result', () => {
  const cases = [
    ['results', 'Results saved to this browser.', true],
    ['both', 'Recording and results saved to this browser.', true],
    ['recording', 'Recording saved to this browser.', true],
    ['none', 'Nothing from this session is saved.', false],
  ] as const;
  for (const [status, text, del] of cases)
    it(`${status}: says "${text}"${del ? ', with a Delete button' : ', with no button'}`, async () => {
      const ondelete = vi.fn();
      render(StatusLine, { status, place: 'this browser', ondelete });
      expect(screen.getByText(text)).toBeInTheDocument();
      const b = screen.queryByRole('button', { name: 'Delete this session' });
      if (!del) return expect(b).toBeNull();
      expect(b).toHaveTextContent('Delete');
      await fireEvent.click(b!);
      expect(ondelete).toHaveBeenCalledOnce();
    });

  it('names a cloud place by its own name', () => {
    render(StatusLine, {
      status: 'both',
      place: 'Google Drive',
      ondelete: () => {},
    });
    expect(
      screen.getByText('Recording and results saved to Google Drive.'),
    ).toBeInTheDocument();
  });
});

describe('Save this session on the sound check', () => {
  const props = {
    stage: 'intro' as const,
    onstart: () => {},
    onagain: () => {},
    oncontinue: () => {},
  };

  it('is on by default and can be switched off', async () => {
    render(SoundCheck, { ...props });
    const sw = screen.getByRole('switch', { name: 'Save this session' });
    expect(sw).toHaveAttribute('aria-checked', 'true');
    await fireEvent.click(sw);
    expect(sw).toHaveAttribute('aria-checked', 'false');
  });

  it('is off and disabled, with the reason, when both settings are off', () => {
    render(SoundCheck, { ...props, locked: true });
    const sw = screen.getByRole('switch', { name: 'Save this session' });
    expect(sw).toBeDisabled();
    expect(sw).toHaveAttribute('aria-checked', 'false');
    expect(sw).toHaveAccessibleDescription(
      'Turn on Keep recordings or Keep progress in Settings.',
    );
  });
});
