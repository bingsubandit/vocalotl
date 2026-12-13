import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { openMic } from './capture';
import { listMics, rememberMic, savedMic } from './micpref';

function stubAudio(
  getUserMedia: (c: MediaStreamConstraints) => Promise<unknown>,
  devices: Partial<MediaDeviceInfo>[] = [],
) {
  const track = {
    label: 'Mic',
    getSettings: () => ({ deviceId: 'dev-b' }),
    stop() {},
  };
  const stream = {
    getAudioTracks: () => [track],
    getTracks: () => [track],
  } as unknown as MediaStream;
  vi.stubGlobal('navigator', {
    mediaDevices: {
      getSupportedConstraints: () => ({}),
      getUserMedia: (c: MediaStreamConstraints) =>
        getUserMedia(c).then(() => stream),
      enumerateDevices: async () => devices,
    },
  });
  class Ctx {
    sampleRate = 48000;
    audioWorklet = { addModule: async () => {} };
    resume = async () => {};
    close = async () => {};
    createMediaStreamSource = () => ({ connect() {} });
  }
  vi.stubGlobal('AudioContext', Ctx);
  vi.stubGlobal(
    'AudioWorkletNode',
    class {
      port = {};
      disconnect() {}
    },
  );
  URL.createObjectURL = () => 'blob:x';
  URL.revokeObjectURL = () => {};
}

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe('microphone choice', () => {
  it('asks for the chosen device exactly', async () => {
    const seen: MediaStreamConstraints[] = [];
    stubAudio(async (c) => void seen.push(c));
    await openMic('dev-b');
    expect(seen).toHaveLength(1);
    expect(seen[0].audio).toMatchObject({ deviceId: { exact: 'dev-b' } });
  });

  it('falls back to the default device when the saved one is gone', async () => {
    const seen: MediaStreamConstraints[] = [];
    stubAudio(async (c) => {
      seen.push(c);
      if ((c.audio as MediaTrackConstraints).deviceId)
        throw new DOMException('gone', 'OverconstrainedError');
    });
    rememberMic('dev-old');
    let fell = 0;
    await openMic('dev-old', () => {
      fell++;
      rememberMic(undefined);
    });
    expect(fell).toBe(1);
    expect(seen).toHaveLength(2);
    expect((seen[1].audio as MediaTrackConstraints).deviceId).toBeUndefined();
    expect(savedMic()).toBeUndefined();
  });

  it('does not hide a refused permission behind the fallback', async () => {
    stubAudio(async () => {
      throw new DOMException('no', 'NotAllowedError');
    });
    await expect(openMic('dev-b')).rejects.toThrow();
  });

  it('remembers the choice and lists inputs without the alias entries', async () => {
    rememberMic('dev-b');
    expect(savedMic()).toBe('dev-b');
    stubAudio(async () => {}, [
      {
        kind: 'audioinput',
        deviceId: 'default',
        label: 'Default - Earbuds',
        groupId: 'g1',
      },
      {
        kind: 'audioinput',
        deviceId: 'dev-a',
        label: 'Earbuds',
        groupId: 'g1',
      },
      {
        kind: 'audioinput',
        deviceId: 'communications',
        label: 'Communications',
        groupId: 'g1',
      },
      { kind: 'audioinput', deviceId: 'dev-b', label: '', groupId: 'g2' },
      { kind: 'audiooutput', deviceId: 'out', label: 'Speakers' },
    ]);
    expect(await listMics()).toEqual([
      { id: 'default', label: 'Default - Earbuds' },
      { id: 'dev-b', label: 'Microphone 2' },
    ]);
  });
});
