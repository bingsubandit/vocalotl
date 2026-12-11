"""Log-mel front-end of the small custom model (mirrored exactly in wasm/src/lib.rs).
16 kHz, 25 ms Hann (400 samples, periodic), hop 10 ms, no centring (frame t covers [160 t, 160 t + 400)), 512-pt FFT,
power spectrum, 40 HTK mel bands 60-7600 Hz (triangular, unnormalised), log(mel + 1e-6), then per-utterance mean/variance
normalisation per band. Frame t is centred at 10 ms * t + 12.5 ms."""
import numpy as np
NMEL, NFFT, WIN, HOP, FMIN, FMAX = 40, 512, 400, 160, 60.0, 7600.0
def mel_fb():
    mel = lambda f: 2595*np.log10(1+f/700); inv = lambda m: 700*(10**(m/2595)-1)
    pts = inv(np.linspace(mel(FMIN), mel(FMAX), NMEL+2)); freqs = np.arange(NFFT//2+1)*16000/NFFT
    fb = np.zeros((NMEL, NFFT//2+1))
    for i in range(NMEL):
        l, c, r = pts[i:i+3]
        fb[i] = np.clip(np.minimum((freqs-l)/(c-l), (r-freqs)/(r-c)), 0, None)
    return fb.astype(np.float32)
FB = mel_fb()
HANN = (0.5-0.5*np.cos(2*np.pi*np.arange(WIN)/WIN)).astype(np.float32)
def logmel(x):
    n = 1+(len(x)-WIN)//HOP
    idx = np.arange(WIN)[None]+HOP*np.arange(n)[:, None]
    fr = x[idx]*HANN
    p = np.abs(np.fft.rfft(fr, NFFT, axis=1))**2
    m = np.log(p.astype(np.float32)@FB.T+1e-6)
    return ((m-m.mean(0))/(m.std(0)+1e-5)).astype(np.float32)
