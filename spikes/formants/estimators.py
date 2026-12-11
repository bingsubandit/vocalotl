"""Formant estimators. Each takes a token and a ceiling, returns (F[nf,3], bwrel[nf]) at frame centres."""
import numpy as np
from scipy.signal import resample_poly
from math import gcd
import parselmouth
from synth import FS

HOP, WIN = 0.010, 0.025
CEILS = [4500, 5000, 5500, 6000, 6500]


def frame_times(dur):
    n = int((dur * 0.7 - WIN) / HOP)  # middle 70% only (avoid on/offsets)
    t0 = dur * 0.15 + WIN / 2
    return t0 + HOP * np.arange(max(n, 1))


def poles_to_formants(a, fs, nform=3):
    r = np.roots(a)
    r = r[np.imag(r) > 1e-6]
    f = np.angle(r) * fs / (2 * np.pi)
    bw = -np.log(np.abs(r)) * fs / np.pi
    ok = (f > 50) & (f < fs / 2 - 50)
    f, bw = f[ok], bw[ok]
    o = np.argsort(f)
    f, bw = f[o][:nform], bw[o][:nform]
    if len(f) < nform:
        return np.full(nform, np.nan), np.full(nform, np.nan)
    return f, bw


def levinson(r, p):
    a = np.zeros(p + 1); a[0] = 1.0; e = r[0] + 1e-12
    for i in range(1, p + 1):
        k = -(r[i] + a[1:i] @ r[i - 1:0:-1]) / e
        a[1:i] = a[1:i] + k * a[i - 1:0:-1]
        a[i] = k
        e *= 1 - k * k
    return a, e


def prep(x, ceil):
    fs2 = 2 * ceil
    g = gcd(int(fs2), FS)
    y = resample_poly(x, int(fs2) // g, FS // g)
    return y, fs2


def frames(y, fs2, times, align=None):
    N = int(WIN * fs2)
    al = np.exp(-2 * np.pi * 50 / fs2)
    yp = np.append(y[0], y[1:] - al * y[:-1])
    out = []
    for t in times:
        c = int(t * fs2)
        i0 = max(0, c - N // 2)
        out.append(yp[i0:i0 + N])
    return out


def lp_autocorr(fr, p, **kw):
    w = np.hanning(len(fr)); s = fr * w
    r = np.correlate(s, s, "full")[len(s) - 1:len(s) + p]
    return levinson(r, p)[0]


def lagmat(s, p):
    N = len(s)
    return np.stack([s[p - k:N - k] for k in range(1, p + 1)], 1), s[p:]


def lp_wcov(s, w, p):
    X, y = lagmat(s, p)
    XtW = X.T * w
    R = XtW @ X
    R += 1e-9 * np.trace(R) / p * np.eye(p) + 1e-12 * np.eye(p)
    a = np.linalg.solve(R, XtW @ y)
    return np.concatenate([[1.0], -a])


def lp_swlp(fr, p, M=8, **kw):
    s = fr * np.hanning(len(fr))
    e = s ** 2
    c = np.concatenate([[0], np.cumsum(e)])
    N = len(s)
    n = np.arange(p, N)
    lo = np.maximum(n - M, 0)
    w = c[n] - c[lo] + 1e-10 * e.mean()
    return lp_wcov(s, w, p)


def lp_ame(fr, p, DQ=0.2, f0=150.0, fs2=10000, **kw):
    """Simplified AME (Alku 2013): attenuate the main excitation (glottal closure) in each period.
    Excitation instants from the order-p LP residual peaks, one per period (period from F0)."""
    s = fr * np.hanning(len(fr))
    a0 = lp_autocorr(fr, p)
    res = np.abs(np.convolve(s, a0)[:len(s)])
    T0 = fs2 / f0
    N = len(s)
    w = np.ones(N)
    # find strongest peak, then step by T0 in both directions with local refinement
    k0 = int(np.argmax(res[p:N - 2]) + p)
    pos = [k0]
    for d in (1, -1):
        k = k0
        while True:
            k = k + d * T0
            ki = int(round(k))
            lo, hi = max(ki - int(T0 / 8) - 1, 0), min(ki + int(T0 / 8) + 2, N)
            if ki < 0 or ki >= N or hi <= lo:
                break
            k = lo + np.argmax(res[lo:hi])
            pos.append(int(k))
    D = max(2, int(DQ * T0))
    for k in pos:
        a, b = max(k - 1, 0), min(k + D, N)
        w[a:b] = 0.01
    return lp_wcov(s, w[p:], p)


def lp_dap(fr, p, f0=150.0, fs2=10000, iters=8, **kw):
    """Discrete all-pole model (El-Jaroudi & Makhoul 1991): EM-style IS fit to harmonic peaks."""
    s = fr * np.hanning(len(fr))
    NF = 1024
    X = np.abs(np.fft.rfft(s, NF)) ** 2
    df = fs2 / NF
    K = int((fs2 / 2 - 0.3 * f0) // f0)
    hf = f0 * np.arange(1, K + 1)
    half = max(1, int(0.2 * f0 / df))
    idx = np.array([int(round(f / df)) for f in hf])
    P = np.array([X[max(i - half, 0):i + half + 1].max() for i in idx]) + 1e-12
    G = 257
    grid = np.linspace(0, np.pi, G)
    hw = 2 * np.pi * hf / fs2
    Pt = np.exp(np.interp(grid, hw, np.log(P)))
    gi = np.clip(np.round(hw / np.pi * (G - 1)).astype(int), 0, G - 1)
    for _ in range(iters):
        r = np.fft.irfft(Pt, 2 * (G - 1))[:p + 1]
        a, e = levinson(r, p)
        A = np.fft.rfft(a, 2 * (G - 1))
        Ph = e / (np.abs(A) ** 2 + 1e-20)
        Pt = Ph.copy()
        Pt[gi] = P
    return a


def lp_formants(token, ceil, method, order=10, **par):
    x = token["x"]; dur = len(x) / FS
    times = frame_times(dur)
    y, fs2 = prep(x, ceil)
    frs = frames(y, fs2, times)
    f0s = token["f0"][np.minimum((times * FS).astype(int), len(token["f0"]) - 1)]
    F = np.full((len(times), 3), np.nan); bw = np.full(len(times), np.nan)
    fn = dict(lp=lp_autocorr, swlp=lp_swlp, ame=lp_ame, dap=lp_dap)[method]
    for i, fr in enumerate(frs):
        try:
            a = fn(fr, order, f0=float(f0s[i]), fs2=fs2, **par)
            f, b = poles_to_formants(a, fs2)
        except np.linalg.LinAlgError:
            continue
        F[i] = f
        bw[i] = np.mean(b / f)
    return F, bw


def burg(token, ceil, **kw):
    x = token["x"]; dur = len(x) / FS
    times = frame_times(dur)
    snd = parselmouth.Sound(x, sampling_frequency=FS)
    fm = snd.to_formant_burg(time_step=HOP, max_number_of_formants=5, maximum_formant=float(ceil),
                             window_length=WIN, pre_emphasis_from=50.0)
    F = np.array([[fm.get_value_at_time(k, float(t)) for k in (1, 2, 3)] for t in times])
    bw = np.array([np.mean([fm.get_bandwidth_at_time(k, float(t)) / max(fm.get_value_at_time(k, float(t)), 1)
                            for k in (1, 2, 3)]) for t in times])
    return F, bw


def run(token, method, ceil, **par):
    if method == "burg":
        return burg(token, ceil)
    return lp_formants(token, ceil, method, **par)


def kalman_smooth(F, bwrel, q=0.02, r0=0.04):
    """RTS smoother on log-formant tracks, random-walk state, per formant; robust: measurement
    variance inflated for frames whose innovation exceeds 2.5 sigma (one reweighting pass),
    base measurement sd from relative bandwidth (KARMA-style frame variances, simplified)."""
    out = np.full_like(F, np.nan)
    n = F.shape[0]
    for k in range(3):
        z = np.log(F[:, k]); ok = np.isfinite(z)
        if ok.sum() < 3:
            continue
        R = (r0 + 0.5 * np.nan_to_num(bwrel, nan=1.0)) ** 2
        infl = np.ones(n)
        for _ in range(2):
            m = np.zeros(n); P = np.zeros(n); mp = np.zeros(n); Pp = np.zeros(n)
            mm, PP = np.nanmedian(z), 1.0
            for t in range(n):
                mp[t], Pp[t] = mm, PP + q ** 2
                if ok[t]:
                    Rt = R[t] * infl[t]
                    K = Pp[t] / (Pp[t] + Rt)
                    mm = mp[t] + K * (z[t] - mp[t]); PP = (1 - K) * Pp[t]
                else:
                    mm, PP = mp[t], Pp[t]
                m[t], P[t] = mm, PP
            ms = m.copy()
            for t in range(n - 2, -1, -1):
                C = P[t] / Pp[t + 1]
                ms[t] = m[t] + C * (ms[t + 1] - mp[t + 1])
            innov = np.abs(z - ms) / np.sqrt(R)
            infl = np.where(ok & (innov > 2.5), (innov / 2.5) ** 2 * 4, 1.0)
        out[:, k] = np.exp(ms)
    return out
