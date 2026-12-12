"""Pole-based formant features for the diagnostic: DAP and autocorrelation LP at orders 10/12/14, lowest-three-poles pick
and bandwidth-threshold picks (DAP 10).  Uses the M0 estimators (spikes/formants/estimators.py) unchanged; own pole picking."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import features as Fz
E_ = Fz.E
CEILS = list(range(4500, 6501, 250))
CONFIGS = {"dap10": ("dap", 10), "dap12": ("dap", 12), "dap14": ("dap", 14), "lp10": ("lp", 10), "lp12": ("lp", 12), "lp14": ("lp", 14)}
PICKS = {"low3": None, "bw0.2": 0.2, "bw0.5": 0.5}  # max relative bandwidth of a pole accepted as a formant (None: lowest three)


def poles(a, fs):
    r = np.roots(a); r = r[np.imag(r) > 1e-6]
    f = np.angle(r) * fs / (2 * np.pi); bw = -np.log(np.abs(r)) * fs / np.pi
    ok = (f > 50) & (f < fs / 2 - 50); f, bw = f[ok], bw[ok]; o = np.argsort(f)
    return f[o], bw[o]


def pick(f, bw, relmax):
    if relmax is not None:
        m = bw / f <= relmax; f, bw = f[m], bw[m]
    out = np.full(3, np.nan)
    if len(f) >= 3: out[:] = f[:3]                       # complete: F1..F3
    elif len(f) == 2 and relmax is not None: out[:2] = f  # F1, F2 only
    if np.isnan(out[:2]).any(): out[:] = np.nan          # F1 or F2 missing: frame excluded, no substitution
    return out


def token_poles(tok, ceil, method, order):
    x = tok["x"]; dur = len(x) / Fz.FS
    times = E_.frame_times(dur); y, fs2 = E_.prep(x, ceil); frs = E_.frames(y, fs2, times)
    f0s = tok["f0"][np.minimum((times * Fz.FS).astype(int), len(tok["f0"]) - 1)]
    fn = dict(lp=E_.lp_autocorr, dap=E_.lp_dap)[method]
    out = []
    for i, fr in enumerate(frs):
        try: out.append(poles(fn(fr, order, f0=float(f0s[i]), fs2=fs2), fs2))
        except np.linalg.LinAlgError: out.append((np.array([]), np.array([])))
    return out


def utterance_tokens(x, intervals, ceils=CEILS):
    """-> list of dict(key, f0, res[(config, pick)][ceiling] = F float32 (n,3))."""
    x = np.asarray(x, float); t, f = Fz.f0_track(x); out = []
    for key, s0, s1 in intervals:
        seg = x[int(s0 * Fz.FS): int(s1 * Fz.FS)]
        m = (t >= s0 + 0.15 * (s1 - s0)) & (t <= s1 - 0.15 * (s1 - s0)) & (f > 0)
        if m.sum() < 3 or s1 - s0 < Fz.MIN_DUR: continue
        sel = (t >= s0) & (t <= s1) & (f > 0)
        f0s = np.clip(np.interp(np.arange(len(seg)) / Fz.FS + s0, t[sel], f[sel]), 60, 450)
        tok = dict(x=seg, f0=f0s); res = {}
        for cname, (meth, order) in CONFIGS.items():
            for c in ceils:
                pl = token_poles(tok, c, meth, order)
                for pname, relmax in PICKS.items():
                    if pname != "low3" and cname != "dap10": continue
                    res.setdefault((cname, pname), {})[c] = np.array([pick(f_, b_, relmax) for f_, b_ in pl], np.float32)
        out.append(dict(key=key, f0=float(np.median(f[m])), res=res))
    return out
