"""Formant-ceiling methods (all DAP order 10 features from features.py) and the scale-model pooling.

Scale model: log F_tjf = log s + log mu_v[j] + e, F1..F3, Huber pooling over all frames of a unit (a speaker's tokens).
A unit holds the log-formants for every ceiling of the grid: LL[ncl, nframes, 3] with frame -> token -> vowel maps.
Methods return log s (relative to the dev-average speaker, norms mu fitted on dev with mean dev log s = 0).
"""
import numpy as np

GRID = np.arange(3500, 8001, 250.0)
G0, DG = GRID[0], GRID[1] - GRID[0]
M0_GRID = [4500, 5000, 5500, 6000, 6500]
CLIP = (4500.0, 6500.0)  # adaptive ceilings stay inside the range of the M0 grid (DAP order 10 loses F1/F2 of close vowels above it)


class Unit:
    """Frames of one speaker (and F0 band): LL (ncl, N, 3) log F, vf (N) vowel index per frame, tf (N) token index per frame."""
    def __init__(self, toks, vindex):
        LL, vf, tf = [], [], []
        for k, t in enumerate(toks):
            cols = [np.log(np.where(t["res"][int(c)][0] > 0, t["res"][int(c)][0], np.nan)) for c in GRID]
            n = cols[0].shape[0]
            LL.append(np.stack(cols))
            vf.append(np.full(n, vindex[t["vowel"]])); tf.append(np.full(n, k))
        self.LL = np.concatenate(LL, 1).astype(np.float32)
        self.vf, self.tf, self.ntok = np.concatenate(vf), np.concatenate(tf), len(toks)
        self.tokvowel = np.array([vindex[t["vowel"]] for t in toks])
        self.f0 = np.array([t["f0"] for t in toks])
        self.starts = np.cumsum([0] + [a.shape[1] for a in LL])

    def subset(self, tok_ids):
        """Unit of the given tokens (with repetition, for bootstrap)."""
        ii = np.concatenate([np.arange(self.starts[k], self.starts[k + 1]) for k in tok_ids])
        u = object.__new__(Unit)
        u.LL, u.vf = self.LL[:, ii], self.vf[ii]
        u.tf = np.concatenate([np.full(self.starts[k + 1] - self.starts[k], j) for j, k in enumerate(tok_ids)])
        u.ntok = len(tok_ids); u.tokvowel = self.tokvowel[tok_ids]; u.f0 = self.f0[tok_ids]
        u.starts = np.cumsum([0] + [self.starts[k + 1] - self.starts[k] for k in tok_ids])
        return u


def at(u, c_frame):
    """log F (N,3) at per-frame ceilings (linear interpolation between grid ceilings, NaN-aware)."""
    p = np.clip((np.asarray(c_frame, float) - G0) / DG, 0, len(GRID) - 1 - 1e-9)
    i = p.astype(int); w = (p - i)[:, None]
    n = np.arange(u.LL.shape[1])
    a, b = u.LL[i, n].astype(float), u.LL[i + 1, n].astype(float)
    out = (1 - w) * a + w * b
    out = np.where(np.isnan(a), b, out); out = np.where(np.isnan(b), a, out)
    return out


def huber(x, k=1.345):
    x = x[np.isfinite(x)]
    if len(x) == 0: return np.nan
    mu = np.median(x)
    for _ in range(30):
        sc = 1.4826 * np.median(np.abs(x - mu)) + 1e-9
        w = np.minimum(1, k * sc / np.maximum(np.abs(x - mu), 1e-12))
        mu = (w * x).sum() / w.sum()
    return mu


def resid(u, c_frame, mu):
    return at(u, c_frame) - mu[u.vf]  # mu: (nvowels, 3) log norms


def pool(u, c_frame, mu):
    return huber(resid(u, c_frame, mu).ravel())


def loglik(u, c_frame):
    """Escudero pseudo-log-likelihood -(N/2) log sigma^2_within-vowel, sigma^2 = pooled variance of log F around the
    per-(vowel, formant) means of the unit; N = number of finite values."""
    F = at(u, c_frame)
    ss, n = 0.0, 0
    for v in np.unique(u.vf):
        for j in range(3):
            x = F[u.vf == v, j]; x = x[np.isfinite(x)]
            if len(x) > 1: ss += ((x - x.mean()) ** 2).sum(); n += len(x)
    if n < 10: return -np.inf
    return -0.5 * n * np.log(ss / n + 1e-12)


def fixed(u, mu, c):
    return pool(u, np.full(u.LL.shape[1], float(c)), mu)


def m0_fit(u, mu):
    """M0 criterion: the ceiling of the M0 grid with the smallest robust spread of the scale-model residuals (+0.5 x missing share)."""
    best = None
    for c in M0_GRID:
        d = resid(u, np.full(u.LL.shape[1], float(c)), mu).ravel()
        fin = np.isfinite(d)
        sc = 9 if fin.sum() < 10 else 1.4826 * np.median(np.abs(d[fin] - np.median(d[fin]))) + 0.5 * (1 - fin.mean())
        if best is None or sc < best[0]: best = (sc, c)
    return pool(u, np.full(u.LL.shape[1], float(best[1])), mu), best[1]


def escudero(u, mu):
    cg = GRID[(GRID >= CLIP[0]) & (GRID <= CLIP[1])]
    ll = [loglik(u, np.full(u.LL.shape[1], float(c))) for c in cg]
    c = cg[int(np.argmax(ll))]
    return pool(u, np.full(u.LL.shape[1], float(c)), mu), c


def fixed_point(u, mu, cref, kappa, s0, eta=0.0, tol=0.002, maxit=40):
    """Method A: log s_{k+1} = pool at ceiling cref * kappa_v * exp(log s_k + eta).  Returns (log s, converged, ceilings per frame)."""
    s = s0
    for _ in range(maxit):
        c = np.clip(cref * kappa[u.vf] * np.exp(s + eta), *CLIP)
        s2 = pool(u, c, mu)
        if not np.isfinite(s2): return np.nan, False, c
        if abs(s2 - s) < tol:
            return s2, True, np.clip(cref * kappa[u.vf] * np.exp(s2 + eta), *CLIP)
        s = s2
    return s, False, c


def method_a(u, mu, cref, kappa, starts=(0.0,)):
    """Primary: start s0 = 1 (log 0).  With several starts, returns also the spread of the converged values."""
    out = [fixed_point(u, mu, cref, kappa, np.log(s0) if s0 > 0 else 0.0) for s0 in starts]
    vals = np.array([o[0] for o in out])
    return vals[0], dict(spread=float(np.nanmax(vals) - np.nanmin(vals)) if len(vals) > 1 else 0.0, conv=all(o[1] for o in out), vals=vals.tolist())


ETA = np.arange(-0.20, 0.2001, 0.04)


def method_b_terms(u, mu, cref, kappa):
    """Per eta of the log grid: converged log s*(eta) and the pseudo-log-likelihood at its ceilings."""
    s, L = [], []
    for e in ETA:
        si, ok, c = fixed_point(u, mu, cref, kappa, 0.0, eta=e)
        s.append(si); L.append(loglik(u, c) if np.isfinite(si) else -np.inf)
    return np.array(s), np.array(L)


def method_b(terms, tau):
    s, L = terms
    if tau <= 0: return s[len(ETA) // 2]
    lw = -ETA**2 / (2 * tau**2) + L
    ok = np.isfinite(lw) & np.isfinite(s)
    w = np.exp(lw[ok] - lw[ok].max())
    return float((w * s[ok]).sum() / w.sum())


def tau_eb(all_terms, taus):
    """Empirical Bayes: tau maximising the marginal likelihood sum_u log sum_eta N(eta; 0, tau^2) exp(L_u(eta))."""
    best = None
    for tau in taus:
        ll = 0.0
        for s, L in all_terms:
            lw = -ETA**2 / (2 * tau**2) - np.log(tau) + L
            ok = np.isfinite(lw)
            if ok.any(): m = lw[ok].max(); ll += m + np.log(np.exp(lw[ok] - m).sum())
        if best is None or ll > best[0]: best = (ll, tau)
    return best[1]


def bootstrap_ci(u, fn, draws=100, seed=0):
    """95% percentile interval of log s over token resamples (the whole method is re-run on each resample)."""
    rng = np.random.default_rng(seed)
    v = [fn(u.subset(rng.integers(0, u.ntok, u.ntok))) for _ in range(draws)]
    v = np.array([x for x in v if np.isfinite(x)])
    return (np.percentile(v, 2.5), np.percentile(v, 97.5)) if len(v) > 10 else (np.nan, np.nan)
