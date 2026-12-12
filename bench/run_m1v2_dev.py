"""M1 v2, stage 1: synthetic DEV comparison of close-vowel treatments x ceiling rules, 5-fold CV by speaker (norms and the
weight model are fitted on the training folds only; held-out folds are scored).  Then the final fit on all dev speakers.
python3 run_m1v2_dev.py SHARD_DIR [SHARD_DIR ...] OUT.pkl"""

import sys, time, pickle, zlib
import numpy as np
from multiprocessing import Pool
import m1v2 as X, m1v2_data as D, m1v2_truth as T, synth_data as S

VARIANTS = ["all", "drop", "wt", "f3"]
METH = ["fixed5500", "m0fit", "escudero", "m0avg"]
CONFIGS = [(v, m) for v in VARIANTS for m in METH] + [("all", "fixed5000")]
NV = len(S.VOWELS)
BOOT = 100
G = {}


def build(dirs):
    recs = D.load_synth(dirs, "dev")
    rows = []
    for r in recs:
        refs = T.s_ref(r)
        L = r["spec"]["length_cm"]
        for d in D.synth_units(r):
            rows.append(
                dict(
                    spk=r["spec"]["id"],
                    bin=r["spec"]["bin"],
                    band=d["band"],
                    f0=d["f0"],
                    unit=d["unit"],
                    median=refs["median"],
                    huber=refs["huber"],
                    mean=refs["mean"],
                    logL=float(np.log(L)),
                )
            )
    return rows


def run_task(a):
    fold, variant = a
    rows, folds = G["rows"], G["folds"]
    tr = [r for r, f in zip(rows, folds) if f != fold] if fold >= 0 else rows
    te = [r for r, f in zip(rows, folds) if f == fold] if fold >= 0 else []
    spk_tr = [r["spk"] for r in tr]
    for r in rows:
        X.set_weights(r["unit"], "all")
    mu0 = X.fit_norms([r["unit"] for r in tr], X.METHODS["fixed5000"], NV, spk_tr)
    wm = X.WeightModel().fit([r["unit"] for r in tr], mu0) if variant == "wt" else None
    for r in rows:
        X.set_weights(r["unit"], variant, wm, mu0)
    out = {}
    for m in METH + (["fixed5000"] if variant == "all" else []):
        est = X.METHODS[m]
        mu = X.fit_norms([r["unit"] for r in tr], est, NV, spk_tr)
        res = []
        for r in te:
            u = r["unit"]
            ia, ib = np.where(u.half == 0)[0], np.where(u.half == 1)[0]
            s, ci = est(u, mu)
            sa = est(u.subset(ia), mu)[0]
            sb = est(u.subset(ib), mu)[0]
            lo, hi = X.token_bootstrap_ci(
                u,
                lambda x: est(x, mu)[0],
                draws=BOOT,
                seed=zlib.crc32(f"{r['spk']}{r['band']}".encode()) % 10**6,
            )
            res.append(
                dict(
                    spk=r["spk"],
                    bin=r["bin"],
                    band=r["band"],
                    f0=r["f0"],
                    logs=s,
                    logsA=sa,
                    logsB=sb,
                    lo=lo,
                    hi=hi,
                    ceil=float(X.CEIL[ci]),
                    neff=(
                        float(1 / (X.m0avg_weights(u, mu) ** 2).sum())
                        if m == "m0avg"
                        else np.nan
                    ),
                )
            )
        out[(variant, m)] = dict(rows=res, mu=mu)
    ref_means = {
        k: float(np.mean([r[k] for r in tr]))
        for k in ("median", "huber", "mean", "logL")
    }
    extra = dict(wm=wm, mu0=mu0) if fold < 0 else {}
    return fold, variant, out, ref_means, extra


if __name__ == "__main__":
    dirs, outp = sys.argv[1:-1], sys.argv[-1]
    t0 = time.time()
    rows = build(dirs)
    # length reference: coefficient of Huber s_true on log L (dev truth only)
    spk_first = {}
    for r in rows:
        spk_first.setdefault(r["spk"], r)
    hl = np.array([[r["huber"], r["logL"]] for r in spk_first.values()])
    a = float(np.polyfit(hl[:, 1], hl[:, 0], 1)[0])
    print(
        len(rows),
        "units;",
        len(spk_first),
        "speakers; Huber s_true on log L slope",
        round(a, 3),
        f"{time.time()-t0:.0f}s",
        flush=True,
    )
    bins = sorted({r["bin"] for r in rows})
    fold_of = {}
    for b in bins:
        sp = sorted({r["spk"] for r in rows if r["bin"] == b})
        for i, s in enumerate(sp):
            fold_of[s] = i % 5
    G["rows"] = rows
    G["folds"] = [fold_of[r["spk"]] for r in rows]
    tasks = [(f, v) for f in range(5) for v in VARIANTS] + [(-1, v) for v in VARIANTS]
    with Pool(4) as p:
        res = p.map(run_task, tasks, chunksize=1)
    print("tasks done", f"{time.time()-t0:.0f}s", flush=True)
    pickle.dump(dict(res=res, a_length=a, configs=CONFIGS), open(outp, "wb"))
