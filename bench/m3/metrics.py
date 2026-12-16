"""Metrics of draft section 5. y = 1 for F. p = P(F)."""
import numpy as np
from scipy.stats import rankdata

EPS = 1e-12


def auc(y, p):
    y = np.asarray(y)
    n1, n0 = (y == 1).sum(), (y == 0).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(p)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _class_mean(y, v, w=None):
    """Mean of v within each class present, then the average of the class means (class balanced). Optional speaker weights w."""
    y = np.asarray(y)
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    parts = [np.average(v[y == c], weights=w[y == c]) for c in (0, 1) if (y == c).any() and w[y == c].sum() > 0]
    return float(np.mean(parts)) if parts else float("nan")


def log_loss_cb(y, p, w=None):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y)
    return _class_mean(y, -np.where(y == 1, np.log(p), np.log(1 - p)), w)


def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def brier_cb(y, p):
    return _class_mean(y, (np.asarray(p) - np.asarray(y)) ** 2)


def balance_weights(corpus, y):
    """Per-speaker weights that give each class half of its corpus's total weight (each corpus keeps its size)."""
    corpus, y = np.asarray(corpus), np.asarray(y)
    w = np.ones(len(y))
    for c in np.unique(corpus):
        for g in (0, 1):
            m = (corpus == c) & (y == g)
            if m.any():
                w[m] = (corpus == c).sum() / (2.0 * m.sum())
    return w


def log_loss_plain(y, p, w=None):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y)
    return float(np.average(-np.where(y == 1, np.log(p), np.log(1 - p)), weights=w))


def brier_w(y, p, w=None):
    return float(np.average((np.asarray(p) - np.asarray(y)) ** 2, weights=w))


def reliability(y, p, bins=10, lo=None, hi=None, w=None):
    """List of dicts per non-empty equal-width bin of p: n, mean p, observed rate, mean interval (lo, hi) if given.
    With weights w: `n` is the weight sum and mean p / observed rate are weighted."""
    y, p = np.asarray(y), np.asarray(p)
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    b = np.minimum((p * bins).astype(int), bins - 1)
    out = []
    for k in range(bins):
        m = b == k
        if not m.any():
            continue
        d = dict(bin=k, n=float(w[m].sum()) if w is not None else int(m.sum()), mean_p=float(np.average(p[m], weights=w[m])),
                 obs=float(np.average(y[m], weights=w[m])))
        if lo is not None:
            d["lo"], d["hi"] = float(np.mean(lo[m])), float(np.mean(hi[m]))
        out.append(d)
    return out


def ece(y, p, bins=10, w=None):
    rel = reliability(y, p, bins, w=w)
    n = sum(r["n"] for r in rel)
    return float(sum(r["n"] * abs(r["mean_p"] - r["obs"]) for r in rel) / n)


def coverage(y, p, lo, hi, bins=10):
    """Share of reliability bins whose observed rate lies in the bin's mean interval (definition of draft section 5, fixed on dev)."""
    rel = reliability(y, p, bins, lo, hi)
    if not rel:
        return float("nan")
    return float(np.mean([r["lo"] <= r["obs"] <= r["hi"] for r in rel]))


def summary(y, p, lo90=None, hi90=None, lo95=None, hi95=None, less=None, bins=10):
    y, p = np.asarray(y), np.asarray(p)
    d = dict(n=int(len(y)), n_F=int((y == 1).sum()), n_M=int((y == 0).sum()), auc=auc(y, p), logloss_cb=log_loss_cb(y, p),
             brier=brier(y, p), brier_cb=brier_cb(y, p), ece=ece(y, p, bins) if len(y) else float("nan"))
    if lo90 is not None:
        d["cov90"] = coverage(y, p, lo90, hi90, bins)
        d["cov95"] = coverage(y, p, lo95, hi95, bins)
    if less is not None:
        d["less_certain"] = float(np.mean(less))
    return d


def bootstrap_ci(y, p, fn, B, rng, **extra):
    """95% speaker-bootstrap percentile CI of fn(y, p) (resampling speakers within the given set)."""
    n = len(y)
    vals = []
    for _ in range(B):
        i = rng.integers(0, n, n)
        v = fn(y[i], p[i])
        if np.isfinite(v):
            vals.append(v)
    if len(vals) < max(10, B // 2):
        return (float("nan"), float("nan"))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))
