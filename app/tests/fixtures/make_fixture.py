"""Synthetic test recording for the app tests (no real person's voice, nothing to license).

Layout of fixture.wav (16 kHz, mono, 16 bit): the session check (2.5 s noise, 4 s held vowel, 2.5 s noise) as the app
asks for it, then 4 s of noise (time for the person or test to start the reading), the Rainbow Passage read by the public-domain LJ Speech voice of Piper
(piper-tts, en_US-ljspeech-medium), then 2 s of noise. Noise is white at -62 dBFS rms (a quiet room).
Run: pip install piper-tts scipy numpy; python -m piper.download_voices en_US-ljspeech-medium;
     python make_fixture.py PIPER_OUT.wav fixture.wav   (PIPER_OUT.wav: `python -m piper -m en_US-ljspeech-medium -f PIPER_OUT.wav < rainbow.txt`)
"""

import sys, wave
import numpy as np
from scipy.signal import lfilter, resample_poly

FS = 16000
rng = np.random.default_rng(1)
src = wave.open(sys.argv[1])
x = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2").astype(float) / 32768
x = resample_poly(x, FS, src.getframerate())
x *= 0.3 / np.abs(x).max()


def noise(s):
    return rng.standard_normal(int(s * FS)) * 10 ** (-62 / 20)


def vowel(s, f0=125.0):
    t = np.arange(int(s * FS)) / FS
    src = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 40) if f0 * k < 7500)
    y = src
    for f, bw in ((730, 90), (1090, 110), (2440, 160)):  # /a/ formants
        r = np.exp(-np.pi * bw / FS)
        y = lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * f / FS), r * r], y)
    env = np.minimum(1, np.minimum(t, t[-1] - t) / 0.1)
    return 0.2 * y / np.abs(y).max() * env


out = np.concatenate(
    [
        noise(2.5),
        vowel(4.0) + noise(4.0),
        noise(2.5),
        noise(4.0),
        x + noise(len(x) / FS),
        noise(2.0),
    ]
)
out = np.clip(out, -1, 1)
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(FS)
    w.writeframes((out * 32767).astype("<i2").tobytes())
