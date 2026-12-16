"""Dev evaluation: 5-fold CV by speaker over the dev folds, leave-one-corpus-out, group reports (draft sections 4-5). Text report, aggregates only."""
import hashlib
import json

import numpy as np
import pandas as pd

from scipy.special import expit, logit

from . import metrics as mt
from .model import fit_model

GROUPS = [("label_name", "label (sex)"), ("corpus", "corpus"), ("age_band", "age band"), ("accent", "accent group"),
          ("f0_band", "F0 band (median, Hz)"), ("snr_band", "SNR band")]
ACCENT_MIN = 50


def cv_predictions(df, cfg, workers=1, log=print):
    """Out-of-fold predictions: each dev fold is scored by a model fitted on the other dev folds (the corpus is known)."""
    parts = []
    for f in sorted(df["fold"].unique()):
        tr, te = df[df["fold"] != f], df[df["fold"] == f]
        log("cv fold %s: train %d, test %d" % (f, len(tr), len(te)))
        m = fit_model(tr, cfg, workers=workers)
        p = m.predict(te)
        p["fold"] = f
        parts.append(p)
    return pd.concat(parts).loc[df.index]


def loco_predictions(df, cfg, workers=1, log=print):
    """Each corpus is left out whole; the model trained on the others scores it with the corpus terms marginalised."""
    parts = {}
    for c in sorted(df["corpus"].unique()):
        tr, te = df[df["corpus"] != c], df[df["corpus"] == c]
        log("loco %s: train %d, test %d" % (c, len(tr), len(te)))
        m = fit_model(tr, cfg, workers=workers)
        parts[c] = m.predict(te)
    return pd.concat(parts.values()).loc[df.index]


def _sum(df, pr, col="p_label"):
    iv = {}
    if "lo90" in pr:
        iv = dict(lo90=pr["lo90"].to_numpy(), hi90=pr["hi90"].to_numpy(), lo95=pr["lo95"].to_numpy(), hi95=pr["hi95"].to_numpy())
    return mt.summary(df["label"].to_numpy(), pr[col].to_numpy(), less=pr["less_certain"].to_numpy(), **iv)


def _fmt(x, nd=3):
    return "  nan" if x is None or not np.isfinite(x) else ("%.*f" % (nd, x))


def group_table(df, pr, cfg, col, title, rng):
    d = df.copy()
    if col == "accent":
        cnt = d["accent"].value_counts()
        d["accent"] = np.where(d["accent"].map(cnt) >= ACCENT_MIN, d["accent"], "other (<%d)" % ACCENT_MIN)
    lines = ["  %s" % title,
             "    %-28s %5s %5s %5s  %-22s %-22s %-22s %-22s" % ("group", "n", "nF", "nM", "AUC [95% CI]", "logloss_cb [95% CI]", "Brier [95% CI]", "ECE [95% CI]")]
    for g, sub in d.groupby(col):
        y, p = sub["label"].to_numpy(), pr.loc[sub.index, "p_label"].to_numpy()
        n = len(sub)
        if n < cfg["min_group_n"]:
            lines.append("    %-28s %5d  (fewer than %d speakers: count only)" % (g, n, cfg["min_group_n"]))
            continue
        cells = []
        for fn in (mt.auc, mt.log_loss_cb, mt.brier, lambda a, b: mt.ece(a, b, cfg["reliability_bins"])):
            lo, hi = mt.bootstrap_ci(y, p, fn, cfg["group_bootstrap"], rng)
            cells.append("%s [%s,%s]" % (_fmt(fn(y, p)), _fmt(lo), _fmt(hi)))
        lines.append("    %-28s %5d %5d %5d  %-22s %-22s %-22s %-22s" % (str(g)[:28], n, (y == 1).sum(), (y == 0).sum(), *cells))
    return lines


def graded_check(df, pr, B=1000, seed=0, min_n=5):
    """LibriTTS-P graded check (plan 155; draft section 6 test 1): Spearman correlation of P(F) with the listener femininity sum
    (`ltp_sum`, F positive), overall and within each label, with 95% speaker-bootstrap percentile CIs. P(F) enters as the log odds
    ll_F - ll_M, which has the same ranks as P(F) without the ties of a saturated probability. Only speakers with an annotation count.
    Returns [dict(group, n, rho, lo, hi, n_levels)] (rho nan when fewer than min_n speakers or no variation)."""
    from scipy.stats import spearmanr

    d = df.assign(_s=(pr["ll_F"] - pr["ll_M"]).to_numpy())
    d = d[d["ltp_sum"].notna()]
    rng = np.random.default_rng(seed)
    out = []
    for name, sub in [("all annotated", d)] + [("label " + g, s) for g, s in d.groupby("label_name")]:
        n = len(sub)
        x, y = sub["_s"].to_numpy(), sub["ltp_sum"].to_numpy()
        rec = dict(group=name, n=n, rho=float("nan"), lo=float("nan"), hi=float("nan"), n_levels=int(len(np.unique(y))))
        if n >= min_n and len(np.unique(y)) > 1:
            rec["rho"] = float(spearmanr(x, y)[0])
            vals = []
            for _ in range(B):
                i = rng.integers(0, n, n)
                if len(np.unique(y[i])) > 1:
                    vals.append(spearmanr(x[i], y[i])[0])
            if len(vals) >= B // 2:
                rec["lo"], rec["hi"] = float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))
        out.append(rec)
    return out


def graded_lines(res):
    L = ["  %-16s %6s %8s  %-20s %s" % ("group", "n", "rho", "95% CI", "distinct sums")]
    for r in res:
        L.append("  %-16s %6d %8s  [%s, %s]  %d" % (r["group"], r["n"], _fmt(r["rho"]), _fmt(r["lo"]), _fmt(r["hi"]), r["n_levels"]))
    return L


def _L(x):
    return logit(np.clip(x, 1e-9, 1 - 1e-9))


def inflate(p, lo, hi, k):
    """Multiply the logit-scale half-widths of the interval (lo, hi) around p by k."""
    z = _L(p)
    return expit(z - k * (z - _L(lo))), expit(z + k * (_L(hi) - z))


def covered_share(q, p, lo, hi, k):
    a, b = inflate(p, lo, hi, k)
    return float(np.mean((a <= q) & (q <= b)))


def interval_check(y, p, lo, hi, nominal, grid=(1, 2, 3, 5, 10, 100, 1000)):
    """Per-speaker coverage of two candidate 'calibrated probability' targets as the inflation factor k grows:
    (A) the observed rate of the speaker's reliability bin; (B) the Platt recalibration of logit(p) fitted on the same predictions.
    Returns {target: (coverage by k, smallest grid k reaching `nominal` or None)}."""
    from scipy.optimize import minimize

    y, p = np.asarray(y), np.asarray(p)
    b = np.minimum((p * 10).astype(int), 9)
    rate = np.array([y[b == i].mean() if (b == i).any() else np.nan for i in range(10)])
    z = _L(p)

    def nll(t):
        pr = np.clip(expit(t[0] + t[1] * z), 1e-12, 1 - 1e-12)
        return -np.sum(y * np.log(pr) + (1 - y) * np.log(1 - pr))

    t = minimize(nll, [0.0, 1.0]).x
    out = {}
    for name, q in (("bin rate", rate[b]), ("Platt recalibration", expit(t[0] + t[1] * z))):
        cov = {k: covered_share(q, p, lo, hi, k) for k in grid}
        out[name] = (cov, next((k for k in grid if cov[k] >= nominal), None))
    return out


def prior_shifted(pr, df, cfg):
    """Descriptive: the same likelihoods with the prior set to each corpus's F base rate among the dev speakers (not adopted)."""
    base = df.groupby("corpus")["label"].mean()
    pi = df["corpus"].map(base).to_numpy()
    pt = expit(pr["ll_F"].to_numpy() - pr["ll_M"].to_numpy() + _L(pi))
    eps = np.array([cfg["eps_prior_mean"].get(c, cfg["eps_default"]) for c in df["corpus"]])
    return (1 - eps) * pt + eps * (1 - pt), base


def weighted_block(df, pr, cfg, name):
    """Calibration after reweighting each corpus to 50/50 classes, beside the unweighted values."""
    y, p = df["label"].to_numpy(), pr["p_label"].to_numpy()
    w = mt.balance_weights(df["corpus"].to_numpy(), y)
    bins = cfg["reliability_bins"]
    return "  %-14s unweighted: ECE=%s Brier=%s | 50/50 per corpus: ECE=%s Brier=%s logloss=%s" % (
        name, _fmt(mt.ece(y, p, bins)), _fmt(mt.brier(y, p)), _fmt(mt.ece(y, p, bins, w)), _fmt(mt.brier_w(y, p, w)), _fmt(mt.log_loss_plain(y, p, w)))


def block(name, s):
    keys = ["n", "n_F", "n_M", "auc", "logloss_cb", "brier", "brier_cb", "ece", "cov90", "cov95", "less_certain"]
    return "  %-26s " % name + "  ".join("%s=%s" % (k, ("%d" % s[k]) if k.startswith("n") else _fmt(s[k])) for k in keys if k in s)


def parameter_lines(model):
    f = model.fit
    cues = f.cues
    K, J = f.pi.shape
    cm = np.einsum("kj,kjd->kd", f.pi, f.mu.reshape(K, J, -1))  # class mean (mixture: weighted mean of the components)
    raw_mu = cm * f.scale + f.center
    lines = ["  cues: " + ", ".join(cues), "  class means (F, M) in cue units:"]
    for j, c in enumerate(cues):
        lines.append("    %-9s F=%8.3f  M=%8.3f   corpus offsets (%s): %s   tau (new corpus) = %.3f" % (
            c, raw_mu[0, j], raw_mu[1, j], ",".join(f.corpora), " ".join("%+.3f" % (f.delta[i, j] * f.scale[j]) for i in range(len(f.corpora))),
            np.sqrt(f.tau2[j]) * f.scale[j]))
    if J > 1:
        lines.append("  mixture components per class: %d; weights F %s, M %s" % (J, " ".join("%.3f" % x for x in f.pi[0]), " ".join("%.3f" % x for x in f.pi[1])))
    lines.append("  typicality thresholds (own-class %g quantile): F=%.4f M=%.4f" % (model.cfg["less_certain_quantile"], model.thr[0], model.thr[1]))
    return lines


def dev_report(df, cfg, version, workers=1, log=print, hashes=None):
    rng = np.random.default_rng(cfg["seed"])
    cv = cv_predictions(df, cfg, workers, log)
    loco = loco_predictions(df, cfg, workers, log)
    log("full dev fit")
    full = fit_model(df, cfg, workers=workers)
    L = ["M3 core model: dev report (cue tables %s)" % version, "=" * 78,
         "Dev folds 0-4 only. Locked folds were not read. Aggregates only; no per-speaker rows.", ""]
    if hashes:
        L += ["inputs: " + json.dumps(hashes, sort_keys=True), ""]
    L += ["config sha256 %s" % hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest(), ""]
    L += ["Speakers used (after exclusions, duplicates assigned by the split files):"]
    for (c, lab), g in df.groupby(["corpus", "label_name"]):
        L.append("  %-12s %s %5d" % (c, lab, len(g)))
    L += ["Missing cues (share of speakers; marginalised by the model):"]
    for c, g in df.groupby("corpus"):
        L.append("  %-12s " % c + "  ".join("%s=%.3f" % (k, g[k].isna().mean()) for k in cfg["cues"]))
    L += ["", "Cross-validation: 5 folds by speaker over the dev folds (corpus known, corpus terms used)", "-" * 78]
    L.append(block("all", _sum(df, cv)))
    L.append(block("all, P(true class) not label", _sum(df, cv.assign(p_label=cv["p_true"]))))
    for c, g in df.groupby("corpus"):
        L.append(block(c, _sum(g, cv.loc[g.index])))
    L += ["", "Reliability (CV, all speakers, %d equal-width bins of P(F)); mean 95%% interval per bin" % cfg["reliability_bins"]]
    L.append("    %3s %6s %8s %8s %8s %8s" % ("bin", "n", "mean_p", "observed", "lo95", "hi95"))
    for r in mt.reliability(df["label"].to_numpy(), cv["p_label"].to_numpy(), cfg["reliability_bins"], cv["lo95"].to_numpy(), cv["hi95"].to_numpy()):
        L.append("    %3d %6d %8.3f %8.3f %8.3f %8.3f" % (r["bin"], r["n"], r["mean_p"], r["obs"], r["lo"], r["hi"]))
    L += ["", "Typicality (CV): share flagged less certain, and quantiles of typicality under the all-speaker density"]
    L.append("  less-certain rate %.4f; typ_all quantiles 1/5/25/50%%: %s" % (cv["less_certain"].mean(), " ".join("%.3f" % np.quantile(cv["typ_all"], q) for q in (0.01, 0.05, 0.25, 0.5))))
    for lab, g in df.groupby("label_name"):
        L.append("    label %s: less-certain rate %.4f" % (lab, cv.loc[g.index, "less_certain"].mean()))
    L += ["", "Calibration after reweighting each corpus to 50/50 classes (weights per speaker; prior stays 0.5), CV predictions", "-" * 78]
    L.append(weighted_block(df, cv, cfg, "all"))
    for c, g in df.groupby("corpus"):
        L.append(weighted_block(g, cv.loc[g.index], cfg, c))
    yb, pb = df["label"].to_numpy(), cv["p_label"].to_numpy()
    wb = mt.balance_weights(df["corpus"].to_numpy(), yb)
    L.append("  Reliability, all speakers, reweighted (weight sum n, weighted mean p, weighted observed rate):")
    L.append("    %3s %8s %8s %8s" % ("bin", "n_w", "mean_p", "observed"))
    for r in mt.reliability(yb, pb, cfg["reliability_bins"], w=wb):
        L.append("    %3d %8.1f %8.3f %8.3f" % (r["bin"], r["n"], r["mean_p"], r["obs"]))
    L.append("  Reliability, Common Voice, reweighted:")
    g = df[df["corpus"] == "commonvoice"]
    for r in mt.reliability(g["label"].to_numpy(), cv.loc[g.index, "p_label"].to_numpy(), cfg["reliability_bins"], w=mt.balance_weights(g["corpus"].to_numpy(), g["label"].to_numpy())):
        L.append("    %3d %8.1f %8.3f %8.3f" % (r["bin"], r["n"], r["mean_p"], r["obs"]))
    L += ["", "Corpus-prior sensitivity (descriptive, NOT adopted): prior = each corpus's F base rate among dev speakers, CV likelihoods", "-" * 78]
    p2, base = prior_shifted(cv, df, cfg)
    L.append("  base rates F: " + ", ".join("%s=%.3f" % (c, v) for c, v in base.items()))
    L.append("  %-14s %s %s %s %s %s %s" % ("", "logloss(0.5)", "logloss(base)", "cb_ll(0.5)", "cb_ll(base)", "Brier(0.5)", "Brier(base)"))
    for name, g in [("all", df)] + list(df.groupby("corpus")):
        y_, a_, b_ = g["label"].to_numpy(), cv.loc[g.index, "p_label"].to_numpy(), p2[df.index.get_indexer(g.index)]
        L.append("  %-14s %12s %13s %10s %11s %10s %11s" % (name, _fmt(mt.log_loss_plain(y_, a_)), _fmt(mt.log_loss_plain(y_, b_)), _fmt(mt.log_loss_cb(y_, a_)),
                                                          _fmt(mt.log_loss_cb(y_, b_)), _fmt(mt.brier(y_, a_)), _fmt(mt.brier(y_, b_))))
    L += ["", "Interval inflation check (per-speaker coverage of a calibrated-probability target; CV predictions; k multiplies the logit half-width)", "-" * 78]
    for lvl, nom in (("95", 0.95), ("90", 0.90)):
        chk = interval_check(yb, pb, cv["lo" + lvl].to_numpy(), cv["hi" + lvl].to_numpy(), nom)
        for tname, (cov, kk) in chk.items():
            L.append("  %s%% interval, target = %-20s coverage by k: %s ; smallest k reaching %.2f: %s" % (
                lvl, tname, " ".join("k=%g:%.3f" % (k, v) for k, v in cov.items()), nom, kk if kk is not None else "none up to 1000"))
    L.append("  cfg interval_inflation = %s (null: no defensible per-speaker criterion; see DECISIONS.md I1)" % cfg.get("interval_inflation"))
    L += ["", "Leave-one-corpus-out (trained on the other corpora; corpus terms marginalised)", "-" * 78]
    for c, g in df.groupby("corpus"):
        L.append(block("held out " + c, _sum(g, loco.loc[g.index])))
    L.append(block("all, pooled", _sum(df, loco)))
    L += ["", "Group reports (CV predictions; 95%% speaker-bootstrap CIs, %d resamples)" % cfg["group_bootstrap"], "-" * 78]
    for col, title in GROUPS:
        L += group_table(df, cv, cfg, col, title, rng)
    L += ["", "Group reports, leave-one-corpus-out: label and corpus"]
    for col, title in GROUPS[:2]:
        L += group_table(df, loco, cfg, col, title, rng)
    L += ["", "Fit on all dev speakers (the model that would be frozen)", "-" * 78] + parameter_lines(full)
    L += ["  EM iterations: class fit %d, pooled fit %d; bootstrap refits %d" % (full.fit.n_iter, full.pooled.n_iter, len(full.boots))]
    return "\n".join(L) + "\n", full
