"""Source-filter vowel synthesiser with exact ground truth (Klatt-style cascade).

Source: Rosenberg-type glottal flow, differentiated (radiation), with F0 contour,
period jitter, shimmer and aspiration noise. Filter: cascade of 5 formant resonators
at s * reference formants (+ per-speaker and per-token articulation deviations).
"""
import numpy as np
from scipy.signal import lfilter

FS = 16000
# reference-speaker formants F1..F3 (Hz), Hillenbrand-like adult means
VOWELS = {
    "i": (342, 2322, 3000), "I": (427, 2034, 2684), "E": (580, 1799, 2605),
    "ae": (588, 1952, 2601), "a": (768, 1333, 2522), "o": (652, 997, 2538),
    "U": (469, 1122, 2434), "u": (378, 997, 2343), "V": (623, 1200, 2550),
    "er": (474, 1379, 1710),
}
F4_REF, F5_REF = 3500.0, 4500.0
BW = np.array([80.0, 100.0, 130.0, 200.0, 250.0])
DEV_VOWELS = ["i", "E", "a", "o", "u"]
TEST_VOWELS = ["I", "ae", "U", "V", "er"]  # disjoint from dev
F0_BANDS = [(100, 150), (150, 200), (200, 250), (250, 300), (300, 350)]


def ref_formants(v):
    return np.array(VOWELS[v] + (F4_REF, F5_REF), float)


def speaker_dev(rng, vowels):
    """Per-speaker vowel-specific articulation deviation (log, sd 3%)."""
    return {v: rng.normal(0, 0.03, 5) for v in vowels}


def glottal_flow_deriv(phase_inc, rng, shimmer=0.03):
    """phase_inc: per-sample phase increment (f0/fs). Rosenberg flow, differentiated."""
    ph = np.cumsum(phase_inc)
    cyc = np.floor(ph).astype(int)
    p = ph - cyc
    ncyc = cyc.max() + 2
    amp = 1 + shimmer * rng.standard_normal(ncyc)
    tp, tn = 0.40, 0.16
    g = np.zeros_like(p)
    a = p < tp
    g[a] = 0.5 * (1 - np.cos(np.pi * p[a] / tp))
    b = (p >= tp) & (p < tp + tn)
    g[b] = np.cos(0.5 * np.pi * (p[b] - tp) / tn)
    g *= amp[cyc]
    return np.diff(g, prepend=0.0) * FS / 100.0


def f0_contour(rng, f0_mean, dur, fs=FS):
    """Intonation: declination plus a rise-fall accent, about +-2 semitones."""
    n = int(dur * fs)
    t = np.linspace(0, 1, n)
    st = rng.uniform(1.0, 2.5) * np.sin(np.pi * t * rng.uniform(0.8, 1.6) + rng.uniform(0, 1)) \
        - rng.uniform(0, 1.5) * (t - 0.5)
    return f0_mean * 2 ** (st / 12.0)


def synth_token(formants, f0_mean, rng, dur=0.40, jitter=0.008, noise_snr_db=35, asp_db=-28):
    f0 = f0_contour(rng, f0_mean, dur)
    n = len(f0)
    # period jitter: piecewise-constant multiplicative factor per ~period
    per = max(1, int(FS / f0_mean))
    jf = np.repeat(1 + jitter * rng.standard_normal(n // per + 2), per)[:n]
    src = glottal_flow_deriv(f0 * jf / FS, rng)
    src = src + 10 ** (asp_db / 20) * src.std() * rng.standard_normal(n)
    y = src
    for F, B in zip(formants, BW):
        if F > 0.45 * FS:
            continue
        C = -np.exp(-2 * np.pi * B / FS)
        Bc = 2 * np.exp(-np.pi * B / FS) * np.cos(2 * np.pi * F / FS)
        A = 1 - Bc - C
        y = lfilter([A], [1, -Bc, -C], y)
    y = y / np.abs(y).max()
    y = y + 10 ** (-noise_snr_db / 20) * y.std() * rng.standard_normal(n)
    return y.astype(np.float64), f0


def make_set(seed, vowels, n_speakers, scale_range=(0.8, 1.25)):
    """Token dicts. Within a (speaker, vowel) the formants and the noise seed are identical across
    F0 bands, so any change of the estimate with F0 band is caused by F0 alone."""
    rng = np.random.default_rng(seed)
    toks = []
    for sp in range(n_speakers):
        s = float(np.exp(rng.uniform(np.log(scale_range[0]), np.log(scale_range[1]))))
        dev = speaker_dev(rng, vowels)
        for v in vowels:
            F = s * ref_formants(v) * np.exp(dev[v] + rng.normal(0, 0.02, 5))
            nseed = int(rng.integers(1 << 30))
            f0u = rng.uniform(0, 1)
            for bi, (lo, hi) in enumerate(F0_BANDS):
                f0m = lo + f0u * (hi - lo)
                x, f0 = synth_token(F, f0m, np.random.default_rng(nseed))
                toks.append(dict(spk=sp, s=s, vowel=v, band=bi, f0m=f0m, x=x, f0=f0, F=F))
    return toks
