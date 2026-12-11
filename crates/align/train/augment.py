"""Waveform augmentation for the aligner: microphone response / band limiting, room impulse responses (real, simulated,
synthetic), additive noise at a random SNR, gain and clipping, and (pre-rendered, see prep_pools.py) lossy codecs.
Everything operates on 16 kHz float32 mono and keeps the length and the timing of the speech."""
import numpy as np
from scipy import signal

SR = 16000


class NoisePool:
    """Concatenated noise recordings (int16) with offsets. sample(rng, n) -> n samples (random file, random offset, wrapped)."""
    def __init__(self, data, offsets):
        self.data, self.off = data, np.asarray(offsets)       # off has len = files + 1
        self.len = np.diff(self.off)

    def __len__(self):
        return len(self.len)

    def sample(self, rng, n):
        i = rng.choice(len(self.len), p=self.len/self.len.sum())
        a, b = self.off[i], self.off[i+1]
        s = rng.integers(0, b-a)
        idx = (s+np.arange(n)) % (b-a)
        return self.data[a:b][idx].astype(np.float32)/32768.0


def coloured_noise(rng, n):
    """White to brown noise with a random spectral slope (0 to -2 in power per octave roughly) and a random high cut."""
    w = rng.standard_normal(n).astype(np.float32)
    f = np.fft.rfft(w); fr = np.fft.rfftfreq(n, 1/SR); fr[0] = fr[1]
    slope = rng.uniform(0, 1.0)
    f = f/np.maximum(fr/200.0, 1.0)**slope
    return np.fft.irfft(f, n).astype(np.float32)


def synth_rir(rng):
    """Exponentially decaying noise tail with a direct path and a few early reflections. RT60 0.15 - 1.2 s, random direct-to-reverberant ratio."""
    rt = rng.uniform(0.15, 1.2); n = int(min(rt*1.2, 1.5)*SR)
    t = np.arange(n)/SR
    tail = rng.standard_normal(n)*np.exp(-6.9*t/rt)
    tail[:int(0.004*SR)] = 0
    tail /= np.sqrt((tail**2).sum())+1e-9
    h = tail*10**(rng.uniform(-12, 3)/20)             # reverberant energy relative to the direct path (-12 .. +3 dB)
    h[0] += 1.0
    for _ in range(rng.integers(0, 6)):
        h[rng.integers(int(0.002*SR), int(0.04*SR))] += rng.uniform(-0.5, 0.5)
    return (h/np.sqrt((h**2).sum())).astype(np.float32)


def apply_rir(x, h):
    """Convolve and keep the length. The impulse response is cut at its main peak so speech timing is unchanged."""
    p = int(np.argmax(np.abs(h))); h = h[p:]
    h = h/(np.sqrt((h**2).sum())+1e-9)
    return signal.fftconvolve(x, h)[:len(x)].astype(np.float32)


def random_eq(x, rng, lp=True, hp=True, tilt_db=6.0):
    """Mic / phone frequency response: random high-pass (60-300 Hz), low-pass (3.4-7.5 kHz) and smooth random gains."""
    n = len(x); f = np.fft.rfft(x); fr = np.fft.rfftfreq(n, 1/SR)
    g = np.zeros_like(fr)
    knots = np.array([0, 250, 500, 1000, 2000, 4000, 8000.0])
    gains = rng.uniform(-tilt_db, tilt_db, len(knots))
    g += np.interp(np.log2(np.maximum(fr, 1)/125), np.log2(np.maximum(knots, 1)/125), gains)
    mag = 10**(g/20)
    if hp:
        fc = np.exp(rng.uniform(np.log(60), np.log(300))); order = rng.integers(1, 4)
        mag *= 1/np.sqrt(1+(fc/np.maximum(fr, 1))**(2*order))
    if lp:
        fc = rng.uniform(3400, 7500); order = rng.integers(2, 9)
        mag *= 1/np.sqrt(1+(fr/fc)**(2*order))
    return np.fft.irfft(f*mag, n).astype(np.float32)


def add_noise(x, noise, snr_db):
    px = np.mean(x**2)+1e-12; pn = np.mean(noise**2)+1e-12
    return x+noise*np.sqrt(px/(pn*10**(snr_db/10)))


def gain_clip(x, rng, p_clip=0.1):
    x = x*10**(rng.uniform(-30, 6)/20)
    if rng.random() < p_clip:
        lim = rng.uniform(0.05, 0.5)*max(np.abs(x).max(), 1e-6)
        x = np.clip(x, -lim, lim)
    return np.clip(x, -1.0, 1.0).astype(np.float32)


class Augmenter:
    """cfg: probabilities of each stage. noise/rirs pools are given per split by the caller."""
    def __init__(self, noise, rirs, p_eq=0.6, p_rir=0.5, p_noise=0.75, p_synth_rir=0.35, snr=(0, 30), p_colour=0.15):
        self.noise, self.rirs = noise, rirs
        self.p_eq, self.p_rir, self.p_noise, self.p_synth, self.snr, self.p_colour = p_eq, p_rir, p_noise, p_synth_rir, snr, p_colour

    def __call__(self, x, rng):
        if rng.random() < self.p_eq:
            x = random_eq(x, rng)
        if rng.random() < self.p_rir:
            h = synth_rir(rng) if (rng.random() < self.p_synth or not self.rirs) else self.rirs[rng.integers(len(self.rirs))]
            x = apply_rir(x, h)
        if rng.random() < self.p_noise:
            nz = coloured_noise(rng, len(x)) if (rng.random() < self.p_colour or self.noise is None) else self.noise.sample(rng, len(x))
            x = add_noise(x, nz, rng.uniform(*self.snr))
        return gain_clip(x, rng)
