"""Dev evaluation: 5-fold CV by speaker over the dev folds, leave-one-corpus-out, group reports (draft sections 4-5). Text report, aggregates only."""
import hashlib
import json

import numpy as np
import pandas as pd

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


def block(name, s):
    keys = ["n", "n_F", "n_M", "auc", "logloss_cb", "brier", "brier_cb", "ece", "cov90", "cov95", "less_certain"]
    return "  %-26s " % name + "  ".join("%s=%s" % (k, ("%d" % s[k]) if k.startswith("n") else _fmt(s[k])) for k in keys if k in s)


def parameter_lines(model):
    f = model.fit
    cues = f.cues
    raw_mu = f.mu * f.scale + f.center
    lines = ["  cues: " + ", ".join(cues), "  class means (F, M) in cue units:"]
    for j, c in enumerate(cues):
        lines.append("    %-9s F=%8.3f  M=%8.3f   corpus offsets (%s): %s   tau (new corpus) = %.3f" % (
            c, raw_mu[0, j], raw_mu[1, j], ",".join(f.corpora), " ".join("%+.3f" % (f.delta[i, j] * f.scale[j]) for i in range(len(f.corpora))),
            np.sqrt(f.tau2[j]) * f.scale[j]))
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
