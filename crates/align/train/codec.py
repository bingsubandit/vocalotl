"""Lossy codec round trips through ffmpeg (phone / messenger / recorder chains). Delay is removed by cross-correlation so labels stay valid.
Training codecs and held-out test codecs are disjoint (train: mp3, opus, gsm, g722, mulaw; test: aac, vorbis, speex)."""
import os, subprocess, tempfile, shutil
import numpy as np, soundfile as sf
from scipy import signal

SR = 16000
TRAIN = ['mp3', 'opus', 'gsm', 'g722', 'mulaw']
TEST = ['aac', 'vorbis', 'speex']


def spec(name, rng):
    """-> (extra input args, encoder args, ext). rng picks the bitrate."""
    if name == 'mp3':
        return ['-c:a', 'libmp3lame', '-b:a', '%dk' % rng.choice([24, 32, 48, 64, 96])], 'mp3'
    if name == 'opus':
        return ['-c:a', 'libopus', '-b:a', '%dk' % rng.choice([8, 12, 16, 24, 32]), '-application', 'voip'], 'ogg'
    if name == 'gsm':
        return ['-ar', '8000', '-c:a', 'libgsm'], 'gsm'
    if name == 'g722':
        return ['-c:a', 'g722'], 'wav'
    if name == 'mulaw':
        return ['-ar', '8000', '-c:a', 'pcm_mulaw'], 'wav'
    if name == 'aac':
        return ['-c:a', 'aac', '-b:a', '%dk' % rng.choice([16, 24, 32, 48])], 'm4a'
    if name == 'vorbis':
        return ['-c:a', 'libvorbis', '-q:a', '%d' % rng.choice([-1, 0, 1, 2])], 'ogg'
    if name == 'speex':
        return ['-ar', '16000', '-c:a', 'libspeex', '-q:a', '%d' % rng.choice([2, 4, 6])], 'ogg'
    raise KeyError(name)


def available(names):
    out = subprocess.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout
    need = {'mp3': 'libmp3lame', 'opus': 'libopus', 'gsm': 'libgsm', 'g722': 'g722', 'mulaw': 'pcm_mulaw',
            'aac': ' aac ', 'vorbis': 'libvorbis', 'speex': 'libspeex'}
    return [n for n in names if need[n] in out]


def lag_of(x, y):
    """Samples by which y is delayed relative to x (4 kHz low-passed cross-correlation, +-400 ms)."""
    a = signal.resample_poly(x, 1, 4); b = signal.resample_poly(y, 1, 4)
    sos = signal.butter(4, 1500, fs=4000, output='sos')
    a = signal.sosfilt(sos, a); b = signal.sosfilt(sos, b)
    n = min(len(a), len(b))
    c = signal.correlate(b[:n], a[:n], mode='full', method='fft')
    lags = np.arange(-n+1, n)
    m = np.abs(lags) <= 1600
    return int(lags[m][np.argmax(c[m])])*4


def roundtrip(x, name, rng, tmp):
    args, ext = spec(name, rng)
    pin, pout, pdec = [os.path.join(tmp, f) for f in ('in.wav', 'out.' + ext, 'dec.wav')]
    sf.write(pin, np.clip(x, -1, 1), SR, subtype='PCM_16')
    r = subprocess.run(['ffmpeg', '-y', '-threads', '1', '-loglevel', 'error', '-i', pin] + args + [pout], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-300:])
    r = subprocess.run(['ffmpeg', '-y', '-threads', '1', '-loglevel', 'error', '-i', pout, '-ar', str(SR), '-ac', '1', pdec], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-300:])
    y = sf.read(pdec, dtype='float32')[0]
    if y.ndim > 1:
        y = y[:, 0]
    lag = lag_of(x, y)
    y = y[lag:] if lag > 0 else np.concatenate([np.zeros(-lag, np.float32), y])
    y = y[:len(x)] if len(y) >= len(x) else np.concatenate([y, np.zeros(len(x)-len(y), np.float32)])
    return y.astype(np.float32), lag


class Tmp:
    def __enter__(self):
        base = '/dev/shm' if os.path.isdir('/dev/shm') else None
        self.d = tempfile.mkdtemp(dir=base)
        return self.d

    def __exit__(self, *a):
        shutil.rmtree(self.d, ignore_errors=True)
