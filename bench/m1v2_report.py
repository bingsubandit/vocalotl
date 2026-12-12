"""Tables from the CV output of run_m1v2_dev.py: slope / RMSE / coverage per config and reference (speaker-bootstrap CIs on slope and RMSE)."""

import sys, pickle
import numpy as np
import metrics as MT

REFS = ["median", "huber", "logL"]


def collect(res, rows_meta, a_len):
    """-> {config: {ref: u-dict for MT.table}}"""
    out = {}
    for fold, variant, o, rm, ex in res:
        if fold < 0:
            continue
        for cfg, d in o.items():
            for r in d["rows"]:
                meta = rows_meta[(r["spk"], r["band"])]
                for ref in REFS:
                    if ref == "logL":
                        lt = a_len * (meta["logL"] - rm["logL"])
                    else:
                        lt = meta[ref] - rm[ref]
                    out.setdefault(cfg, {}).setdefault(ref, []).append(
                        {**r, "logtrue": lt}
                    )
    res2 = {}
    for cfg, byref in out.items():
        res2[cfg] = {
            ref: {
                k: np.array([x[k] for x in rows])
                for k in (
                    "spk",
                    "bin",
                    "band",
                    "f0",
                    "logs",
                    "logsA",
                    "logsB",
                    "lo",
                    "hi",
                    "logtrue",
                )
            }
            for ref, rows in byref.items()
        }
    return res2


def summarise(coll, draws=300):
    tab = {}
    for cfg, byref in coll.items():
        for ref, u in byref.items():
            pt = MT.table(u)
            bs = MT.bootstrap(u, draws=draws) if ref == "median" else None
            tab[(cfg, ref)] = dict(pt=pt, bs=bs)
    return tab
