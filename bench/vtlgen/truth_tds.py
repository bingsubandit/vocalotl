"""Truth from the synthesis system itself (lead decision, 2026-12-11).

The transfer function of the TDS model that synthesises the audio is measured by driving
the scaled tube with Gaussian white pressure noise at the first pharynx section (closed
end of the tract, a pressure antinode of every mode) and recording the mouth flow
(tds_set_tube_and_run, one call = one 44.1 kHz time step).  Truth: periodic random-phase multisine, H = Y/X on exact
bins (multisine_h).  Cross-check method: Gaussian noise, H1 = Pxy/Pxx with Welch averaging (measure_h).  Peaks: parabolic.

Glottis: the API gives no glottis input to the TDS call; the model runs with the glottis
section at its closed-glottis area (1e-4 cm^2) and the usual options (piriform fossa on,
soft walls on, turbulence losses on, noise sources off).  So truth is the closed-glottis
resonance set of the same model.  Voicing (open phase) raises F1 slightly in the audio;
that effect is part of what an estimator sees, not of the truth.

Labelling of F1..F3: nearest measured peak to the oral chain-matrix prediction (truth.py)
for the same tube; a token is ambiguous (excluded) when a second peak lies within
AMBIG of the predicted formant, relative.
"""
import numpy as np
import scipy.signal as ss
import vocaltractlab_cython as v
import truth

SR = 44100
SRC_SECTION = 25
AMP = 1000.0
AMBIG = 0.10


def measure_h(tube, dur_s=4.0, seed=1, nperseg=8192, velum=0.0):
    v.tds_set_options(generate_noise_sources=False)
    v.tds_reset_motion()
    n = int(dur_s * SR)
    x = np.random.default_rng(seed).standard_normal(n) * AMP
    y = np.empty(n)
    tl, ta, tart = tube["tube_length"], tube["tube_area"], tube["tube_articulator"]
    inc, tts = tube["incisor_position"], tube["tongue_tip_side_elevation"]
    for i in range(n):
        y[i] = v.tds_set_tube_and_run(tl, ta, tart, inc, velum, tts, False, SRC_SECTION, x[i])["mouth_flow"]
    f, pxy = ss.csd(x, y, SR, nperseg=nperseg)
    _, pxx = ss.welch(x, SR, nperseg=nperseg)
    return f, np.abs(pxy / pxx)


def drive(tube, x, velum=0.0):
    """Mouth flow for a given pressure-source sequence x (dPa) through the TDS path."""
    v.tds_set_options(generate_noise_sources=False)
    v.tds_reset_motion()
    y = np.empty(len(x))
    tl, ta, tart = tube["tube_length"], tube["tube_area"], tube["tube_articulator"]
    inc, tts = tube["incisor_position"], tube["tongue_tip_side_elevation"]
    for i in range(len(x)):
        y[i] = v.tds_set_tube_and_run(tl, ta, tart, inc, velum, tts, False, SRC_SECTION, x[i])["mouth_flow"]
    return y


def multisine_h(tube, seed=1, periods=6, nfft=65536, fmax=6000.0):
    """Truth measurement: periodic random-phase multisine (flat amplitude 0..fmax, rms AMP), nfft samples per period.

    H = Y/X on the exact bins of the last periods averaged (the first is dropped as transient): no leakage, no
    spectral-estimation variance; the seed only changes the phases."""
    rng = np.random.default_rng(seed)
    kmax = int(fmax * nfft / SR)
    spec = np.zeros(nfft // 2 + 1, complex)
    spec[1 : kmax + 1] = np.exp(2j * np.pi * rng.random(kmax))
    x1 = np.fft.irfft(spec, nfft)
    x1 *= AMP / x1.std()
    y = drive(tube, np.tile(x1, periods))
    ys = y[nfft:].reshape(-1, nfft).mean(0)
    f = np.fft.rfftfreq(nfft, 1 / SR)
    return f, np.abs(np.fft.rfft(ys) / np.fft.rfft(x1)), f <= fmax


def pulse_check(tube, f, h, f0, dur_s=6.0, fmax=4500.0):
    """Band-limited pulse train at f0 through the TDS; |Y/X| at the harmonics vs the noise-measured |H| (dB errors)."""
    n = int(dur_s * SR)
    t = np.arange(n) / SR
    kmax = int(fmax * 1.2 / f0)
    x = AMP * sum(np.cos(2 * np.pi * k * f0 * t) for k in range(1, kmax + 1)) / np.sqrt(kmax)
    y = drive(tube, x)
    w = np.hanning(n)
    skip = n // 4  # leave the start-up transient out
    xs, ys, ws, ts = x[skip:], y[skip:], w[skip:], t[skip:]
    errs = []
    for k in range(1, int(fmax / f0) + 1):
        e = np.exp(-2j * np.pi * k * f0 * ts)
        ratio = abs((ys * ws * e).sum() / (xs * ws * e).sum())
        errs.append(20 * np.log10(ratio / np.interp(k * f0, f, h)))
    return np.array(errs)


PROM = 0.5  # ln|H| prominence: keeps formant peaks (>= 0.8 in the JD3 tubes and their scalings), drops numerical ripple


def _peaks_prom(f, h, fmax=6000.0, prom=PROM):
    sel = f <= fmax
    ff, hh = f[sel], np.log(h[sel])
    idx, _ = ss.find_peaks(hh, prominence=prom)
    idx = idx[ff[idx] >= 100.0]
    out = []
    df = ff[1] - ff[0]
    for i in idx:
        a, b, c = hh[i - 1], hh[i], hh[i + 1]
        d = a - 2 * b + c
        out.append(ff[i] + (0.5 * (a - c) / d if d != 0 else 0.0) * df)
    return np.array(out)


def label(f, h, predicted, ambig=AMBIG):
    """Monotone assignment of F1<F2<F3 to peaks minimising sum log^2 distance to the prediction.

    Returns (formants[3], ambiguous flags[3]).  Exhaustive search over ordered peak triples."""
    pk = _peaks_prom(f, h)
    lp, lq = np.log(pk), np.log(np.asarray(predicted))
    n = len(pk)
    best, bi = np.inf, None
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                c = (lp[i] - lq[0]) ** 2 + (lp[j] - lq[1]) ** 2 + (lp[k] - lq[2]) ** 2
                if c < best:
                    best, bi = c, (i, j, k)
    if bi is None:  # fewer than 3 peaks: nothing to label, the vowel is excluded as ambiguous
        return np.full(3, np.nan), np.ones(3, bool)
    out = pk[list(bi)]
    amb = np.zeros(3, bool)
    for m in range(3):
        others = np.delete(pk, bi[m])
        amb[m] = bool(np.any(np.abs(others - predicted[m]) / predicted[m] < ambig))
    return out, amb


def reference_formants(tube):
    """Reference (JD3, k=1) F1..F3: the three lowest prominent H peaks (checked against Burg on steady synthesis, bench/README.md)."""
    f, h, sel = multisine_h(tube)
    return _peaks_prom(f[sel], h[sel])[:3]


def formants_tds(tube, ref_tube=None, ref_f=None, seed=1):
    """Truth F1..F3 of a tube.  Prior for the monotone labelling: the reference formants moved by the oral chain-matrix ratio
    chain(tube) / chain(reference) (the chain model's absolute error cancels in the ratio); without a reference, the chain prediction."""
    f, h, sel = multisine_h(tube, seed=seed)
    f, h = f[sel], h[sel]
    pred = truth.formants(tube["tube_length"], tube["tube_area"], n=3)
    if ref_tube is not None:
        pred = np.asarray(ref_f) * pred / truth.formants(ref_tube["tube_length"], ref_tube["tube_area"], n=3)
    return label(f, h, pred)
