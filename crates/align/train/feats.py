"""Log-mel front-end, python mirror of src/features.rs (see there for the definition)."""
import numpy as np
NMEL, NFFT, WIN, HOP_S = 40, 512, 400, 160
FMIN, FMAX = 60.0, 7600.0
PCTL = 0.999
RANGE = 18.42          # nats = 8 decades of log10 power / 2.3026 * ... (Whisper: 8 in log10 amplitude-squared units -> 80 dB): 80 dB = 18.42 nats


def mel_fb():
    mel = lambda f: 2595*np.log10(1+f/700)
    inv = lambda m: 700*(10**(m/2595)-1)
    pts = inv(np.linspace(mel(FMIN), mel(FMAX), NMEL+2))
    freqs = np.arange(NFFT//2+1)*16000/NFFT
    fb = np.zeros((NMEL, NFFT//2+1))
    for i in range(NMEL):
        l, c, r = pts[i:i+3]
        fb[i] = np.clip(np.minimum((freqs-l)/(c-l), (r-freqs)/(r-c)), 0, None)
    return fb.astype(np.float32)


FB = mel_fb()
HANN = (0.5-0.5*np.cos(2*np.pi*np.arange(WIN)/WIN)).astype(np.float32)


def n_frames(n):
    return 0 if n < WIN else 1+(n-WIN)//HOP_S


def raw_logmel(x):
    n = n_frames(len(x))
    idx = np.arange(WIN)[None]+HOP_S*np.arange(n)[:, None]
    fr = x[idx].astype(np.float32)*HANN
    p = np.abs(np.fft.rfft(fr, NFFT, axis=1))**2
    return np.log(p.astype(np.float32)@FB.T+1e-6).astype(np.float32)


def normalise(m, scale, rng=RANGE):
    k = int(np.floor((m.size-1)*PCTL))
    ref = np.partition(m.ravel(), k)[k]
    m = np.maximum(m, ref-rng)
    return ((m-m.mean(0, dtype=np.float64).astype(np.float32))/scale).astype(np.float32)


def features(x, scale):
    return normalise(raw_logmel(x), scale)
