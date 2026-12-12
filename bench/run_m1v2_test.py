"""M1 v2 stage 2: score ONCE on the fresh v2 test sets (synthetic seed 7129009, real list v2), with the parameters frozen in
m1v2_frozen_params.json.  Needs PREREGISTRATION_v2.md committed first.
python3 run_m1v2_test.py m1v2_frozen_params.json SYN_SHARD_DIR [...] real_v2.pkl OUT.json"""

import sys, json, time, zlib
import numpy as np
from multiprocessing import Pool
import m1v2 as X, m1v2_data as D, m1v2_truth as T, synth_data as S, real_data as R, metrics as MT

SCORED = [
    "all|m0avg",
    "all|m0fit",
    "wt|m0avg",
    "drop|m0avg",
    "f3|m0avg",
    "all|fixed5500",
    "all|fixed5000",
    "all|escudero",
]
BOOT = 100
P = {}


def make_wm(w):
    m = X.WeightModel()
    for k in ("beta", "mu", "sd", "lo", "hi", "norm"):
        setattr(m, k, [np.array(x) for x in w[k]])
    return m


def synth_job(a):
    rec, cfg = a
    variant, method = cfg.split("|")
    est = X.METHODS[method]
    mu = np.array(P["mu_syn"][cfg])
    out = []
    for d in D.synth_units(rec, with_truth=False):
        u = d["unit"]
        X.set_weights(u, variant, P["wm_obj"], np.array(P["mu0_syn"]))
        ia, ib = np.where(u.half == 0)[0], np.where(u.half == 1)[0]
        s = est(u, mu)[0]
        sa = est(u.subset(ia), mu)[0]
        sb = est(u.subset(ib), mu)[0]
        lo, hi = X.token_bootstrap_ci(
            u,
            lambda x: est(x, mu)[0],
            draws=BOOT,
            seed=zlib.crc32(f"{rec['spec']['id']}{d['band']}".encode()) % 10**6,
        )
        out.append(
            dict(
                spk=rec["spec"]["id"],
                bin=rec["spec"]["bin"],
                band=d["band"],
                f0=d["f0"],
                logs=s,
                logsA=sa,
                logsB=sb,
                lo=lo,
                hi=hi,
            )
        )
    return cfg, out


def halves(u, key):
    utts = sorted(set(u.utt))
    rng = np.random.default_rng(zlib.crc32("".join(map(str, key)).encode()))
    A = {utts[i] for i in rng.permutation(len(utts))[: len(utts) // 2]}
    m = np.array([x in A for x in u.utt])
    return np.where(m)[0], np.where(~m)[0]


def real_job(cfg):
    variant, method = cfg.split("|")
    est = X.METHODS[method]
    mu = np.array(P["mu_real"][cfg])
    mu0 = np.array(P["mu0_real"])
    rows = []
    for k, u in sorted(P["orig"].items()):
        X.set_weights(u, variant, P["wm_obj"], mu0)
        ia, ib = halves(u, k)
        s = est(u, mu)[0]
        row = dict(
            corp=k[0],
            spk=k[1],
            sex=P["meta"][k[0]][k[1]]["gender"],
            s=s,
            sA=est(u.subset(ia), mu)[0],
            sB=est(u.subset(ib), mu)[0],
            ntok=u.ntok,
            world={},
        )
        wu = {
            t
            for var, uu in P["world"].items()
            for t in (uu.get(k).utt if k in uu else [])
        }
        if wu and k in P["world"].get("warp0.90", {}):
            sel = np.where([x in wu for x in u.utt])[0]
            row["world_base"] = est(u.subset(sel), mu)[0]
            for var, uu in P["world"].items():
                if k in uu:
                    X.set_weights(uu[k], variant, P["wm_obj"], mu0)
                    row["world"][var] = est(uu[k], mu)[0]
        rows.append(row)
    return cfg, rows


def icc_ws(rows, cellf=lambda r: r["sex"]):
    sa = np.array([r["sA"] for r in rows])
    sb = np.array([r["sB"] for r in rows])
    cell = np.array([cellf(r) for r in rows])
    ra, rb = sa.copy(), sb.copy()
    for g in np.unique(cell):
        m = cell == g
        if m.sum() > 1:
            mu_ = np.concatenate([sa[m], sb[m]]).mean()
            ra[m] -= mu_
            rb[m] -= mu_
    return MT.icc21(ra, rb)


def sdc1(rows, key=("sA", "sB")):
    d = np.array([r[key[0]] - r[key[1]] for r in rows])
    sem = (
        d.std(ddof=1) / 2
    )  # one Rainbow-length reading = the whole recording (two halves, Spearman-Brown)
    return (
        float(np.exp(1.96 * np.sqrt(2) * sem) - 1) * 100,
        float(np.exp(1.96 * np.sqrt(2) * sem / np.sqrt(2)) - 1) * 100,
    )  # one, two readings


def bci(rows, f, draws=2000):
    rng = np.random.default_rng(0)
    v = [
        f([rows[i] for i in rng.integers(0, len(rows), len(rows))])
        for _ in range(draws)
    ]
    return [float(f(rows))] + [float(np.nanpercentile(v, q)) for q in (2.5, 97.5)]


if __name__ == "__main__":
    fp, dirs, real_pkl, outp = sys.argv[1], sys.argv[2:-2], sys.argv[-2], sys.argv[-1]
    t0 = time.time()
    P.update(json.load(open(fp)))
    P["wm_obj"] = make_wm(P["wm"])
    res = dict(synthetic={}, real={})
    recs = D.load_synth(dirs, "test")[
        : int(__import__("os").environ.get("SMOKE", "100000"))
    ]
    print(len(recs), "synthetic test speakers", flush=True)
    refs = {
        r["spec"]["id"]: (T.s_ref(r), float(np.log(r["spec"]["length_cm"])))
        for r in recs
    }
    with Pool(4) as p:
        out = p.map(synth_job, [(r, c) for c in SCORED for r in recs], chunksize=2)
    by = {c: [] for c in SCORED}
    for c, o in out:
        by[c] += o
    for c in SCORED:
        res["synthetic"][c] = {}
        k = P["infl"][c]
        for ref in ("median", "huber", "logL"):
            u = {
                kk: np.array([x[kk] for x in by[c]])
                for kk in (
                    "spk",
                    "bin",
                    "band",
                    "f0",
                    "logs",
                    "logsA",
                    "logsB",
                    "lo",
                    "hi",
                )
            }
            if ref == "logL":
                u["logtrue"] = np.array(
                    [
                        P["a_length"] * (refs[x["spk"]][1] - P["ref_means"]["logL"])
                        for x in by[c]
                    ]
                )
            else:
                u["logtrue"] = np.array(
                    [refs[x["spk"]][0][ref] - P["ref_means"][ref] for x in by[c]]
                )
            tab = MT.bootstrap(u, draws=2000)
            u2 = dict(u)
            u2["lo"] = u["logs"] - k * (u["logs"] - u["lo"])
            u2["hi"] = u["logs"] + k * (u["hi"] - u["logs"])
            res["synthetic"][c][ref] = dict(
                table=tab,
                coverage_inflated=MT.bootstrap(u2, draws=500)["coverage"],
                inflation=k,
            )
        rows = [dict(sA=x["logsA"], sB=x["logsB"]) for x in by[c]]
        res["synthetic"][c]["sdc_one_two_readings_pct"] = sdc1(rows)
        print(
            c,
            MT.fmt(
                {
                    kk: v
                    for kk, v in res["synthetic"][c]["median"]["table"].items()
                    if kk in ("slope", "rmse", "coverage", "icc")
                }
            ),
            "cov inflated",
            res["synthetic"][c]["median"]["coverage_inflated"][0],
            f"{time.time()-t0:.0f}s",
            flush=True,
        )
    P["orig"], P["meta"] = D.real_speakers(real_pkl, "orig")
    P["world"] = {}
    import pickle

    toks = pickle.load(open(real_pkl, "rb"))["tokens"]
    for var in sorted({t["key"][4] for t in toks} - {"orig"}):
        P["world"][var], _ = D.real_speakers(real_pkl, var)
    with Pool(4) as p:
        out = p.map(real_job, SCORED)
    for cfg, rows in out:
        r = {}
        for corp in ("libri", "vctk", "both"):
            sub = [x for x in rows if corp == "both" or x["corp"] == corp]
            r[corp] = dict(
                n=len(sub),
                icc_within_sex=bci(sub, icc_ws),
                median_halves_pct=float(
                    np.median(np.abs(np.exp([x["sA"] - x["sB"] for x in sub]) - 1))
                    * 100
                ),
                sdc_one_two_readings_pct=sdc1(sub),
                sdc_one_ci=bci(sub, lambda z: sdc1(z)[0]),
                median_tokens=float(np.median([x["ntok"] for x in sub])),
            )
            w = [x for x in sub if x["world"]]
            for var in sorted({v for x in w for v in x["world"]}):
                dd = [
                    dict(d=x["world"][var] - x["world_base"])
                    for x in w
                    if var in x["world"]
                ]
                r[corp][var + "_ratio"] = bci(
                    dd,
                    lambda z: float(np.exp(np.mean([q["d"] for q in z]))),
                    draws=2000,
                )
        res["real"][cfg] = r
        print(
            cfg,
            "libri ICC",
            r["libri"]["icc_within_sex"],
            "SDC",
            r["libri"]["sdc_one_two_readings_pct"],
            flush=True,
        )
    json.dump(res, open(outp, "w"), indent=1, default=float)
    print("done", f"{time.time()-t0:.0f}s")
