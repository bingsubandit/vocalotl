"""Paired speaker-bootstrap CI of SDC(variant) - SDC(fixed 5500, all vowels) on pooled real dev.  python3 m1v2_sdc_ci.py dev_real.pkl (output of run_m1v2_real.py)"""

import pickle, numpy as np

o = pickle.load(open(__import__("sys").argv[1], "rb"))


def sdc(z):
    return (
        np.exp(1.96 * np.sqrt(2) * np.std([x["sA"] - x["sB"] for x in z], ddof=1) / 2)
        - 1
    ) * 100


base = o[("all", "fixed5500")]
rng = np.random.default_rng(5)
idx = [rng.integers(0, len(base), len(base)) for _ in range(1000)]
b0 = [sdc([base[i] for i in ii]) for ii in idx]
for cfg in [
    ("all", "m0avg"),
    ("all", "m0fit"),
    ("drop", "m0avg"),
    ("drop", "m0fit"),
    ("f3", "m0avg"),
    ("f3", "m0fit"),
    ("wt", "m0avg"),
    ("wt", "m0fit"),
]:
    r = o[cfg]
    d = [sdc([r[i] for i in ii]) - b for ii, b in zip(idx, b0)]
    print(
        cfg,
        "dSDC %.2f [%.2f,%.2f] pp"
        % (sdc(r) - sdc(base), *np.percentile(d, [2.5, 97.5])),
    )
