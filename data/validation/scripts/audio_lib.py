"""Audio-side measurements of the M2 data validation (pure functions, unit-tested in tests/test_validation.py).
Each is an established method; the choice and reason are in data/validation/README.md."""

import math

import numpy as np


# ---- band limit (upsampled phone audio, MP3 low-pass) --------------------------------------------------------------------------------------
def band_limit(
    x,
    fs,
    win_s=0.032,
    smooth_hz=250.0,
    step_hz=100.0,
    width_hz=300.0,
    min_drop_db=15.0,
    lo_hz=3000.0,
):
    """Long-term average spectrum (Welch, Hann) of the whole file; a low-pass shows as a cliff: the largest drop between the mean dB of the
    `width_hz` below a frequency and of the `width_hz` above it, searched from `lo_hz` to `Nyquist - width_hz`. The file is band-limited when the
    drop is at least `min_drop_db` AND the spectrum stays below the pre-cliff level minus half the drop up to the Nyquist (a real roll-off
    does not come back). Returns dict(cutoff_hz, drop_db, band_limited); cutoff_hz is None when no cliff. Codec and resampler low-passes
    (MP3 encoders, telephone-to-wideband upsampling) are near brick-wall, tens of dB within a few hundred Hz; natural speech roll-off above
    3 kHz is a few dB per 500 Hz, which the report shows as the distribution of `drop_db` in unflagged files."""
    from scipy.signal import welch

    n = int(win_s * fs)
    n = 1 << (n - 1).bit_length()
    f, p = welch(x, fs=fs, window="hann", nperseg=n, noverlap=n // 2)
    db = 10 * np.log10(p + 1e-20)
    nyq = fs / 2
    freqs = np.arange(lo_hz, nyq - width_hz, step_hz)
    if len(freqs) < 3:
        return {"cutoff_hz": None, "drop_db": 0.0, "band_limited": False}

    def mean_db(a, b):
        m = (f >= a) & (f < b)
        return 10 * np.log10(np.mean(10 ** (db[m] / 10))) if m.any() else np.nan

    drops = np.array(
        [mean_db(c - width_hz, c) - mean_db(c, c + width_hz) for c in freqs]
    )
    i = int(np.nanargmax(drops))
    c, d = float(freqs[i]), float(drops[i])
    above = db[(f >= c + width_hz) & (f <= nyq * 0.98)]
    below = mean_db(c - width_hz, c)
    ok = d >= min_drop_db and (
        len(above) == 0 or np.percentile(above, 95) <= below - d / 2
    )
    return {"cutoff_hz": c if ok else None, "drop_db": d, "band_limited": bool(ok)}


# ---- F0 comparison ------------------------------------------------------------------------------------------------------------------------
def st(hz):
    return 12 * np.log2(np.asarray(hz, float) / 100.0)


def octave_jump_rate(f0, lo_st=10.5, hi_st=13.5):
    """Share of consecutive voiced frame pairs (both > 0) whose F0 jumps by about an octave (10.5 to 13.5 semitones, either direction): the
    signature of a pitch tracker doubling or halving. 10 ms hop, so a real octave step between adjacent frames does not occur in speech."""
    f0 = np.asarray(f0, float)
    a, b = f0[:-1], f0[1:]
    m = (a > 0) & (b > 0)
    if not m.any():
        return None
    d = np.abs(st(b[m]) - st(a[m]))
    return float(np.mean((d >= lo_st) & (d <= hi_st)))


def low_f0_rate(f0, hz=75.0):
    """Creak proxy: share of voiced frames at or below `hz`. Modal speech F0 of adult men starts near 75 Hz; frames below it are vocal fry
    or tracker halving. A proxy, not Kane et al. 2013 creak detection (that needs the waveform); the report says so."""
    f0 = np.asarray(f0, float)
    v = f0[f0 > 0]
    return float(np.mean(v <= hz)) if len(v) else None


def f0_agreement(a, b, hop_a, hop_b):
    """Frame-level comparison of two F0 tracks on the common 10 ms grid: voiced in both, gross pitch error (Rabiner et al. 1976: more than 20%
    off, i.e. 3.4 semitones), octave error (an error of 10.5 to 13.5 semitones), and the median absolute error of the rest in cents."""
    n = int(min(len(a) * hop_a, len(b) * hop_b) / 0.01)
    ia = np.minimum((np.arange(n) * 0.01 / hop_a).round().astype(int), len(a) - 1)
    ib = np.minimum((np.arange(n) * 0.01 / hop_b).round().astype(int), len(b) - 1)
    x, y = np.asarray(a, float)[ia], np.asarray(b, float)[ib]
    both = (x > 0) & (y > 0)
    if both.sum() < 5:
        return None
    d = np.abs(st(x[both]) - st(y[both]))
    gross = d > 12 * math.log2(1.2)
    octv = (d >= 10.5) & (d <= 13.5)
    return {
        "n_both": int(both.sum()),
        "gross_error": float(gross.mean()),
        "octave_error": float(octv.mean()),
        "median_abs_cents": float(100 * np.median(d[~gross]))
        if (~gross).any()
        else None,
    }


# ---- vowel-label check ----------------------------------------------------------------------------------------------------------------
def classify_tokens(Z, labels, folds, ci_q=(0.95, 0.999)):
    """Does a token's scaled formant pattern match its label better than the other vowels'?
    Z: (n, 2) scaled (ln F1 - ln s, ln F2 - ln s); labels: n vowel labels; folds: n fold ids (speaker folds).
    Per vowel a Gaussian (mean, covariance) fitted on the OTHER folds (cross-fitting, so a token never helps classify itself), in two passes: the
    second pass refits on the tokens the first pass did not call mismatches (so that mislabelled tokens do not widen the classes they hide in;
    the usual trimmed refit of confident-learning style label cleaning, Northcutt et al. 2021). A token is a mismatch when another vowel has a
    smaller Mahalanobis distance plus log-determinant (Gaussian discriminant, equal priors); it is a gross mismatch when its own label's
    squared distance exceeds the chi2(2) 99.9% point and some other vowel's is below the 95% point. Returns (mismatch, gross, predicted).
    Natural vowel overlap is part of the rate: it is an upper bound of the label error."""
    from scipy.stats import chi2

    Z, labels, folds = np.asarray(Z, float), np.asarray(labels), np.asarray(folds)
    vs = sorted(set(labels))
    c95, c999 = chi2.ppf(ci_q[0], 2), chi2.ppf(ci_q[1], 2)

    def one_pass(trust):
        mism = np.zeros(len(Z), bool)
        gross = np.zeros(len(Z), bool)
        pred = np.empty(len(Z), dtype=object)
        for fo in sorted(set(folds), key=str):
            te = folds == fo
            tr = ~te & trust
            mu, ic, ld = {}, {}, {}
            for v in vs:
                X = Z[tr & (labels == v)]
                if len(X) < 20:
                    continue
                mu[v] = X.mean(0)
                S = np.cov(X.T) + 1e-9 * np.eye(2)
                ic[v] = np.linalg.inv(S)
                ld[v] = math.log(np.linalg.det(S))
            use = [v for v in vs if v in mu]
            if not use:
                continue
            D = np.stack(
                [
                    np.einsum("ij,jk,ik->i", Z[te] - mu[v], ic[v], Z[te] - mu[v])
                    for v in use
                ],
                1,
            )
            best = np.array(use, dtype=object)[
                (D + np.array([ld[v] for v in use])).argmin(1)
            ]
            pred[te] = best
            mism[te] = best != labels[te]
            own = np.array([use.index(l) if l in use else -1 for l in labels[te]])
            d_own = np.where(
                own >= 0, D[np.arange(te.sum()), np.maximum(own, 0)], np.inf
            )
            other = D.copy()
            other[np.arange(te.sum())[own >= 0], own[own >= 0]] = np.inf
            gross[te] = (d_own > c999) & (other.min(1) < c95)
        return mism, gross, pred

    mism, gross, pred = one_pass(np.ones(len(Z), bool))
    return one_pass(~mism)


# ---- reliability -----------------------------------------------------------------------------------------------------------------------------
def split_half(a, b):
    """Pearson r of the two halves and its Spearman-Brown step-up to the full amount of data (2r/(1+r)); plus Spearman rho. NaN pairs dropped."""
    from scipy.stats import spearmanr

    a, b = np.asarray(a, float), np.asarray(b, float)
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 5:
        return None
    r = float(np.corrcoef(a[m], b[m])[0, 1])
    return {
        "n": int(m.sum()),
        "r": r,
        "spearman_brown": 2 * r / (1 + r) if r > -1 else None,
        "spearman_rho": float(spearmanr(a[m], b[m])[0]),
        "median_abs_diff": float(np.median(np.abs(a[m] - b[m]))),
    }


# ---- speaker embeddings ----------------------------------------------------------------------------------------------------------------
def unit(E):
    E = np.asarray(E, float)
    return E / np.linalg.norm(E, axis=-1, keepdims=True)


def genuine_impostor_threshold(gen, imp):
    """Score where the genuine and impostor densities cross (equal priors: the Bayes decision point). Gaussian fits to the two score samples
    (cosine similarities); returns the larger root between the two means, or the midpoint if the fits do not cross there."""
    mg, sg, mi, si = np.mean(gen), np.std(gen) + 1e-9, np.mean(imp), np.std(imp) + 1e-9
    a = 1 / (2 * si**2) - 1 / (2 * sg**2)
    b = mg / sg**2 - mi / si**2
    c = mi**2 / (2 * si**2) - mg**2 / (2 * sg**2) + math.log(si / sg)
    if abs(a) < 1e-12:
        return float(-c / b) if b else float((mg + mi) / 2)
    roots = np.roots([a, b, c])
    roots = [
        r.real
        for r in roots
        if abs(r.imag) < 1e-9 and min(mg, mi) <= r.real <= max(mg, mi)
    ]
    return float(roots[0]) if roots else float((mg + mi) / 2)
