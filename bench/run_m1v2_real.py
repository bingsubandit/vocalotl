"""M1 v2, stage 1b: real-voice consistency of the variants on the real DEV speakers (M0 spike speakers + the M1 real test list, all dev now).
Norms per config are fitted on the spike speakers only; the weight model comes from the synthetic dev fit (fold -1 of run_m1v2_dev.py).
python3 run_m1v2_real.py dev_syn.pkl real_dev.pkl real_m1.pkl OUT.pkl"""

import sys, time, pickle, zlib
import numpy as np
from multiprocessing import Pool
import m1v2 as X, m1v2_data as D, real_data as R
from run_m1v2_dev import VARIANTS, METH, CONFIGS

G = {}


def halves(u, key):
    utts = sorted(set(u.utt))
    rng = np.random.default_rng(zlib.crc32("".join(map(str, key)).encode()))
    A = {utts[i] for i in rng.permutation(len(utts))[: len(utts) // 2]}
    m = np.array([x in A for x in u.utt])
    return np.where(m)[0], np.where(~m)[0]


def task(variant):
    spk_dev = {k: u for k, u in G["dev"].items()}
    keys_d = sorted(spk_dev)
    for u in list(G["dev"].values()) + list(G["m1"].values()):
        X.set_weights(u, "all")
    mu0 = X.fit_norms(
        [spk_dev[k] for k in keys_d],
        X.METHODS["fixed5000"],
        len(R.ARPA),
        [k[1] for k in keys_d],
    )
    for u in list(G["dev"].values()) + list(G["m1"].values()):
        X.set_weights(u, variant, G["wm"], mu0)
    out = {}
    for m in METH + (["fixed5000"] if variant == "all" else []):
        est = X.METHODS[m]
        mu = X.fit_norms(
            [spk_dev[k] for k in keys_d], est, len(R.ARPA), [k[1] for k in keys_d]
        )
        rows = []
        for grp in ("dev", "m1"):
            for k, u in sorted(G[grp].items()):
                ia, ib = halves(u, k)
                s, ci = est(u, mu)
                ra, rb = est(u.subset(ia), mu), est(u.subset(ib), mu)
                rows.append(
                    dict(
                        group=grp,
                        corp=k[0],
                        spk=k[1],
                        sex=G["meta"][k[0]][k[1]]["gender"],
                        s=s,
                        sA=ra[0],
                        sB=rb[0],
                        ceil=float(X.CEIL[ci]),
                        neff=(
                            float(1 / (X.m0avg_weights(u, mu) ** 2).sum())
                            if m == "m0avg"
                            else np.nan
                        ),
                        ceilA=float(X.CEIL[ra[1]]),
                        ceilB=float(X.CEIL[rb[1]]),
                        ntok=u.ntok,
                    )
                )
        out[(variant, m)] = rows
    return out


if __name__ == "__main__":
    syn, dev_pkl, m1_pkl, outp = sys.argv[1:5]
    t0 = time.time()
    d = pickle.load(open(syn, "rb"))
    wm = [e["wm"] for f, v, o, rm, e in d["res"] if f < 0 and v == "wt"][0]
    G["wm"] = wm
    G["dev"], meta1 = D.real_speakers(dev_pkl)
    G["m1"], meta2 = D.real_speakers(m1_pkl)
    G["meta"] = {c: {**meta1[c], **meta2[c]} for c in meta1}
    print(len(G["dev"]), len(G["m1"]), "speakers", f"{time.time()-t0:.0f}s", flush=True)
    with Pool(4) as p:
        res = p.map(task, VARIANTS)
    out = {}
    for o in res:
        out.update(o)
    pickle.dump(out, open(outp, "wb"))
    print("done", f"{time.time()-t0:.0f}s")
