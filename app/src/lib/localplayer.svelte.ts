// Plays your own stored recording through one audio element (a WAV blob made from the Int16 samples), with seeking for
// the scrubbable waveform. Same surface as the reference-clip player (`PlaySource`), and it takes part in the
// "one clip at a time" rule (`claim`).
import {
  claim,
  register,
  type PlayState,
  type PlaySource,
} from './player.svelte';
import { encodeWav } from './pcm';
import type { AudioRecord } from './storage';

export class LocalPlayer implements PlaySource {
  current = $state('');
  state = $state<PlayState>('idle');
  #audio: HTMLAudioElement | null = null;
  #urls = new Map<string, string>();
  #pending: number | null = null;
  readonly #load: (id: string) => Promise<AudioRecord | null>;
  readonly #make: () => HTMLAudioElement;

  constructor(
    load: (id: string) => Promise<AudioRecord | null>,
    make: () => HTMLAudioElement = () => new Audio(),
  ) {
    this.#load = load;
    this.#make = make;
    register(this);
  }

  #element() {
    if (this.#audio) return this.#audio;
    const a = this.#make();
    a.preload = 'auto';
    a.addEventListener('playing', () => (this.state = 'playing'));
    a.addEventListener('ended', () => {
      const then = this.#then;
      this.#end();
      then?.();
    });
    a.addEventListener('loadedmetadata', () => {
      if (this.#pending !== null && Number.isFinite(a.duration)) {
        a.currentTime = this.#pending * a.duration;
        this.#pending = null;
      }
    });
    a.addEventListener('error', () => {
      if (this.current) this.state = 'error';
    });
    this.#audio = a;
    return a;
  }

  /// Called once when the recording ends by itself (not when stopped or replaced): "me, then this voice".
  #then: (() => void) | null = null;

  #end() {
    this.#then = null;
    this.current = '';
    this.state = 'idle';
    this.#pending = null;
  }

  async #url(id: string): Promise<string | null> {
    const have = this.#urls.get(id);
    if (have) return have;
    const rec = await this.#load(id);
    if (!rec) return null;
    const url = URL.createObjectURL(
      new Blob([encodeWav(rec.pcm, rec.rate) as BlobPart], {
        type: 'audio/wav',
      }),
    );
    this.#urls.set(id, url);
    return url;
  }

  /// Play `id` to its end, then call `then` (never after a stop or when another clip takes over).
  async playThen(id: string, then: () => void) {
    await this.play(id);
    if (this.current === id) this.#then = then;
  }

  /// Start playing `id` from the fraction `from` (0 to 1) of its length.
  async play(id: string, from = 0) {
    claim(this);
    this.#then = null;
    this.#element().pause();
    this.current = id;
    this.state = 'loading';
    this.#pending = from > 0 ? from : null;
    const url = await this.#url(id);
    if (this.current !== id) return; // stopped or replaced while loading
    if (!url) {
      this.state = 'error';
      return;
    }
    const a = this.#element();
    a.src = url;
    try {
      await a.play();
    } catch (e) {
      if (
        (e as { name?: string })?.name !== 'AbortError' &&
        this.current === id
      )
        this.state = 'error';
    }
  }

  stop() {
    this.#audio?.pause();
    this.#end();
  }

  toggle(id: string) {
    if (this.current === id && this.state !== 'error') this.stop();
    else void this.play(id);
  }

  /// Jump to the fraction `f` of the recording `id`; starts playing from there when it is not playing.
  seek(id: string, f: number) {
    const x = Math.min(1, Math.max(0, f));
    const a = this.#audio;
    if (this.current === id && a && Number.isFinite(a.duration)) {
      a.currentTime = x * a.duration;
      if (a.paused) void a.play().catch(() => {});
    } else if (this.current === id) this.#pending = x;
    else void this.play(id, x);
  }

  position(): { t: number; d: number } {
    const a = this.#audio;
    return a ? { t: a.currentTime || 0, d: a.duration } : { t: 0, d: NaN };
  }

  progress(): number {
    const { t, d } = this.position();
    return Number.isFinite(d) && d > 0 ? Math.min(1, t / d) : 0;
  }

  active(id: string) {
    return this.current === id && this.state !== 'error';
  }

  /// Forget the cached blob of a deleted recording.
  forget(id: string) {
    if (this.current === id) this.stop();
    const u = this.#urls.get(id);
    if (u) URL.revokeObjectURL(u);
    this.#urls.delete(id);
  }
}

import { loadAudio } from './storage';
/// The app's one player of your own recordings.
export const localPlayer = new LocalPlayer(loadAudio);
