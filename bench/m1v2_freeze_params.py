"""Freezes every dev-fitted parameter of M1 v2 into m1v2_frozen_params.json (dev data only): synthetic norms per config (all 60 dev speakers),
the weight model, dev centring means and length coefficient, interval-inflation factors (smallest k with 95% dev CV coverage, median reference),
real-voice norms per config (fitted on the M0 spike speakers).   python3 m1v2_freeze_params.py dev_syn.pkl real_dev.pkl OUT.json SHARD_DIRS..."""

import sys, json, pickle
import numpy as np
import m1v2 as X, m1v2_data as D, real_data as R
import run_m1v2_dev as RD
import run_m1v2_real as RR
import m1v2_report as RP

syn, dev_pkl, outp, dirs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
d = pickle.load(open(syn, "rb"))
rows = RD.build(dirs)
meta = {(r["spk"], r["band"]): r for r in rows}
coll = RP.collect(d["res"], meta, d["a_length"])


def inflate(u):
    s, lo, hi, t = u["logs"], u["lo"], u["hi"], u["logtrue"]
    for k in np.arange(1.0, 6.01, 0.05):
        if np.mean((s - k * (s - lo) <= t) & (t <= s + k * (hi - s))) >= 0.95:
            return float(k)
    return float("nan")


out = dict(
    a_length=d["a_length"],
    configs=[],
    infl={},
    mu_syn={},
    mu_real={},
    cov_before={},
    cov_after={},
)
fin = {v: (o, rm, ex) for f, v, o, rm, ex in d["res"] if f < 0}
wm = fin["wt"][2]["wm"]
out["ref_means"] = fin["all"][1]
out["mu0_syn"] = fin["wt"][2]["mu0"].tolist()
out["wm"] = {
    k: [np.asarray(x).tolist() for x in getattr(wm, k)]
    for k in ("beta", "mu", "sd", "lo", "hi", "norm")
}
for cfg in d["configs"]:
    key = "|".join(cfg)
    out["configs"].append(key)
    out["mu_syn"][key] = fin[cfg[0]][0][cfg]["mu"].tolist()
    u = coll[cfg]["median"]
    k = inflate(u)
    out["infl"][key] = k
    s, lo, hi, t = u["logs"], u["lo"], u["hi"], u["logtrue"]
    out["cov_before"][key] = float(np.mean((lo <= t) & (t <= hi)))
    out["cov_after"][key] = (
        float(np.mean((s - k * (s - lo) <= t) & (t <= s + k * (hi - s))))
        if np.isfinite(k)
        else float("nan")
    )
# real norms on the spike speakers
G = RR.G
G["dev"], meta1 = D.real_speakers(dev_pkl)
keys = sorted(G["dev"])
spk = [k[1] for k in keys]
for u in G["dev"].values():
    X.set_weights(u, "all")
mu0 = X.fit_norms([G["dev"][k] for k in keys], X.METHODS["fixed5000"], len(R.ARPA), spk)
out["mu0_real"] = mu0.tolist()
for v in RD.VARIANTS:
    for u in G["dev"].values():
        X.set_weights(u, v, wm, mu0)
    for m in RD.METH + ["fixed5000"]:
        if (v, m) not in [tuple(c) for c in d["configs"]]:
            continue
        out["mu_real"]["|".join((v, m))] = X.fit_norms(
            [G["dev"][k] for k in keys], X.METHODS[m], len(R.ARPA), spk
        ).tolist()
json.dump(out, open(outp, "w"))
print(
    {
        k: (
            round(out["infl"][k], 2),
            round(out["cov_before"][k], 2),
            round(out["cov_after"][k], 2),
        )
        for k in out["configs"]
    }
)
