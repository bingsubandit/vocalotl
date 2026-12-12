"""M1 v2 estimator pipeline: DAP order 10 features, ceiling rule x close-vowel treatment, weighted Huber scale model.
New code only (methods.py, features.py, metrics.py, the generator and the truth are untouched).

A unit holds the frames of one speaker (and F0 band) at the 9 ceilings 4500..6500 step 250 Hz (the M0 grid and the Escudero grid):
LL (NC, N, 3) log F, BW (NC, N) relative bandwidth, W (NC, N, 3) frame x formant weights (0 = excluded), vf (N) vowel per frame.
Close-vowel treatments ("variants"):
  all    (a) every vowel, weight 1
  drop   (b) close-vowel frames weight 0
  wt     (c) weight = 1 / predicted mean squared error of log F from observable covariates (Gamma GLM fitted on dev truth)
  f3     (d) close vowels keep only F3 (F1 and F2 weight 0)
Ceiling rules: fixed5000, fixed5500, m0fit (argmin of weighted robust spread over the M0 grid), escudero (max within-vowel pseudo-likelihood).
All return (log s, ceiling index).
"""

import numpy as np
from scipy.optimize import minimize

CEIL = np.arange(4500, 6501, 250.0)
NC = len(CEIL)
CI = {int(c): i for i, c in enumerate(CEIL)}
M0IDX = [CI[c] for c in (4500, 5000, 5500, 6000, 6500)]
HK = 1.345


def wmedian(x, w):
    if len(x) == 0:
        return np.nan
    if np.all(w == w[0]):
        return float(np.median(x))
    o = np.argsort(x, kind="stable")
    x, w = x[o], w[o]
    c = np.cumsum(w)
    h = 0.5 * c[-1]
    i = int(np.searchsorted(c, h))
    if i + 1 < len(x) and abs(c[i] - h) < 1e-12 * c[-1]:
        return float(0.5 * (x[i] + x[i + 1]))
    return float(x[min(i, len(x) - 1)])


def whuber(x, w=None, k=HK):
    """Huber location with inverse-variance weights w: z = (x - mu) sqrt(w), robust scale of z from its median absolute value."""
    x = np.asarray(x, float)
    w = np.ones_like(x) if w is None else np.asarray(w, float)
    m = np.isfinite(x) & (w > 0)
    x, w = x[m], w[m]
    if len(x) == 0:
        return np.nan
    mu = wmedian(x, w)
    sw = np.sqrt(w)
    for _ in range(30):
        z = np.abs(x - mu) * sw
        sc = 1.4826 * np.median(z) + 1e-9
        h = np.minimum(1.0, k * sc / np.maximum(z, 1e-12)) * w
        new = (h * x).sum() / h.sum()
        if abs(new - mu) < 1e-9:
            mu = new
            break
        mu = new
    return float(mu)


class U2:
    """toks: list of dict(vowel, f0, res{ceiling: (F[n,3], bw[n])}, optional T (3,) log truth, half)."""

    def __init__(self, toks, vindex, close):
        LL, BW, vf, tf = [], [], [], []
        for k, t in enumerate(toks):
            F0 = [
                np.log(np.where(t["res"][int(c)][0] > 0, t["res"][int(c)][0], np.nan))
                for c in CEIL
            ]
            LL.append(np.stack(F0))
            BW.append(np.stack([t["res"][int(c)][1] for c in CEIL]))
            n = LL[-1].shape[1]
            vf.append(np.full(n, vindex[t["vowel"]]))
            tf.append(np.full(n, k))
        self.LL = np.concatenate(LL, 1).astype(np.float32)
        self.BW = np.concatenate(BW, 1).astype(np.float32)
        self.vf, self.tf = np.concatenate(vf), np.concatenate(tf)
        self.ntok = len(toks)
        self.starts = np.cumsum([0] + [a.shape[1] for a in LL])
        self.tokvowel = np.array([vindex[t["vowel"]] for t in toks])
        self.f0 = np.array([t["f0"] for t in toks], float)
        self.T = np.array([t.get("T", [np.nan] * 3) for t in toks], float)
        self.half = np.array([t.get("half", 0) for t in toks])
        self.close = np.asarray(close, bool)
        self.W = np.ones((NC, self.LL.shape[1], 3), np.float32)
        self._stats()

    def _stats(self):
        """Token statistics at each ceiling: lbw (NC,ntok) log median bandwidth, lmad (NC,ntok,3) log robust spread of log F, miss (NC,ntok,3)."""
        n = self.ntok
        self.lbw = np.zeros((NC, n))
        self.lmad = np.zeros((NC, n, 3))
        self.miss = np.zeros((NC, n, 3))
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for k in range(n):
                a, b = self.starts[k], self.starts[k + 1]
                bw = self.BW[:, a:b]
                med = np.nanmedian(bw, 1)
                self.lbw[:, k] = np.log(
                    np.where(np.isfinite(med) & (med > 0), med, 1.0)
                )
                x = self.LL[:, a:b, :]
                m = np.nanmedian(x, 1, keepdims=True)
                mad = 1.4826 * np.nanmedian(np.abs(x - m), 1)
                self.lmad[:, k] = np.log(np.where(np.isfinite(mad), mad, 0.0) + 0.01)
                self.miss[:, k] = np.mean(~np.isfinite(x), 1)

    def covariates(self, mu0):
        """X (NC, ntok, 3, 4): log median bandwidth, log spread of the track, missing share, log(norm formant / F0)."""
        lex = np.log(np.exp(mu0[self.tokvowel]) / self.f0[:, None])  # (ntok, 3)
        X = np.empty((NC, self.ntok, 3, 4))
        X[..., 0] = self.lbw[:, :, None]
        X[..., 1] = self.lmad
        X[..., 2] = self.miss
        X[..., 3] = lex[None]
        return X

    def subset(self, tok_ids):
        tok_ids = np.asarray(tok_ids)
        ii = np.concatenate(
            [np.arange(self.starts[k], self.starts[k + 1]) for k in tok_ids]
        )
        u = object.__new__(U2)
        u.LL, u.BW, u.W, u.vf = (
            self.LL[:, ii],
            self.BW[:, ii],
            self.W[:, ii],
            self.vf[ii],
        )
        u.tf = np.concatenate(
            [
                np.full(self.starts[k + 1] - self.starts[k], j)
                for j, k in enumerate(tok_ids)
            ]
        )
        u.ntok = len(tok_ids)
        u.tokvowel = self.tokvowel[tok_ids]
        u.f0 = self.f0[tok_ids]
        u.T = self.T[tok_ids]
        u.half = self.half[tok_ids]
        u.starts = np.cumsum(
            [0] + [self.starts[k + 1] - self.starts[k] for k in tok_ids]
        )
        u.close = self.close
        u.lbw, u.lmad, u.miss = (
            self.lbw[:, tok_ids],
            self.lmad[:, tok_ids],
            self.miss[:, tok_ids],
        )
        return u


# ---- weights -------------------------------------------------------------------------------------------------------------------


def set_weights(u, variant, wmodel=None, mu0=None):
    isclose = u.close[u.vf]  # (N,)
    if variant == "all":
        u.W[:] = 1
    elif variant == "drop":
        u.W[:] = (~isclose)[None, :, None]
    elif variant == "f3":
        u.W[:] = 1
        u.W[:, isclose, :2] = 0
    elif variant == "wt":
        X = u.covariates(mu0)
        w = wmodel.weights(X)  # (NC, ntok, 3)
        u.W[:] = w[:, u.tf, :]
    else:
        raise ValueError(variant)
    return u


class WeightModel:
    """Per formant j: E[mean squared error of log F of a token-formant] = exp(x beta_j), Gamma quasi-likelihood on dev truth.
    weight = 1 / predicted MSE, linear predictor clipped to its training range, normalised to mean 1 on the training rows."""

    def fit(self, units, mu0, ridge=1e-3):
        rows = [[] for _ in range(3)]
        for u in units:
            X = u.covariates(mu0)
            for j in range(3):
                T = u.T[:, j]
                ok_t = np.isfinite(T)
                if not ok_t.any():
                    continue
                e2 = (u.LL[:, :, j] - T[u.tf][None, :]) ** 2  # (NC, N)
                fin = np.isfinite(e2)
                for k in np.where(ok_t)[0]:
                    a, b = u.starts[k], u.starts[k + 1]
                    f = fin[:, a:b]
                    cnt = f.sum(1)
                    y = np.where(
                        cnt > 0,
                        np.where(f, e2[:, a:b], 0).sum(1) / np.maximum(cnt, 1),
                        np.nan,
                    )
                    for c in np.where(np.isfinite(y))[0]:
                        rows[j].append(np.concatenate([[y[c]], X[c, k, j]]))
        self.beta, self.mu, self.sd, self.lo, self.hi, self.norm = (
            [],
            [],
            [],
            [],
            [],
            [],
        )
        for j in range(3):
            R = np.array(rows[j])
            y, X = R[:, 0], R[:, 1:]
            mu, sd = X.mean(0), X.std(0) + 1e-9
            Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])

            def f(b):
                eta = Z @ b
                r = y * np.exp(-eta)
                return (eta + r).sum() / len(y) + ridge * (b[1:] ** 2).sum(), (
                    Z.T @ (1 - r)
                ) / len(y) + 2 * ridge * np.r_[0, b[1:]]

            b0 = np.zeros(Z.shape[1])
            b0[0] = np.log(y.mean())
            res = minimize(f, b0, jac=True, method="L-BFGS-B")
            eta = Z @ res.x
            self.beta.append(res.x)
            self.mu.append(mu)
            self.sd.append(sd)
            self.lo.append(eta.min())
            self.hi.append(eta.max())
            self.norm.append(np.exp(-eta).mean())
        return self

    def weights(self, X):
        W = np.empty(X.shape[:3])
        for j in range(3):
            Z = np.concatenate(
                [np.ones(X.shape[:2] + (1,)), (X[:, :, j] - self.mu[j]) / self.sd[j]],
                -1,
            )
            eta = np.clip(Z @ self.beta[j], self.lo[j], self.hi[j])
            W[:, :, j] = np.exp(-eta) / self.norm[j]
        return W

    def describe(self):
        names = ["intercept", "log bw", "log spread", "missing", "log(Fnorm/F0)"]
        return {
            f"F{j + 1}": dict(zip(names, np.round(self.beta[j], 3).tolist()))
            for j in range(3)
        }


# ---- estimators ----------------------------------------------------------------------------------------------------------------


def resid(u, ci, mu):
    return u.LL[ci] - mu[u.vf]


def pool(u, ci, mu):
    return whuber(resid(u, ci, mu).ravel(), u.W[ci].ravel())


def m0_score(u, ci, mu):
    d = resid(u, ci, mu).ravel()
    w = u.W[ci].ravel()
    use = w > 0
    d, w = d[use], w[use]
    fin = np.isfinite(d)
    if fin.sum() < 10:
        return 9.0
    dd, ww = d[fin], w[fin]
    med = wmedian(dd, ww)
    return 1.4826 * wmedian(np.abs(dd - med), ww) + 0.5 * (1 - ww.sum() / w.sum())


def m0fit(u, mu):
    sc = [m0_score(u, ci, mu) for ci in M0IDX]
    ci = M0IDX[int(np.argmin(sc))]
    return pool(u, ci, mu), ci


def escudero_ll(u, ci):
    F = u.LL[ci]
    W = u.W[ci]
    g = u.vf[:, None] * 3 + np.arange(3)[None, :]
    m = np.isfinite(F) & (W > 0)
    gi, x, w = g[m], F[m].astype(float), W[m].astype(float)
    ng = int(g.max()) + 1 if g.size else 0
    cnt = np.bincount(gi, minlength=ng)
    sw = np.bincount(gi, w, ng)
    swx = np.bincount(gi, w * x, ng)
    swxx = np.bincount(gi, w * x * x, ng)
    ok = cnt > 1
    n = cnt[ok].sum()
    if n < 10:
        return -np.inf
    ss = (swxx[ok] - swx[ok] ** 2 / sw[ok]).sum() / sw[ok].sum()
    return -0.5 * n * np.log(ss + 1e-12)


def escudero(u, mu):
    ll = [escudero_ll(u, ci) for ci in range(NC)]
    ci = int(np.argmax(ll))
    return pool(u, ci, mu), ci


def m0avg_weights(u, mu):
    """(e) model averaging over the M0 grid: w(c) proportional to exp(-(N/2) log sigma^2(c)), sigma(c) = the M0 criterion score at c, N = tokens."""
    sc = np.array([m0_score(u, ci, mu) for ci in M0IDX])
    lw = -(u.ntok / 2.0) * np.log(sc**2)
    w = np.exp(lw - lw.max())
    return w / w.sum()


def m0avg(u, mu):
    """log s = sum_c w(c) log s(c); the returned ceiling index (for the norm update and reporting) is that of the largest weight."""
    w = m0avg_weights(u, mu)
    s = np.array([pool(u, ci, mu) for ci in M0IDX])
    ok = np.isfinite(s)
    if not ok.any():
        return np.nan, M0IDX[int(np.argmax(w))]
    w = w * ok
    w = w / w.sum()
    return float((w[ok] * s[ok]).sum()), M0IDX[int(np.argmax(w))]


METHODS = {
    "fixed5000": lambda u, mu: (pool(u, CI[5000], mu), CI[5000]),
    "fixed5500": lambda u, mu: (pool(u, CI[5500], mu), CI[5500]),
    "m0fit": m0fit,
    "m0avg": m0avg,
    "escudero": escudero,
}


def fit_norms(units, est, nv, spk_of, mu0=None, iters=4):
    """Alternating weighted-Huber fit of the vowel norms (log F of the dev-average speaker, mean dev log s = 0)."""
    if mu0 is None:
        mu0 = np.zeros((nv, 3))
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for v in range(nv):
                for j in range(3):
                    x = np.concatenate([u.LL[CI[5000], u.vf == v, j] for u in units])
                    mu0[v, j] = np.nanmedian(x)
    mu = mu0.copy()
    sp = np.asarray(spk_of)
    for _ in range(iters):
        res = [est(u, mu) for u in units]
        s = np.array([r[0] for r in res])
        c = np.mean([np.nanmean(s[sp == k]) for k in np.unique(sp)])
        s = s - c
        R = np.concatenate([u.LL[r[1]] - si for u, r, si in zip(units, res, s)])
        Wt = np.concatenate([u.W[r[1]] for u, r in zip(units, res)])
        V = np.concatenate([u.vf for u in units])
        new = np.zeros_like(mu)
        for v in range(nv):
            for j in range(3):
                m = V == v
                new[v, j] = whuber(R[m, j], Wt[m, j])
        mu = new
    return mu


def token_bootstrap_ci(u, fn, draws=100, seed=0):
    rng = np.random.default_rng(seed)
    v = np.array([fn(u.subset(rng.integers(0, u.ntok, u.ntok))) for _ in range(draws)])
    v = v[np.isfinite(v)]
    return (
        (np.percentile(v, 2.5), np.percentile(v, 97.5))
        if len(v) > 10
        else (np.nan, np.nan)
    )
