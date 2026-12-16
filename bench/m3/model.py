"""Core model: class-conditional Gaussian cue densities fitted by EM (docs/plan.md 99-111, 387-388; draft section 2).

p(cues | class g, corpus c) = N(mu_g + delta_c, Sigma_g) on the true cues; the observation adds a per-speaker measurement variance to
ln s (plan 387). delta_c are corpus offsets on the corpus-effect cues only (plan 388: /s/ peak, vowel spread, F0 SD; none on ln s), with
sum-to-zero over corpora. A new corpus (or a left-out one) is marginalised: offset 0 and variance tau2 added on those cues.
Missing cues are marginalised exactly (the observed sub-vector of the Gaussian).
Label flips (plan 386): the true class is latent with prior P(g = label) = 1 - eps_corpus; the EM weighs each speaker's class by that
prior and the likelihood. P(F) = P(M) = 0.5 a priori.
Density family (cfg["components"]): 1 = one full Gaussian per class; J > 1 = a J-component Gaussian mixture per class (same EM, the same
corpus offsets shared by all components, the same measurement error and missing-cue marginalisation). Mixture components are started by a
seeded 2-means on the class's training speakers (cfg["seed"]). Speaker weights (column `w` of the training frame, optional) weight the M step.
Everything is in standardised units internally (centre and scale from the training data).
"""
import numpy as np
import pandas as pd
from scipy.stats import chi2

LOG2PI = np.log(2 * np.pi)
F, M = 0, 1  # class index


def _patterns(X):
    obs = ~np.isnan(X)
    keys = np.packbits(obs, axis=1)
    groups = {}
    for i, k in enumerate(map(bytes, keys)):
        groups.setdefault(k, []).append(i)
    return [(np.flatnonzero(obs[v[0]]), np.array(v)) for v in groups.values()]


def class_stats(X, nv, delta_i, extra_i, mu, sigma, patterns, post=False):
    """For one class: log density (n,), Mahalanobis (n,), n observed dims (n,), and optionally posterior mean (n,d) / cov (n,d,d) of the true cues."""
    n, d = X.shape
    ll = np.zeros(n)
    maha = np.zeros(n)
    nobs = np.zeros(n)
    if post:
        pm = np.zeros((n, d))
        ps = np.zeros((n, d, d))
    for O, idx in patterns:
        o = len(O)
        nobs[idx] = o
        mean = mu[None, :] + delta_i[idx]
        if o == 0:
            if post:
                pm[idx] = mean
                ps[idx] = sigma[None]
            continue
        r = X[np.ix_(idx, O)] - mean[:, O]
        K = np.broadcast_to(sigma[np.ix_(O, O)], (len(idx), o, o)).copy()
        K[:, np.arange(o), np.arange(o)] += nv[np.ix_(idx, O)] + extra_i[np.ix_(idx, O)]
        L = np.linalg.cholesky(K)
        logdet = 2 * np.log(np.diagonal(L, axis1=1, axis2=2)).sum(1)
        alpha = np.linalg.solve(K, r[..., None])[..., 0]
        mh = (r * alpha).sum(1)
        ll[idx] = -0.5 * (o * LOG2PI + logdet + mh)
        maha[idx] = mh
        if post:
            sO = sigma[:, O]  # (d, o)
            pm[idx] = mean + alpha @ sO.T
            kinv = np.linalg.solve(K, np.broadcast_to(sO.T, (len(idx), o, d)))
            ps[idx] = sigma[None] - sO[None] @ kinv
    if post:
        return ll, maha, nobs, pm, ps
    return ll, maha, nobs


class Fit:
    """Fitted parameters. Arrays: mu (S,d), sigma (S,d,d) over S = classes x components states (class-major), pi (K,J) component weights
    within each class, delta (C,d), tau2 (d,), center/scale (d,), corpora (list)."""

    def __init__(self, mu, sigma, delta, tau2, center, scale, corpora, cues, effect_mask, loglik=None, n_iter=0, pi=None):
        self.mu, self.sigma, self.delta, self.tau2 = mu, sigma, delta, tau2
        self.pi = np.ones((mu.shape[0], 1)) if pi is None else pi
        self.center, self.scale = center, scale
        self.corpora, self.cues, self.effect_mask = list(corpora), list(cues), effect_mask
        self.loglik, self.n_iter = loglik, n_iter

    def to_dict(self):
        f = lambda a: np.asarray(a).tolist()
        return dict(
            mu=f(self.mu), sigma=f(self.sigma), delta=f(self.delta), tau2=f(self.tau2), center=f(self.center), scale=f(self.scale),
            corpora=self.corpora, cues=self.cues, effect_mask=f(self.effect_mask), loglik=self.loglik, n_iter=self.n_iter, pi=f(self.pi),
        )

    @staticmethod
    def from_dict(d):
        a = np.array
        return Fit(a(d["mu"]), a(d["sigma"]), a(d["delta"]), a(d["tau2"]), a(d["center"]), a(d["scale"]), d["corpora"], d["cues"],
                   a(d["effect_mask"], dtype=bool), d.get("loglik"), d.get("n_iter", 0), a(d["pi"]))


def _standardise(df, cues, center, scale):
    X = (df[cues].to_numpy(float) - center) / scale
    nv = np.zeros_like(X)
    j = cues.index("ln_s")
    nv[:, j] = np.nan_to_num(df["v_ln_s"].to_numpy(float), nan=0.0) / scale[j] ** 2
    return X, nv


def _corp_index(df, corpora):
    m = {c: i for i, c in enumerate(corpora)}
    return np.array([m.get(c, -1) for c in df["corpus"]])


def _delta_extra(fit, cidx):
    """Per-speaker offset (n,d) and extra variance (n,d): the corpus's offset if known, else 0 and tau2 on the effect cues."""
    n, d = len(cidx), fit.mu.shape[1]
    known = cidx >= 0
    delta_i = np.zeros((n, d))
    delta_i[known] = fit.delta[cidx[known]]
    extra_i = np.zeros((n, d))
    extra_i[~known] = fit.tau2 * fit.effect_mask
    return delta_i, extra_i


def _init_states(X, W0, K, J, seed):
    """Start values: per class, J states from a seeded J-means on the class's speakers (J = 1: the class mean and covariance).
    Returns mu (K*J,d), sigma (K*J,d,d), pi (K,J)."""
    d = X.shape[1]
    mu = np.zeros((K * J, d))
    sigma = np.zeros((K * J, d, d))
    pi = np.full((K, J), 1.0 / J)
    for k in range(K):
        m = W0[:, k] > 0.5
        Xk = X[m]
        cls_cov = pd_cov(Xk)
        cls_mu = np.nanmean(Xk, 0)
        if J == 1:
            mu[k], sigma[k] = cls_mu, cls_cov
            continue
        Z = np.where(np.isnan(Xk), cls_mu[None], Xk)
        rng = np.random.default_rng(seed + k)
        cent = Z[rng.choice(len(Z), J, replace=False)]
        for _ in range(15):
            lab = ((Z[:, None, :] - cent[None]) ** 2).sum(2).argmin(1)
            for j in range(J):
                if (lab == j).any():
                    cent[j] = Z[lab == j].mean(0)
        for j in range(J):
            sel = lab == j
            s_ = k * J + j
            if sel.sum() > 4 * d:
                mu[s_], sigma[s_] = np.nanmean(Xk[sel], 0), pd_cov(Xk[sel])
            else:
                mu[s_], sigma[s_] = cent[j], cls_cov
            pi[k, j] = max(sel.mean(), 1e-3)
        pi[k] /= pi[k].sum()
    return mu, sigma, pi


def fit_em(df, cfg, eps, classes="label", init=None, max_iter=None, standardise_from=None):
    """Fit by EM. classes="label": two classes from df['label'] with flip prior eps (dict corpus -> eps); "pooled": one class (all speakers).

    cfg["components"] = J mixture components per class (default 1). df["w"], if present, are speaker weights for the M step.
    init: a Fit to warm start from (also supplies centre/scale); standardise_from: a Fit whose centre/scale to reuse.
    """
    cues = list(cfg["cues"])
    d = len(cues)
    J = int(cfg.get("components", 1))
    effect = np.array([c in cfg["corpus_effect_cues"] for c in cues])
    raw = df[cues].to_numpy(float)
    corpora = sorted(df["corpus"].unique())
    src = init or standardise_from
    if src is not None:
        center, scale = src.center, src.scale
    else:
        center, scale = np.nanmean(raw, 0), np.nanstd(raw, 0)
    X, nv = _standardise(df, cues, center, scale)
    cidx = _corp_index(df, corpora)
    n = len(df)
    sw_i = df["w"].to_numpy(float) if "w" in df.columns else np.ones(n)
    if classes == "label":
        y = df["label"].to_numpy()
        e = np.array([eps.get(c, cfg["eps_default"]) for c in df["corpus"]])
        W0 = np.zeros((n, 2))
        W0[np.arange(n), np.where(y == 1, F, M)] = 1 - e
        W0[np.arange(n), np.where(y == 1, M, F)] = e
        K = 2
    else:
        W0 = np.ones((n, 1))
        K = 1
    S = K * J
    patt = _patterns(X)
    C = len(corpora)
    if init is not None:
        mu, sigma, delta, pi = init.mu.copy(), init.sigma.copy(), init.delta.copy(), init.pi.copy()
    else:
        mu, sigma, pi = _init_states(X, W0, K, J, cfg["seed"])
        delta = np.zeros((C, d))
    ridge = cfg["ridge"]
    prev = -np.inf
    tot = 0.0
    it = 0
    for it in range(1, (max_iter or cfg["em_max_iter"]) + 1):
        delta_i = delta[cidx]
        zero = np.zeros_like(X)
        lls, ms, Ss = [], [], []
        for s_ in range(S):
            ll, _, _, pm, ps = class_stats(X, nv, delta_i, zero, mu[s_], sigma[s_], patt, post=True)
            lls.append(ll)
            ms.append(pm)
            Ss.append(ps)
        L = np.stack(lls, 1) + np.log(np.maximum(np.repeat(W0, J, axis=1), 1e-300)) + np.log(np.maximum(pi.reshape(-1), 1e-300))[None]
        mx = L.max(1, keepdims=True)
        lse = mx[:, 0] + np.log(np.exp(L - mx).sum(1))
        tot = float((sw_i * lse).sum())
        W = np.exp(L - lse[:, None]) * sw_i[:, None]
        # M step: state means and covariances, then corpus offsets, then centre the offsets (sum to zero over corpora)
        for s_ in range(S):
            w = W[:, s_]
            sw = w.sum()
            if sw < 1e-8:
                continue
            mu[s_] = (w[:, None] * (ms[s_] - delta_i)).sum(0) / sw
            r = ms[s_] - delta_i - mu[s_]
            sigma[s_] = (np.einsum("i,ij,ik->jk", w, r, r) + np.einsum("i,ijk->jk", w, Ss[s_])) / sw + ridge * np.eye(d)
            sigma[s_] = 0.5 * (sigma[s_] + sigma[s_].T)  # round-off in the antisymmetric part otherwise grows over iterations
        tw = W.reshape(n, K, J).sum(0)  # (K,J) weight per state
        pi = tw / np.maximum(tw.sum(1, keepdims=True), 1e-12)
        if C > 0 and effect.any():
            num = np.zeros((C, d))
            den = np.zeros(C)
            for s_ in range(S):
                rr = W[:, s_, None] * (ms[s_] - mu[s_])
                np.add.at(num, cidx, rr)
                np.add.at(den, cidx, W[:, s_])
            delta = np.where(effect[None], num / den[:, None], 0.0)
            shift = delta.mean(0)
            delta = delta - shift  # sum to zero over corpora; the shift goes to the state means
            mu = mu + shift
        if abs(tot - prev) < cfg["em_tol"] * max(1.0, abs(tot)):
            break
        prev = tot
    if C >= 2:
        tau2 = np.maximum(delta.var(0, ddof=1), cfg["tau2_floor"]) * effect
    else:
        tau2 = np.full(d, cfg["tau2_floor"]) * effect
    return Fit(mu, sigma, delta, tau2, center, scale, corpora, cues, effect, float(tot), it, pi)


def pd_cov(X):
    """Pairwise-complete covariance made positive definite (start value only)."""
    d = X.shape[1]
    c = np.zeros((d, d))
    for i in range(d):
        for j in range(i, d):
            m = ~(np.isnan(X[:, i]) | np.isnan(X[:, j]))
            c[i, j] = c[j, i] = np.cov(X[m, i], X[m, j])[0, 1] if m.sum() > 2 else 0.0
    w, V = np.linalg.eigh(c)
    return (V * np.maximum(w, 1e-3)) @ V.T


def class_loglik(fit, df, k_classes=2, nv_scale=1.0):
    """Log density, Mahalanobis, n observed per class for df under fit (corpus offsets if known, tau2 marginalisation if not)."""
    X, nv = _standardise(df, fit.cues, fit.center, fit.scale)
    return _class_loglik_arrays(fit, X, nv * nv_scale, _corp_index(df, fit.corpora))


def _class_loglik_arrays(fit, X, nv, cidx):
    """Per class: log density (mixture: log sum_j pi_j N_j), Mahalanobis distance of the best-fitting component, n observed dims."""
    patt = _patterns(X)
    delta_i, extra_i = _delta_extra(fit, cidx)
    S = fit.mu.shape[0]
    K, J = fit.pi.shape
    out = [class_stats(X, nv, delta_i, extra_i, fit.mu[s_], fit.sigma[s_], patt) for s_ in range(S)]
    ll = np.stack([o[0] for o in out], 1).reshape(len(X), K, J) + np.log(np.maximum(fit.pi, 1e-300))[None]
    mh = np.stack([o[1] for o in out], 1).reshape(len(X), K, J)
    mx = ll.max(2, keepdims=True)
    cls_ll = mx[..., 0] + np.log(np.exp(ll - mx).sum(2))
    return cls_ll, mh.min(2), out[0][2]


def p_female_true(fit, df):
    ll, _, _ = class_loglik(fit, df)
    return 1 / (1 + np.exp(ll[:, M] - ll[:, F]))


def to_label_prob(p_true, eps):
    """P(label = F) given P(true class = F) and a flip probability eps."""
    return (1 - eps) * p_true + eps * (1 - p_true)


class Model:
    """Class model + pooled all-speaker density + bootstrap draws for the interval + typicality thresholds."""

    def __init__(self, cfg, fit, pooled, boots, thr):
        self.cfg, self.fit, self.pooled, self.boots, self.thr = cfg, fit, pooled, boots, thr

    def eps_for(self, df):
        return np.array([self.cfg["eps_prior_mean"].get(c, self.cfg["eps_default"]) for c in df["corpus"]])

    def to_dict(self):
        return dict(fit=self.fit.to_dict(), pooled=self.pooled.to_dict(), boots=[b.to_dict() for b in self.boots], thr=list(self.thr))

    @staticmethod
    def from_dict(cfg, d):
        return Model(cfg, Fit.from_dict(d["fit"]), Fit.from_dict(d["pooled"]), [Fit.from_dict(b) for b in d["boots"]], tuple(d["thr"]))

    def predict(self, df, intervals=True, seed=None):
        """DataFrame (same index as df): p_true, p_label (reported P(F)), 90/95% interval of p_label, log densities, typicality, less_certain."""
        cfg = self.cfg
        eps = self.eps_for(df)
        ll, maha, nobs = class_loglik(self.fit, df)
        p_true = 1 / (1 + np.exp(ll[:, M] - ll[:, F]))
        out = pd.DataFrame(index=df.index)
        out["p_true"] = p_true
        out["p_label"] = to_label_prob(p_true, eps)
        lla, mha, noa = class_loglik(self.pooled, df)
        out["ll_F"], out["ll_M"], out["ll_all"] = ll[:, F], ll[:, M], lla[:, 0]
        out["typ_F"] = chi2.sf(maha[:, F], np.maximum(nobs, 1))
        out["typ_M"] = chi2.sf(maha[:, M], np.maximum(nobs, 1))
        out["typ_all"] = chi2.sf(mha[:, 0], np.maximum(noa, 1))
        out["less_certain"] = (out["typ_F"] < self.thr[F]) & (out["typ_M"] < self.thr[M])
        if intervals and self.boots:
            rng = np.random.default_rng(cfg["seed"] if seed is None else seed)
            X0, nv0 = _standardise(df, self.fit.cues, self.fit.center, self.fit.scale)
            j = self.fit.cues.index("ln_s")
            sd = np.sqrt(nv0[:, j])
            nvz = nv0.copy()
            nvz[:, j] = 0.0
            draws = []
            for b in self.boots:
                cidx = _corp_index(df, b.corpora)
                for _ in range(cfg["measurement_draws"]):
                    X = X0.copy()
                    X[:, j] = X[:, j] + rng.standard_normal(len(df)) * sd  # NaN stays NaN
                    llb, _, _ = _class_loglik_arrays(b, X, nvz, cidx)
                    pt = 1 / (1 + np.exp(llb[:, M] - llb[:, F]))
                    draws.append(to_label_prob(pt, eps))
            D = np.stack(draws, 0)
            for lvl, (a, bq) in {"90": (5, 95), "95": (2.5, 97.5)}.items():
                out["lo" + lvl] = np.minimum(np.percentile(D, a, 0), out["p_label"])
                out["hi" + lvl] = np.maximum(np.percentile(D, bq, 0), out["p_label"])
        return out


def vq_config(cfg):
    """The config of the voice-quality ablation (plan 106; voice-quality.md section 6): the core cues plus cfg["voice_quality"]["extra_cues"],
    with corpus offsets on cfg["voice_quality"]["effect_cues"] in addition to the core's. The frozen package fits and scores both."""
    vq = cfg["voice_quality"]
    c = dict(cfg)
    c["cues"] = list(cfg["cues"]) + [x for x in vq["extra_cues"] if x not in cfg["cues"]]
    c["corpus_effect_cues"] = list(cfg["corpus_effect_cues"]) + [x for x in vq["effect_cues"] if x not in cfg["corpus_effect_cues"]]
    return c


def fit_model(df, cfg, intervals=True, workers=1):
    """Fit the full model on df (dev speakers only): class fit, pooled density, bootstrap refits, typicality thresholds."""
    eps = cfg["eps_prior_mean"]
    fit = fit_em(df, cfg, eps)
    pooled = fit_em(df, cfg, eps, classes="pooled")
    # typicality thresholds: the quantile of own-class typicality among training speakers of that label (draft section 2)
    ll, maha, nobs = class_loglik(fit, df)
    typ = chi2.sf(maha, np.maximum(nobs, 1)[:, None])
    q = cfg["less_certain_quantile"]
    y = df["label"].to_numpy()
    thr = (float(np.quantile(typ[y == 1, F], q)), float(np.quantile(typ[y == 0, M], q)))
    boots = []
    if intervals:
        rng = np.random.default_rng(cfg["seed"])
        strata = df.groupby(["corpus", "label"]).indices
        idx_sets = []
        for _ in range(cfg["bootstrap_fits"]):
            idx_sets.append(np.concatenate([rng.choice(ix, len(ix), replace=True) for ix in strata.values()]))
        args = [(df.iloc[ix], cfg, eps, fit) for ix in idx_sets]
        if workers > 1:
            from concurrent.futures import ProcessPoolExecutor

            with ProcessPoolExecutor(workers) as ex:
                boots = list(ex.map(_boot_one, args))
        else:
            boots = [_boot_one(a) for a in args]
    return Model(cfg, fit, pooled, boots, thr)


def _boot_one(a):
    d, cfg, eps, fit = a
    return fit_em(d, cfg, eps, init=fit, max_iter=cfg["bootstrap_em_iter"])
