"""Consistency checks on real voices (as in spikes/formants-real) and the WORLD checks, with speaker-bootstrap CIs (2000 draws)."""
import numpy as np
import metrics as MT

WARPS = {"warp0.90": 0.90, "warp0.95": 0.95, "warp1.05": 1.05, "warp1.10": 1.10}
F0X = {"f0x0.70": 0.70, "f0x1.40": 1.40}


def _ci(fn, n, draws=2000, seed=0):
    rng = np.random.default_rng(seed)
    v = [fn(rng.integers(0, n, n)) for _ in range(draws)]
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]


def _stat(rows, ii):
    r = [rows[i] for i in ii]
    s = np.array([x["s"] for x in r]); sa = np.array([x["sA"] for x in r]); sb = np.array([x["sB"] for x in r])
    sex = np.array([x["sex"] for x in r])
    out = {}
    out["icc_all"] = MT.icc21(sa, sb)
    ra, rb = sa.copy(), sb.copy()
    for g in "FM":
        m = sex == g
        if m.sum() > 1:
            mu_ = np.concatenate([sa[m], sb[m]]).mean(); ra[m] -= mu_; rb[m] -= mu_
    out["icc_within_sex"] = MT.icc21(ra, rb)
    out["median_abs_ratio_pct"] = float(np.median(np.abs(np.exp(sa - sb) - 1)) * 100)
    sl = []
    for x in r:
        f0 = np.log([t[0] for t in x["terc"]]); ls = np.array([t[1] for t in x["terc"]])
        sl.append(MT._ols(f0, ls))
    out["f0slope"] = float(np.nanmean(sl))
    f = sex == "F"; m = sex == "M"
    out["ratio_MF"] = float(np.exp(s[m]).mean() / np.exp(s[f]).mean()) if f.any() and m.any() else np.nan
    w = [x for x in r if "world" in x]
    for k, a in {**WARPS, **F0X}.items():
        d = np.array([x["world"][k] - x["world_base"] for x in w if k in x["world"]])
        if len(d):
            out[f"{k}_ratio"] = float(np.exp(d.mean()))  # warp: expect alpha; f0x: expect 1
            out[f"{k}_slope_vs_alpha"] = float(d.mean() / np.log(a)) if k in WARPS else float(d.mean() / np.log(a))
    return out


def summarise(rr, meta):
    res = {}
    for name, rows in rr.items():
        for r in rows: r["sex"] = meta[r["corp"]][r["key"][1]]["gender"]
        for corp in ("vctk", "libri"):
            sub = [r for r in rows if r["corp"] == corp]
            pt = _stat(sub, np.arange(len(sub)))
            keys = list(pt)
            reps = [_stat(sub, np.random.default_rng(i).integers(0, len(sub), len(sub))) for i in range(2000)]
            res.setdefault(name, {})[corp] = {k: [pt[k]] + [float(np.nanpercentile([x[k] for x in reps], q)) for q in (2.5, 97.5)] for k in keys}
            res[name][corp]["n_speakers"] = len(sub)
    return res
