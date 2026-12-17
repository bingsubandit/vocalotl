"""Generate the parity fixture for the app's TypeScript scorer (app/src/lib/m3.test.ts): synthetic cue vectors scored by the frozen
core model in Python (model.Model.predict, a corpus the model has not seen). Synthetic only; no repository table is read.

Run: python3 -I bench/m3/gen_parity_fixture.py     (writes app/src/lib/m3_parity.fixture.json; deterministic, seed below)
Cases: vectors drawn from each class and from a wide Gaussian (atypical ones), with random missing patterns including
cues missing (pairs, singles), F0 missing, only the minimum of cues, and the all-cues case. Expected values: p_true, log likelihood ratio,
typicality of each class, the less-certain flag, and the leave-one-out contribution of every observed cue.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from m3 import model  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "app", "src", "lib", "m3_parity.fixture.json")
SEED = 20261217
N = 240


def main():
    cfg = json.load(open(os.path.join(HERE, "config.json")))
    mdl = model.Model.from_dict(cfg, json.load(open(os.path.join(HERE, "frozen_params.json"))))
    fit = mdl.fit
    cues = fit.cues
    d = len(cues)
    rng = np.random.default_rng(SEED)
    X = np.zeros((N, d))
    for i in range(N):
        k = i % 3
        if k < 2:
            z = rng.multivariate_normal(fit.mu[k], fit.sigma[k])
            if i % 7 == 0:
                z = fit.mu[k] + 2.5 * (z - fit.mu[k])  # atypical for its class
        else:
            z = rng.multivariate_normal(0.5 * (fit.mu[0] + fit.mu[1]), 6 * fit.sigma[0])  # wide: often atypical for both
        X[i] = z * fit.scale + fit.center
    vq = [cues.index("f2n"), cues.index("vdisp")]  # two cues dropped together (the former voice-quality slot)
    f0 = [cues.index(c) for c in ("f0_med", "f0_p90", "f0_sd")]
    mask = np.zeros((N, d), bool)
    for i in range(N):
        p = i % 8
        if p == 1:
            mask[i, vq] = True
        elif p == 2:
            mask[i, vq[rng.integers(2)]] = True
        elif p == 3:
            mask[i, f0] = True
        elif p == 4:
            mask[i, vq + f0] = True
        elif p == 5:  # keep only 3 random cues
            keep = rng.choice(d, 3, replace=False)
            mask[i] = ~np.isin(np.arange(d), keep)
        elif p == 6:
            mask[i] = rng.random(d) < 0.3
        # p in (0, 7): all cues present
    X[mask] = np.nan
    v = 10 ** rng.uniform(-4, -2, N)  # variance of ln s (the model's own range is about 1e-4 to 1e-2)
    df = pd.DataFrame(X, columns=cues)
    df["v_ln_s"] = v
    df["corpus"] = "newdevice"
    ok = df.notna()[cues].sum(axis=1) >= 1
    assert ok.all()
    pr = mdl.predict(df, intervals=False)
    llr = (pr["ll_F"] - pr["ll_M"]).to_numpy()
    contrib = [dict() for _ in range(N)]
    for c in cues:
        d2 = df.copy()
        d2[c] = np.nan
        p2 = mdl.predict(d2, intervals=False)
        diff = llr - (p2["ll_F"] - p2["ll_M"]).to_numpy()
        for i in range(N):
            if not math.isnan(df.loc[i, c]):
                contrib[i][c] = float(diff[i])
    cases = []
    for i in range(N):
        cases.append(
            dict(
                values={c: (None if math.isnan(X[i, j]) else float(X[i, j])) for j, c in enumerate(cues)},
                v_ln_s=float(v[i]),
                p_true=float(pr["p_true"].iloc[i]),
                llr=float(llr[i]),
                typ_F=float(pr["typ_F"].iloc[i]),
                typ_M=float(pr["typ_M"].iloc[i]),
                less_certain=bool(pr["less_certain"].iloc[i]),
                contributions=contrib[i],
            )
        )
    out = dict(seed=SEED, params_sha256=json.load(open(os.path.join(HERE, "FROZEN.json")))["params_sha256"], cues=cues, cases=cases)
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("wrote", os.path.abspath(OUT), len(cases), "cases;", "less_certain:", int(pr["less_certain"].sum()),
          "p_true in (0.01,0.99):", int(((pr["p_true"] > 0.01) & (pr["p_true"] < 0.99)).sum()))


if __name__ == "__main__":
    main()
