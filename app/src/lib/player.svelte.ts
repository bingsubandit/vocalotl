// One shared audio element for the reference clips: one clip plays at a time, and a clip is fetched only when played.
// Clips are built in two formats (data/clips/README.md): Opus in WebM and AAC in MP4. The browser picks by canPlayType;
// an Opus load error falls back to AAC once.
export type ClipFormat = { dir: 'webm' | 'm4a'; ext: string };
const OPUS: ClipFormat = { dir: 'webm', ext: 'webm' };
const AAC: ClipFormat = { dir: 'm4a', ext: 'm4a' };

export function chooseFormat(
  a: Pick<HTMLAudioElement, 'canPlayType'>,
): ClipFormat {
  return a.canPlayType('audio/webm; codecs="opus"') ? OPUS : AAC;
}

/// What the play ring (ClipButton) needs from a player; the reference clips and your own recording both provide it.
export interface PlaySource {
  readonly current: string;
  readonly state: PlayState;
  active(id: string): boolean;
  toggle(id: string): void;
  position(): { t: number; d: number };
  progress(): number;
}

// One clip plays at a time across every player: starting one stops the others.
const group = new Set<{ stop(): void }>();
export function claim(self: { stop(): void }) {
  for (const o of group) if (o !== self) o.stop();
}
export function register(p: { stop(): void }) {
  group.add(p);
}

export type PlayState = 'idle' | 'loading' | 'playing' | 'error';

export class ClipPlayer {
  /** Clip name now loading or playing ('' when none). */
  current = $state('');
  state = $state<PlayState>('idle');
  #audio: HTMLAudioElement | null = null;
  #fmt: ClipFormat = OPUS;
  #retried = false;
  readonly #base: string;
  readonly #make: () => HTMLAudioElement;

  constructor(base: string, make: () => HTMLAudioElement = () => new Audio()) {
    this.#base = base;
    this.#make = make;
    register(this);
  }

  #url(id: string) {
    return `${this.#base}clips/${this.#fmt.dir}/${id}.${this.#fmt.ext}`;
  }

  #element() {
    if (this.#audio) return this.#audio;
    const a = this.#make();
    a.preload = 'none';
    a.addEventListener('playing', () => (this.state = 'playing'));
    a.addEventListener('ended', () => this.#end());
    a.addEventListener('error', () => {
      if (!this.current) return;
      if (!this.#retried && this.#fmt === OPUS) {
        this.#retried = true;
        this.#fmt = AAC;
        this.#start(this.current);
      } else this.state = 'error';
    });
    this.#fmt = chooseFormat(a);
    this.#audio = a;
    return a;
  }

  #end() {
    this.current = '';
    this.state = 'idle';
  }

  #start(id: string) {
    const a = this.#element();
    a.src = this.#url(id);
    this.state = 'loading';
    void Promise.resolve(a.play()).catch((e: unknown) => {
      if (
        (e as { name?: string })?.name !== 'AbortError' &&
        this.current === id
      )
        this.state = 'error';
    });
  }

  play(id: string) {
    claim(this);
    this.#element().pause();
    this.#retried = false;
    this.current = id;
    this.#start(id);
  }

  stop() {
    this.#audio?.pause();
    this.#end();
  }

  /** Play a clip, or stop it when it is the one playing. */
  toggle(id: string) {
    if (this.current === id && this.state !== 'error') this.stop();
    else this.play(id);
  }

  /** Playback position of the current clip: seconds played and total seconds (NaN until the length is known). */
  position(): { t: number; d: number } {
    const a = this.#audio;
    return a ? { t: a.currentTime || 0, d: a.duration } : { t: 0, d: NaN };
  }

  /** Fraction played of the current clip, 0 to 1 (0 until the length is known). */
  progress(): number {
    const { t, d } = this.position();
    return Number.isFinite(d) && d > 0 ? Math.min(1, t / d) : 0;
  }

  /** True while this clip is loading or playing. */
  active(id: string) {
    return this.current === id && this.state !== 'error';
  }
}

export const player = new ClipPlayer(import.meta.env.BASE_URL);
