#!/usr/bin/env python3
"""M3 challenger, dev only (bench/PREREGISTRATION_M3_DRAFT.md section 3): frozen ECAPA-TDNN speaker embeddings plus a logistic head.

  python3 bench/m3/challenger.py merge --emb-dir DIR --out-dir DIR --version v3 SHARD.jsonl ...
  python3 bench/m3/challenger.py dev   --version v3 [--cues DIR] [--emb-dir DIR] [--out FILE]

Rows of the dev commands come only from data.load_embeddings (dev folds 0-4, excluded speakers dropped, same labels and split files as the
core model); the dev commands have no locked option. The frozen head (`fit_frozen`, run by `run.py freeze`) is fitted on all dev speakers with
the penalty fixed at the dev choice; `score_frozen` is the only function that applies it to locked or external embeddings, behind the G2 guard. The report has the layout of the core dev report (evaluate.dev_report),
aggregates only. Head: standardised 192-d embedding, L2-penalised logistic regression with class weights that make the prior 0.5 (as the core).
The penalty is chosen on dev only, inside each training set, by the criterion of section 4 (class-balanced log loss) over the
training set's own dev folds; ties go to the larger penalty (simpler). The core's label-flip prior (eps) and corpus terms are not used.
"""
import argparse
import glob
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.special import expit  # noqa: E402

from m3 import data, evaluate, features, freeze  # noqa: E402
from m3 import metrics as mt  # noqa: E402

LAMBDAS = (1e-4, 1e-3, 1e-2, 1e-1, 1.0)  # L2 penalty on the mean class-weighted log loss; tuned on dev only
PENALTY_FROZEN = 0.01  # the dev choice in every fold (Amendment 2, item 6: "C = 0.01"); the frozen head is NOT tuned again at freeze


# ---------- shard merge ----------
def merge_shards(files, out_dir, version):
    """Merge shard JSONL files (bench/m3/EMBEDDINGS.md) into <corpus>.embeddings.<version>.jsonl, sorted by speaker.
    A speaker present in several shards (a Common Voice speaker in more than one dataset) gets the n_utts-weighted mean of its vectors
    and the summed n_utts, so it is the mean over all its embedded utterances. Returns {corpus: (speakers, merged speakers)}."""
    acc = {}
    dup = {}
    for fn in files:
        with open(fn) as f:
            for line in f:
                e = json.loads(line)
                if len(e["embedding"]) != data.EMB_DIM:
                    raise ValueError("%s: embedding has %d values" % (fn, len(e["embedding"])))
                k = (e["corpus"], str(e["speaker"]))
                v, n = np.asarray(e["embedding"], float), int(e["n_utts"])
                if k in acc:
                    dup[e["corpus"]] = dup.get(e["corpus"], 0) + 1
                    s, m = acc[k]
                    acc[k] = (s + v * n, m + n)
                else:
                    acc[k] = (v * n, n)
    os.makedirs(out_dir, exist_ok=True)
    out = {}
    for c in sorted({k[0] for k in acc}):
        keys = sorted(k for k in acc if k[0] == c)
        with open(os.path.join(out_dir, "%s.embeddings.%s.jsonl" % (c, version)), "w") as f:
            for k in keys:
                s, n = acc[k]
                f.write(json.dumps({"corpus": c, "speaker": k[1], "n_utts": n, "embedding": [round(float(x), 5) for x in s / n]}, separators=(",", ":")) + "\n")
        out[c] = (len(keys), dup.get(c, 0))
    return out


# ---------- head ----------
def class_weights(y):
    """Per-speaker weights, each class half of the total (prior 0.5), mean 1."""
    y = np.asarray(y)
    w = np.where(y == 1, 0.5 / max((y == 1).sum(), 1), 0.5 / max((y == 0).sum(), 1))
    return w * len(y)


def fit_head(X, y, lam):
    mu, sd = X.mean(axis=0), X.std(axis=0)
    sd[sd < 1e-8] = 1.0
    Z = (X - mu) / sd
    w = class_weights(y)
    n = len(y)

    def f(t):
        z = Z @ t[:-1] + t[-1]
        nll = np.logaddexp(0, z) - y * z
        p = expit(z)
        g = w * (p - y) / n
        return (w * nll).sum() / n + 0.5 * lam * (t[:-1] @ t[:-1]), np.append(Z.T @ g + lam * t[:-1], g.sum())

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=True, method="L-BFGS-B", options={"maxiter": 500})
    return dict(mu=mu, sd=sd, beta=r.x[:-1], b=r.x[-1])


def predict_head(m, X):
    return expit(((X - m["mu"]) / m["sd"]) @ m["beta"] + m["b"])


def choose_lambda(X, y, folds, lambdas=LAMBDAS):
    """Penalty with the lowest class-balanced log loss of out-of-fold predictions over the given (training) rows' own dev folds."""
    ufold = sorted(set(folds))
    score = {}
    for lam in lambdas:
        p = np.zeros(len(y))
        for f in ufold:
            te = folds == f
            p[te] = predict_head(fit_head(X[~te], y[~te], lam), X[te])
        score[lam] = mt.log_loss_cb(y, p)
    best = min(score.values())
    return max(l for l in lambdas if score[l] <= best + 1e-9), score  # ties and near-ties (1e-9) go to the larger penalty


def _fit_tuned(X, y, folds):
    lam, _ = choose_lambda(X, y, folds)
    return fit_head(X, y, lam), lam


def cv_predictions(df, X, log=print):
    """Each dev fold is scored by a head fitted on the other dev folds, its penalty chosen inside those folds."""
    p = np.zeros(len(df))
    lams = {}
    fold = df["fold"].to_numpy()
    y = df["label"].to_numpy()
    for f in sorted(set(fold)):
        te = fold == f
        m, lam = _fit_tuned(X[~te], y[~te], fold[~te])
        lams[f] = lam
        p[te] = predict_head(m, X[te])
        log("cv fold %s: train %d, test %d, lambda %g" % (f, (~te).sum(), te.sum(), lam))
    return p, lams


def loco_predictions(df, X, log=print):
    """Each corpus is left out whole; the head fitted on the others (penalty chosen on their dev folds) scores it."""
    p = np.zeros(len(df))
    corp = df["corpus"].to_numpy()
    fold = df["fold"].to_numpy()
    y = df["label"].to_numpy()
    lams = {}
    for c in sorted(set(corp)):
        te = corp == c
        m, lam = _fit_tuned(X[~te], y[~te], fold[~te])
        lams[c] = lam
        p[te] = predict_head(m, X[te])
        log("loco %s: train %d, test %d, lambda %g" % (c, (~te).sum(), te.sum(), lam))
    return p, lams


# ---------- frozen head (freeze, locked and external scoring) ----------
def fit_frozen(df, X, penalty=PENALTY_FROZEN):
    """The frozen challenger head: standardised embedding, class-weighted (prior 0.5) L2 logistic, fixed penalty, fitted on ALL dev speakers
    (no inner tuning). Refuses rows outside the dev folds. Returns a JSON-able dict (written to frozen_params_challenger.json by freeze)."""
    bad = sorted(set(map(str, df["fold"])) - set(data.DEV_FOLDS))
    if bad:
        raise ValueError("the frozen head is fitted on dev folds only; got folds %s" % bad)
    y = df["label"].to_numpy()
    m = fit_head(np.asarray(X, float), y, penalty)
    return dict(kind="logistic-l2", penalty=float(penalty), embedding_dim=int(X.shape[1]), n=int(len(y)), n_F=int((y == 1).sum()), n_M=int((y == 0).sum()),
                mu=[float(v) for v in m["mu"]], sd=[float(v) for v in m["sd"]], beta=[float(v) for v in m["beta"]], b=float(m["b"]))


def load_frozen(paths):
    with open(os.path.join(paths.m3, freeze.PARAMS_CHALLENGER_NAME)) as f:
        d = json.load(f)
    return dict(mu=np.array(d["mu"]), sd=np.array(d["sd"]), beta=np.array(d["beta"]), b=d["b"])


def score_frozen(paths, X, locked):
    """P(F) of the frozen head for locked or external embeddings. G2 guard: locked must be True, M3_LOCKED_OK=1 and FROZEN.json must match
    (config, every code file incl. this one, all parameter files) or data.LockedDataError is raised before the head file is read."""
    if not locked:
        raise data.LockedDataError("challenger scoring of locked or external data needs locked=True")
    data.check_locked_allowed(paths, True)
    return predict_head(load_frozen(paths), np.asarray(X, float))


# ---------- report ----------
def _block(name, y, p):
    s = mt.summary(y, p)
    return evaluate.block(name, s)


def dev_report(df, X, version, cfg, hashes=None, log=print):
    rng = np.random.default_rng(cfg["seed"])
    y = df["label"].to_numpy()
    cvp, cv_lams = cv_predictions(df, X, log)
    lop, lo_lams = loco_predictions(df, X, log)
    log("full dev fit")
    full, full_lam = _fit_tuned(X, y, df["fold"].to_numpy())
    cv = pd.DataFrame({"p_label": cvp}, index=df.index)
    loco = pd.DataFrame({"p_label": lop}, index=df.index)
    bins = cfg["reliability_bins"]
    L = ["M3 challenger (ECAPA-TDNN embeddings + logistic head): dev report (cue tables %s, embeddings %s)" % (version, version), "=" * 78,
         "Dev folds 0-4 only. Locked folds were not read. Aggregates only; no per-speaker rows.", ""]
    if hashes:
        L += ["inputs: " + json.dumps(hashes, sort_keys=True), ""]
    L += ["config sha256 %s" % hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest(),
          "head: standardised %d-d embedding, class-weighted (prior 0.5) L2 logistic; penalty grid %s, chosen inside each training set by class-balanced log loss over its dev folds" % (X.shape[1], list(LAMBDAS)), ""]
    L += ["Speakers used (same rows as the core dev report: dev folds, exclusions and labels from the split files, cue-table status ok, embedding present):"]
    for (c, lab), g in df.groupby(["corpus", "label_name"]):
        L.append("  %-12s %s %5d" % (c, lab, len(g)))
    L += ["", "Cross-validation: 5 folds by speaker over the dev folds (head refitted per fold; no corpus terms)", "-" * 78]
    L.append(_block("all", y, cvp))
    for c, g in df.groupby("corpus"):
        L.append(_block(c, y[df.index.get_indexer(g.index)], cvp[df.index.get_indexer(g.index)]))
    L.append("  chosen penalty per outer fold: " + ", ".join("fold %s=%g" % (f, v) for f, v in sorted(cv_lams.items())))
    L += ["", "Reliability (CV, all speakers, %d equal-width bins of P(F))" % bins, "    %3s %6s %8s %8s" % ("bin", "n", "mean_p", "observed")]
    for r in mt.reliability(y, cvp, bins):
        L.append("    %3d %6d %8.3f %8.3f" % (r["bin"], r["n"], r["mean_p"], r["obs"]))
    L += ["", "Calibration after reweighting each corpus to 50/50 classes (weights per speaker; prior stays 0.5), CV predictions", "-" * 78]
    L.append(evaluate.weighted_block(df, cv, cfg, "all"))
    for c, g in df.groupby("corpus"):
        L.append(evaluate.weighted_block(g, cv.loc[g.index], cfg, c))
    L += ["", "Leave-one-corpus-out (head fitted on the other corpora)", "-" * 78]
    for c, g in df.groupby("corpus"):
        i = df.index.get_indexer(g.index)
        L.append(_block("held out " + c, y[i], lop[i]))
    L.append(_block("all, pooled", y, lop))
    L.append("  chosen penalty per held-out corpus: " + ", ".join("%s=%g" % (c, v) for c, v in sorted(lo_lams.items())))
    L += ["", "Group reports (CV predictions; 95%% speaker-bootstrap CIs, %d resamples)" % cfg["group_bootstrap"], "-" * 78]
    for col, title in evaluate.GROUPS:
        L += evaluate.group_table(df, cv, cfg, col, title, rng)
    L += ["", "Group reports, leave-one-corpus-out: label and corpus"]
    for col, title in evaluate.GROUPS[:2]:
        L += evaluate.group_table(df, loco, cfg, col, title, rng)
    L += ["", "Fit on all dev speakers", "-" * 78, "  penalty chosen %g; ||beta|| = %.3f" % (full_lam, np.linalg.norm(full["beta"]))]
    return "\n".join(L) + "\n"


def load_frame(version, paths, cfg):
    """(df, X, missing): features table of build_features joined to the embeddings, rows in load_embeddings order. Dev folds only."""
    rows, missing = data.load_embeddings(version, locked=False, paths=paths)
    df = features.build_features(rows, cfg)
    X = np.array([r["_embedding"] for r in rows], float)
    return df, X, missing


def input_hashes(paths, version):
    h = {}
    for c in ("librispeech", "vctk", "commonvoice"):
        h["cues/%s.%s" % (c, version)] = freeze.sha256_file(os.path.join(paths.cues, "%s.speakers.%s.jsonl" % (c, version)))
        h["embeddings/%s.%s" % (c, version)] = freeze.sha256_file(os.path.join(paths.embeddings, "%s.embeddings.%s.jsonl" % (c, version)))
    for fn in sorted(set(data.SPLIT_FILES.values())):
        h["splits/" + fn] = freeze.sha256_file(os.path.join(paths.splits, fn))
    return h


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("merge")
    m.add_argument("--out-dir", required=True)
    m.add_argument("--version", required=True)
    m.add_argument("files", nargs="+", help="shard JSONL files; a directory is searched for *.jsonl")
    d = sub.add_parser("dev")
    d.add_argument("--version", required=True)
    d.add_argument("--cues", help="folder of <corpus>.speakers.<version>.jsonl (default data/cues)")
    d.add_argument("--emb-dir", help="folder of <corpus>.embeddings.<version>.jsonl (default data/embeddings)")
    d.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "merge":
        files = []
        for f in a.files:
            files += sorted(glob.glob(os.path.join(f, "**", "*.jsonl"), recursive=True)) if os.path.isdir(f) else [f]
        for c, (n, dup) in merge_shards(files, a.out_dir, a.version).items():
            print("%s: %d speakers (%d shard lines merged into an existing speaker)" % (c, n, dup))
        return 0
    paths = data.Paths()
    if a.cues:
        paths.cues = a.cues
    if a.emb_dir:
        paths.embeddings = a.emb_dir
    with open(os.path.join(paths.m3, freeze.CONFIG_NAME)) as f:
        cfg = json.load(f)
    df, X, missing = load_frame(a.version, paths, cfg)
    print("speakers %d, without embedding %d" % (len(df), len(missing)), file=sys.stderr)
    text = dev_report(df, X, a.version, cfg, input_hashes(paths, a.version), log=lambda s: print(s, file=sys.stderr))
    if missing:
        text = text.replace("Speakers used", "Speakers without an embedding (left out): %d\nSpeakers used" % len(missing), 1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
