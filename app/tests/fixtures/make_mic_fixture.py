"""The fake microphone of the e2e specs (app/tests/fixtures/mic.wav), made from fixture.wav.

The app's sound check is 5 s (owner, 2026-12-18): 0.8 s quiet, 3 s "aaah", 1.2 s quiet. The fake device plays this file from
the moment the microphone opens, so the first 5 s are a check that fits that protocol (the vowel sits inside 0.8 to 3.8 s), then
8 s of noise (time to continue and press Start), then the Rainbow Passage and the 2 s tail copied from fixture.wav. The file is
as long as fixture.wav (44 s) and the passage starts at 13 s in both, so the specs' timing does not change.
fixture.wav itself stays as it is: the Rust and parity tests read it.
Run (from app/tests/fixtures): python make_mic_fixture.py fixture.wav mic.wav
"""

import sys, wave
import numpy as np
from scipy.signal import lfilter

FS = 16000
rng = np.random.default_rng(2)
src = wave.open(sys.argv[1])
x = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2").astype(float) / 32768


def noise(s):
    return rng.standard_normal(int(s * FS)) * 10 ** (-62 / 20)


def vowel(s, f0=125.0):
    t = np.arange(int(s * FS)) / FS
    y = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 40) if f0 * k < 7500)
    for f, bw in ((730, 90), (1090, 110), (2440, 160)):  # /a/ formants
        r = np.exp(-np.pi * bw / FS)
        y = lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * f / FS), r * r], y)
    env = np.minimum(1, np.minimum(t, t[-1] - t) / 0.1)
    return 0.2 * y / np.abs(y).max() * env


front = np.concatenate([noise(0.9), vowel(2.8) + noise(2.8), noise(1.3), noise(8.0)])  # 0.9 + 2.8 + 1.3 = 5 s, then 8 s
out = np.clip(np.concatenate([front, x[13 * FS :]]), -1, 1)
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(FS)
    w.writeframes((out * 32767).astype("<i2").tobytes())
