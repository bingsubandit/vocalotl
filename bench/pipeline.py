"""Methods wrapped as est(unit, mu) -> (log s, per-frame ceilings), norm fitting, tuning on dev, evaluation tables."""
import numpy as np
import methods as M
import metrics as MT


def make_methods(params):
    cref, kap, tau = params["cref"], np.array(params["kappa"]), params["tau"]
    def A(u, mu):
        s, info = M.method_a(u, mu, cref, kap, starts=(1.0,))
        return s, np.clip(cref * kap[u.vf] * np.exp(s), *M.CLIP)
    def B(u, mu):
        terms = M.method_b_terms(u, mu, cref, kap)
        s = M.method_b(terms, tau)
        return s, np.clip(cref * kap[u.vf] * np.exp(s), *M.CLIP)
    return {
        "fixed5000": lambda u, mu: (M.fixed(u, mu, 5000), np.full(u.LL.shape[1], 5000.0)),
        "fixed5500": lambda u, mu: (M.fixed(u, mu, 5500), np.full(u.LL.shape[1], 5500.0)),
        "m0fit": lambda u, mu: (lambda r: (r[0], np.full(u.LL.shape[1], float(r[1]))))(M.m0_fit(u, mu)),
        "escudero": lambda u, mu: (lambda r: (r[0], np.full(u.LL.shape[1], float(r[1]))))(M.escudero(u, mu)),
        "A": A, "B": B,
    }


def fit_norms(units, est, nv, iters=4, mu0=None, spk_of=None):
    """Alternating Huber fit of the vowel norms mu[v, j] (log F of the dev-average speaker) with mean dev log s = 0.
    units: list of Unit; spk_of: speaker id per unit (centring is over speakers)."""
    if mu0 is None:
        mu0 = np.zeros((nv, 3))
        for v in range(nv):
            for j in range(3):
                x = np.concatenate([M.at(u, np.full(u.LL.shape[1], 5000.0))[u.vf == v, j] for u in units])
                mu0[v, j] = np.nanmedian(x)
    mu = mu0.copy()
    for _ in range(iters):
        res = [est(u, mu) for u in units]
        s = np.array([r[0] for r in res])
        sp = np.asarray(spk_of)
        c = np.mean([np.nanmean(s[sp == k]) for k in np.unique(sp)])
        s = s - c
        new = np.zeros_like(mu)
        for v in range(nv):
            for j in range(3):
                x = np.concatenate([(M.at(u, r[1])[:, j] - si)[u.vf == v] for u, r, si in zip(units, res, s)])
                new[v, j] = M.huber(x)
        mu = new
    return mu


def tune_kappa(units, strue, spk_of, mu, nv, cref0=5500.0, grid=np.arange(4500, 6501, 125.0)):
    """Per-vowel ceiling multiplier m_v (ceiling = m_v * s) minimising the RMSE of the single-vowel fixed-point estimate on dev
    units (truth s_true).  Returns cref = geometric mean of m_v and kappa_v = m_v / cref."""
    m = np.zeros(nv)
    for v in range(nv):
        sub = []
        for u, st in zip(units, strue):
            ids = np.where(u.tokvowel == v)[0]
            if len(ids) >= 2: sub.append((u.subset(ids), st))
        errs = []
        for c in grid:
            e = []
            for us, st in sub:
                s, _, _ = M.fixed_point(us, mu, c, np.ones(nv), 0.0)
                if np.isfinite(s): e.append(s - st)
            errs.append(np.sqrt(np.mean(np.square(e))) if len(e) > 10 else np.inf)
        m[v] = grid[int(np.argmin(errs))]
    cref = float(np.exp(np.log(m).mean()))
    return cref, m / cref, m


def tune_cref(units, strue, mu, kappa, grid):
    best = None
    for c in grid:
        e = []
        for u, st in zip(units, strue):
            s, _, _ = M.fixed_point(u, mu, c, kappa, 0.0)
            if np.isfinite(s): e.append(s - st)
        r = np.sqrt(np.mean(np.square(e)))
        if best is None or r < best[0]: best = (r, c)
    return best[1], best[0]
