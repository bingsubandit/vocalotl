"""M3b dev report: metrics of every candidate from the readings CSV of `crates/dsp/examples/m3b.rs`.
   python3 -I m3b_report.py syn READINGS.csv TRUTH.json [--arm clean|stress]
   python3 -I m3b_report.py real READINGS.csv DEV_LIST.json [--drop-ids IDS.json]   (--drop-ids: JSON list of speaker ids left out, e.g. the hum-flagged speakers of the secondary analysis)
   python3 -I m3b_report.py select SYN_READINGS.csv TRUTH.json REAL_READINGS.csv DEV_LIST.json      (selection rule of docs/plan.md, M3b)
Candidates (CSV columns): m0 = m0avg (baseline), hs = HSTW, fuse = BLUE fusion of m0 and hs, m0w / hsw / fusew = the same with token weights, mf = multi-frame DAP.
Synthetic: slope of log s_hat on log s_true, RMSE, F0 slope (mean over speakers of the slope on log F0 centre across bands), within-band ICC of the two token halves,
SDC (1.96 sqrt2 SEM, SEM = sd(A-B)/2, as exp-1).  Real: pooled within-corpus-and-sex ICC of halves A, B; SDC; cross-session SDC (two chapters, 1.96 sd(S1-S2));
WORLD warp slope (regression of the shift of log s on ln alpha; ideal 1) and F0-scaling shift.  Paired speaker bootstrap (2000 draws) for differences to m0."""

import json, sys
import numpy as np
import pandas as pd

CANDS = ["m0", "hs", "fuse", "m0w", "hsw", "fusew", "mf"]
import os

NB = int(os.environ.get("M3B_NB", "2000"))


def ols(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    xc = x - x.mean()
    return (
        float((xc * (y - y.mean())).sum() / (xc**2).sum())
        if (xc**2).sum() > 0
        else np.nan
    )


def icc21(a, b):
    x = np.column_stack([a, b])
    n, k = x.shape
    gm = x.mean()
    msr = k * ((x.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((x.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((x - x.mean(1, keepdims=True) - x.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    return float((msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n))


def sdc_halves(a, b):
    sem = np.std(np.asarray(a) - np.asarray(b), ddof=1) / 2
    return float(np.expm1(1.96 * np.sqrt(2) * sem))


def syn_tables(df, truth, arm):
    d = df[df.arm == arm]
    full, A, B = (d[d.kind == k].set_index("unit") for k in ("full", "A", "B"))
    full = full.assign(truth=full.id.map(truth))
    if arm == "stress":  # stress readings are scored on the same speakers' truth
        pass
    return full, A, B


def syn_metrics(full, A, B, c, idx=None):
    f = full if idx is None else full.loc[idx]
    e = f[c] - f.truth
    out = dict(
        n=int(f[c].notna().sum()),
        slope=ols(f.truth, f[c]),
        rmse=float(np.sqrt((e**2).mean())),
        bias=float(e.mean()),
    )
    sl = [ols(np.log(g.f0c), g[c]) for _, g in f.groupby("id") if len(g) >= 3]
    out["f0slope"] = float(np.nanmean(sl))
    a, b = A.loc[f.index, c], B.loc[f.index, c]
    iccs = [
        icc21(a[g.index], b[g.index])
        for _, g in f.groupby("band")
        if len(g) > 2 and a[g.index].notna().all() and b[g.index].notna().all()
    ]
    out["icc"] = float(np.mean(iccs)) if iccs else np.nan
    out["sdc"] = (
        sdc_halves(a.dropna(), b[a.dropna().index]) if a.notna().sum() > 3 else np.nan
    )
    out["sdc_over_slope"] = out["sdc"] / out["slope"] if out["slope"] > 0 else np.nan
    return out


def boot_syn(full, A, B, base, c, key):
    rng = np.random.default_rng(0)
    spk = full.id.unique()
    byspk = {s: full.index[full.id == s] for s in spk}
    ds = []
    for _ in range(NB):
        pick = rng.choice(spk, len(spk))
        idx = np.concatenate([byspk[s] for s in pick])
        f = full.loc[idx]
        ds.append(
            np.sqrt(((f[c] - f.truth) ** 2).mean())
            - np.sqrt(((f[base] - f.truth) ** 2).mean())
        )
    return float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))


def report_syn(df, truth, arm):
    full, A, B = syn_tables(df, truth, arm)
    print(f"== synthetic dev, 5-fold CV by speaker, arm {arm}: {len(full)} readings")
    for c in CANDS:
        if c not in full or full[c].isna().all():
            continue
        m = syn_metrics(full, A, B, c)
        print(
            f"{c:7s} slope {m['slope']:.3f} rmse {m['rmse']:.4f} bias {m['bias']:+.4f} f0slope {m['f0slope']:+.3f} icc {m['icc']:.3f} sdc {100*m['sdc']:.2f}% sdc/slope {100*m['sdc_over_slope']:.2f}% n {m['n']}"
        )
    print("-- RMSE by F0 band centre (rows) per candidate")
    full = full.assign(bnd=pd.cut(full.f0c, [0, 150, 200, 250, 300, 400]))
    print(
        full.groupby("bnd", observed=True)
        .apply(
            lambda g: pd.Series(
                {
                    c: float(np.sqrt(((g[c] - g.truth) ** 2).mean()))
                    for c in CANDS
                    if c in g and g[c].notna().any()
                }
            ),
            include_groups=False,
        )
        .round(4)
        .to_string()
    )
    v = df[(df.arm == arm) & (df.kind == "vowel")]
    if len(v):
        v = v.assign(truth=v.id.map(truth))
        print("-- per-vowel RMSE (single-vowel readings)")
        print(
            v.groupby("vowel")
            .apply(
                lambda g: pd.Series(
                    {
                        c: float(np.sqrt(((g[c] - g.truth) ** 2).mean()))
                        for c in ("m0", "hs")
                        if g[c].notna().any()
                    }
                ),
                include_groups=False,
            )
            .round(4)
            .to_string()
        )
    print("-- RMSE difference to m0 (paired speaker bootstrap 95%)")
    for c in CANDS[1:]:
        if c in full and full[c].notna().all():
            print(f"{c:7s} {boot_syn(full, A, B, 'm0', c, 0)}")


def real_prep(df, lst):
    sex = lst["sex"]
    f = df[df.kind == "full"].copy()
    f["corp"] = np.where(f.id.isin(lst["vctk"]), "vctk", "libri")
    f["sex"] = f.id.map(sex)
    return f


def real_metrics(df, lst, c, spk=None):
    f = real_prep(df, lst)
    A = df[df.kind == "A"].set_index("id")[c]
    B = df[df.kind == "B"].set_index("id")[c]
    ids = [
        i
        for i in f.id
        if i in A.index and i in B.index and np.isfinite(A[i]) and np.isfinite(B[i])
    ]
    if spk is not None:
        ids = [i for i in spk if i in set(ids)]
    meta = f.set_index("id").loc[ids]
    a, b = A.loc[ids].values, B.loc[ids].values
    iccs, ws = [], []
    for (co, sx), g in meta.groupby(["corp", "sex"]):
        k = [ids.index(i) for i in g.index]
        if len(k) > 3:
            iccs.append(icc21(a[k], b[k]))
            ws.append(len(k))
    return dict(
        icc=float(np.average(iccs, weights=ws)), sdc=sdc_halves(a, b), n=len(ids)
    )


def sess_sdc(df, c):
    s1 = df[df.kind == "S1"].set_index("id")[c]
    s2 = df[df.kind == "S2"].set_index("id")[c]
    i = s1.index.intersection(s2.index)
    d = (s1[i] - s2[i]).dropna()
    return float(np.expm1(1.96 * d.std(ddof=1))), len(d)


def world(df, c):
    full = df[df.kind == "full"].set_index("id")[c]
    v = df[df.kind == "var"].copy()
    v["variant"] = v["variant"].fillna("").astype(str)  # test sets have no WORLD copies
    v["orig"] = v.id.map(full)
    v["shift"] = v[c] - v.orig
    out = {}
    w = v[v.variant.str.startswith("warp")].copy()
    w["lna"] = np.log(w.variant.str[4:].astype(float))
    out["warp_slope"] = ols(w.lna, w["shift"]) if len(w) else np.nan
    for a, g in w.groupby("variant"):
        out[a] = float(np.exp(g["shift"].mean()))
    for a, g in v[v.variant.str.startswith("f0x")].groupby("variant"):
        out[a] = float(np.exp(g["shift"].mean()))
    return out


def report_real(df, lst):
    f = df[df.kind == "full"]
    print(
        f"== real dev, 5-fold CV by speaker: {f.id.nunique()} speakers with a full reading"
    )
    base = None
    ids = f.id.unique()
    rng = np.random.default_rng(1)
    for c in CANDS:
        if c not in df or df[df.kind == "full"][c].isna().all():
            continue
        m = real_metrics(df, lst, c)
        ss, ns = sess_sdc(df, c)
        wd = world(df, c)
        print(
            f"{c:7s} icc {m['icc']:.3f} sdc {100*m['sdc']:.2f}% | cross-session sdc {100*ss:.2f}% (n {ns}) | warp slope {wd['warp_slope']:.3f} "
            + " ".join(f"{k} {v:.3f}" for k, v in wd.items() if k != "warp_slope")
        )
    print("-- paired speaker bootstrap of the difference to m0 (ICC, SDC in points)")
    for c in CANDS[1:]:
        if c not in df or df[df.kind == "full"][c].isna().all():
            continue
        di, ds = [], []
        for _ in range(NB // 4 if NB else 0):
            pick = list(rng.choice(ids, len(ids)))
            # duplicates must stay distinct speakers: rename by index
            sub = []
            for j, s in enumerate(pick):
                g = df[df.id == s].copy()
                g["id"] = f"{s}#{j}"
                sub.append(g)
            sub = pd.concat(sub)
            l2 = dict(lst)
            l2["sex"] = {f"{s}#{j}": lst["sex"].get(s) for j, s in enumerate(pick)}
            l2["vctk"] = [
                f"{s}#{j}" for j, s in enumerate(pick) if s in set(lst["vctk"])
            ]
            a, b = real_metrics(sub, l2, c), real_metrics(sub, l2, "m0")
            di.append(a["icc"] - b["icc"])
            ds.append(100 * (a["sdc"] - b["sdc"]))
        if di:
            print(
                f"{c:7s} dICC [{np.percentile(di,2.5):+.3f},{np.percentile(di,97.5):+.3f}] dSDC [{np.percentile(ds,2.5):+.2f},{np.percentile(ds,97.5):+.2f}]"
            )
    return


WARP_MARGIN = 0.03


def warp_noninferior(lower_bound):
    """Amended criterion (iii) (amendment 1 of PREREGISTRATION_v3.md): the lower bound of (method minus m0avg) warp slope is at least -0.03."""
    return bool(lower_bound >= -WARP_MARGIN)


def load_exclusions(path=None):
    """Speaker ids excluded by data validation (data/validation/exclusions.json, keys corpus/id), without the corpus prefix."""
    import os

    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "../data/validation/exclusions.json"
    )
    if not os.path.exists(path):
        return set()
    return {k.split("/", 1)[1] for k in json.load(open(path))["speakers"]}


def drop_ids(df, ids):
    """Rows of the listed speakers (ids as strings) are dropped; used for the hum secondary analysis (Amendment 3)."""
    return df[~df.id.astype(str).isin({str(i) for i in ids})]


def drop_excluded(df, excl):
    """Rows of excluded speakers (and their WORLD copies, whose id is the original speaker) are dropped."""
    return df[~df.id.astype(str).isin(excl)]


def warp_diff_lower(real, c, ids, nb, seed=3):
    """Paired speaker bootstrap of the warp slope of c minus that of m0: the 2.5% quantile."""
    rng = np.random.default_rng(seed)
    d = []
    for _ in range(nb):
        pick = rng.choice(ids, len(ids))
        parts = []
        for j, s in enumerate(pick):
            g = real[real.id == s].copy()
            g["id"] = f"{s}#{j}"
            parts.append(g)
        sub = pd.concat(parts)
        d.append(world(sub, c)["warp_slope"] - world(sub, "m0")["warp_slope"])
    return float(np.nanpercentile(d, 2.5))


def select(syn, truth, real, lst):
    full, A, B = syn_tables(syn, truth, "clean")
    res = {}
    rng = np.random.default_rng(2)
    ids = real[real.kind == "full"].id.unique()
    for c in CANDS[1:] + ["m0"]:
        if (
            c not in full
            or full[c].isna().any()
            or real[real.kind == "full"][c].isna().all()
        ):
            continue
        sm = syn_metrics(full, A, B, c)
        rm = real_metrics(real, lst, c)
        wd = world(real, c)
        di, ds = [], []
        for _ in range(min(500, NB)):
            pick = list(rng.choice(ids, len(ids)))
            sub = []
            for j, s in enumerate(pick):
                g = real[real.id == s].copy()
                g["id"] = f"{s}#{j}"
                sub.append(g)
            sub = pd.concat(sub)
            l2 = dict(lst)
            l2["sex"] = {f"{s}#{j}": lst["sex"].get(s) for j, s in enumerate(pick)}
            l2["vctk"] = [
                f"{s}#{j}" for j, s in enumerate(pick) if s in set(lst["vctk"])
            ]
            a, b = real_metrics(sub, l2, c), real_metrics(sub, l2, "m0")
            di.append(a["icc"] - b["icc"])
            ds.append(100 * (a["sdc"] - b["sdc"]))
        lo, hi = boot_syn(full, A, B, "m0", c, 0) if c != "m0" else (0.0, 0.0)
        q = dict(
            icc_ok=bool(np.percentile(di, 97.5) >= 0),
            dsdc_hi=float(np.percentile(ds, 97.5)),
            warp=wd["warp_slope"],
            rmse_hi=hi,
            slope=sm["slope"],
            sdc=100 * rm["sdc"],
            rmse=sm["rmse"],
        )
        q["sdc_ok"] = q["dsdc_hi"] <= 0.5
        q["warp_lo"] = (
            0.0
            if c == "m0"
            else warp_diff_lower(real, c, ids, min(300, NB) if NB else 0)
            if NB
            else float("nan")
        )
        q["warp_ok"] = True if c == "m0" else warp_noninferior(q["warp_lo"])
        q["rmse_ok"] = q["rmse_hi"] <= 0.005
        q["qualifies"] = q["icc_ok"] and q["sdc_ok"] and q["warp_ok"] and q["rmse_ok"]
        q["sdc_over_slope"] = q["sdc"] / q["slope"] if q["slope"] > 0 else np.nan
        res[c] = q
    t = pd.DataFrame(res).T
    print(t.to_string())
    print("qualifiers:", [c for c in res if res[c]["qualifies"] and c != "m0"])
    qs = {c: res[c]["sdc_over_slope"] for c in res if res[c]["qualifies"] and c != "m0"}
    print(
        "choice (lowest SDC/slope among qualifiers):",
        min(qs, key=qs.get) if qs else "none; baseline m0avg stays",
    )
    return res


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "syn":
        df = pd.read_csv(sys.argv[2])
        truth = json.load(open(sys.argv[3]))
        arm = sys.argv[sys.argv.index("--arm") + 1] if "--arm" in sys.argv else "clean"
        report_syn(df, truth, arm)
    elif mode == "real":
        df = drop_excluded(pd.read_csv(sys.argv[2], dtype={"id": str}), load_exclusions())  # ids are strings in the lists (LibriSpeech ids look numeric)
        if "--drop-ids" in sys.argv:  # e.g. the hum-flagged speakers (secondary analysis)
            df = drop_ids(df, json.load(open(sys.argv[sys.argv.index("--drop-ids") + 1])))
        report_real(df, json.load(open(sys.argv[3])))
    else:
        select(
            pd.read_csv(sys.argv[2]),
            json.load(open(sys.argv[3])),
            pd.read_csv(sys.argv[4]),
            json.load(open(sys.argv[5])),
        )
