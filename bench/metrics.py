"""Benchmark metrics (docs/research/ceiling-and-benchmark.md section 3).  Frozen before test scoring.

A unit is one (speaker, F0 band).  Inputs per unit: spk, bin (tract-length bin), band, f0 (band centre, Hz),
logs (log s_hat from all tokens), logsA / logsB (log s_hat from the two disjoint token halves), logtrue (log s_true,
centred on the dev mean), lo / hi (95% token-bootstrap interval of log s_hat).  e = logs - logtrue.
Metrics, each with a 95% percentile bootstrap CI over speakers (2000 draws):
  slope      OLS slope of logs on logtrue over all units (ideal 1; the consistent-bias detector)
  bias       mean e;  bias_cells = mean of |cell mean e| over the (bin, band) cells
  sd         sqrt(mean over cells of the within-cell variance of e);  rmse = sqrt(mean e^2)
  icc        ICC(2,1) of logsA vs logsB across speakers, mean over bands
  retest     median |exp(logsA - logsB) - 1|
  f0slope    mean over speakers of the OLS slope of logs on log f0 across the 5 bands (tract fixed: ideal 0)
  coverage   fraction of units with lo <= logtrue <= hi (ideal 0.95)
"""
import numpy as np


def _ols(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    xc = x - x.mean()
    d = (xc**2).sum()
    return float((xc * (y - y.mean())).sum() / d) if d > 0 else np.nan


def icc21(a, b):
    """ICC(2,1) (two-way random, absolute agreement) for n subjects, two raters."""
    x = np.column_stack([a, b]); n, k = x.shape
    gm = x.mean()
    msr = k * ((x.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((x.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((x - x.mean(1, keepdims=True) - x.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    return float((msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n))


def table(u):
    """u: dict of equal-length arrays (spk, bin, band, f0, logs, logsA, logsB, logtrue, lo, hi) -> metrics dict."""
    spk, bn, bd = np.asarray(u["spk"]), np.asarray(u["bin"]), np.asarray(u["band"])
    e = np.asarray(u["logs"]) - np.asarray(u["logtrue"])
    out = dict(slope=_ols(u["logtrue"], u["logs"]), bias=float(e.mean()), rmse=float(np.sqrt((e**2).mean())))
    cells = [e[(bn == b) & (bd == d)] for b in np.unique(bn) for d in np.unique(bd)]
    cells = [c for c in cells if len(c) > 1]
    out["bias_cells"] = float(np.mean([abs(c.mean()) for c in cells]))
    out["sd"] = float(np.sqrt(np.mean([c.var(ddof=1) for c in cells])))
    a, b = np.asarray(u["logsA"]), np.asarray(u["logsB"])
    iccs = []
    for d in np.unique(bd):
        m = bd == d
        if m.sum() > 2: iccs.append(icc21(a[m], b[m]))
    out["icc"] = float(np.mean(iccs))
    out["retest"] = float(np.median(np.abs(np.exp(a - b) - 1)))
    sl = []
    for s in np.unique(spk):
        m = spk == s
        if m.sum() >= 3: sl.append(_ols(np.log(np.asarray(u["f0"])[m]), np.asarray(u["logs"])[m]))
    out["f0slope"] = float(np.nanmean(sl))
    out["coverage"] = float(np.mean((np.asarray(u["lo"]) <= np.asarray(u["logtrue"])) & (np.asarray(u["logtrue"]) <= np.asarray(u["hi"]))))
    return out


def bootstrap(u, draws=2000, seed=0):
    """Point estimates and 95% percentile CIs, resampling speakers (all their units move together)."""
    rng = np.random.default_rng(seed)
    spk = np.asarray(u["spk"]); names = np.unique(spk)
    idx = {s: np.where(spk == s)[0] for s in names}
    pt = table(u)
    reps = []
    for _ in range(draws):
        pick = rng.choice(names, len(names))
        ii = np.concatenate([idx[s] for s in pick])
        v = {k: np.asarray(val)[ii] for k, val in u.items()}
        v["spk"] = np.concatenate([np.full(len(idx[s]), j) for j, s in enumerate(pick)])  # duplicates are distinct speakers
        try: reps.append(table(v))
        except Exception: pass
    return {k: (pt[k], float(np.nanpercentile([r[k] for r in reps], 2.5)), float(np.nanpercentile([r[k] for r in reps], 97.5))) for k in pt}


def fmt(res):
    return " ".join(f"{k} {v[0]:.4f} [{v[1]:.4f},{v[2]:.4f}]" for k, v in res.items())
