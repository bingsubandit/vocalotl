"""Stage 2: score ONCE.  Synthetic test (test-seed speakers, held-out vowels), real test (fresh locked list) and the WORLD checks.
Needs dev_tuned.json, dev_real_norms.json, PREREGISTRATION.md committed first (checked via git log by the reader).
python3 run_test.py SHARD_DIR [..] real_test.pkl dev_tuned.json dev_real_norms.json OUT.json"""
import json, sys, time
import numpy as np
from multiprocessing import Pool
import methods as M, pipeline as P, metrics as MT, synth_data as S, real_data as R

args = sys.argv[1:]
outp = args[-1]; norms_p = args[-2]; tuned_p = args[-3]; real_pkl = args[-4]; dirs = args[:-4]
tn = json.load(open(tuned_p)); rn = json.load(open(norms_p))
man = json.load(open("vtlgen/manifest.json"))
NAMES = ["fixed5000", "fixed5500", "m0fit", "escudero", "A", "B"]
METH_S = P.make_methods(dict(cref=tn["cref"], kappa=np.array(tn["kappa"]), tau=tn["tau"]))
METH_R = P.make_methods(dict(cref=tn["cref"], kappa=np.array(rn["kappa"]), tau=tn["tau"]))
MU_S = {k: np.array(v) for k, v in tn["mu"].items()}; MU_R = {k: np.array(v) for k, v in rn["mu"].items()}
BOOT = 100


def synth_unit(job):
    rec, name = job
    out = []
    mu = MU_S[name]; fn = METH_S[name]
    for d in S.units(rec, man["test_scored"]):
        u = d["unit"]; h = d["half"]
        # token halves: A = first two occurrences of each vowel, B = last two
        ia, ib = np.where(h == 0)[0], np.where(h == 1)[0]
        s = fn(u, mu)[0]; sa = fn(u.subset(ia), mu)[0]; sb = fn(u.subset(ib), mu)[0]
        lo, hi = M.bootstrap_ci(u, lambda x: fn(x, mu)[0], draws=BOOT, seed=rec["spec"]["seed"] + d["band"])
        info = None
        if name == "A":
            info = M.method_a(u, mu, tn["cref"], np.array(tn["kappa"]), starts=(0.85, 1.0, 1.15))[1]
        out.append(dict(spk=rec["spec"]["id"], bin=rec["spec"]["bin"], band=d["band"], f0=d["f0"], logs=s, logsA=sa, logsB=sb, lo=lo, hi=hi, info=info))
    return name, out


def real_unit(job):
    """One speaker: s from all tokens, from the two sentence halves, from F0 terciles, and from each WORLD variant."""
    key, toks, name = job
    mu = MU_R[name]; fn = METH_R[name]
    orig = [t for t in toks if t["var"] == "orig"]
    utts = sorted({t["utt"] for t in orig})
    rng = np.random.default_rng(20261212 + int(key[1].lstrip("p") or 0) if key[1].lstrip("p").isdigit() else 7)
    perm = rng.permutation(len(utts)); A = {utts[i] for i in perm[: len(utts) // 2]}
    def un(ts): return M.Unit(ts, R.RIDX)
    res = dict(key=key, corp=key[0])
    res["s"] = fn(un(orig), mu)[0]
    res["sA"] = fn(un([t for t in orig if t["utt"] in A]), mu)[0]; res["sB"] = fn(un([t for t in orig if t["utt"] not in A]), mu)[0]
    f0 = np.array([t["f0"] for t in orig]); q = np.quantile(f0, [1 / 3, 2 / 3])
    res["terc"] = []
    for lo_, hi_ in ((-np.inf, q[0]), (q[0], q[1]), (q[1], np.inf)):
        sel = [t for t in orig if lo_ < t["f0"] <= hi_]
        res["terc"].append((float(np.median([t["f0"] for t in sel])), fn(un(sel), mu)[0]))
    # WORLD: sentences carrying variants vs the same sentences of the original
    var = sorted({t["var"] for t in toks} - {"orig"})
    if var:
        wu = {t["utt"] for t in toks if t["var"] != "orig"}
        base = [t for t in orig if t["utt"] in wu]
        res["world_base"] = fn(un(base), mu)[0]
        res["world"] = {v: fn(un([t for t in toks if t["var"] == v]), mu)[0] for v in var}
    return name, res


if __name__ == "__main__":
    t0 = time.time()
    recs = [r for r in S.load(dirs) if r["spec"]["group"] == "test"]
    dev = [r for r in S.load(dirs) if r["spec"]["group"] == "dev"]
    mean_t = np.mean([S.s_true(r, man["test_scored"])[0] for r in dev])  # centre on the DEV mean over the scored vowels
    print(len(recs), "test speakers", flush=True)
    results = dict(synthetic={}, real={}, exclusions={})
    tr = {r["spec"]["id"]: S.s_true(r, man["test_scored"]) for r in recs}
    for r in recs: results["exclusions"].setdefault(r["spec"]["bin"], []).append(tr[r["spec"]["id"]][1])
    with Pool(4) as p:
        out = p.map(synth_unit, [(r, n) for n in NAMES for r in recs], chunksize=2)
    by = {n: [] for n in NAMES}
    for n, o in out: by[n] += o
    for n in NAMES:
        u = {k: np.array([x[k] for x in by[n]]) for k in ("spk", "bin", "band", "f0", "logs", "logsA", "logsB", "lo", "hi")}
        u["logtrue"] = np.array([tr[x["spk"]][0] - mean_t for x in by[n]])
        results["synthetic"][n] = dict(table=MT.bootstrap(u, draws=2000))
        if n == "A":
            sp = np.array([x["info"]["spread"] for x in by[n]]); cv = np.array([x["info"]["conv"] for x in by[n]])
            results["synthetic"][n]["start_spread_log_s"] = dict(median=float(np.median(sp)), p95=float(np.percentile(sp, 95)), max=float(sp.max()), converged_share=float(cv.mean()))
        print(n, MT.fmt(results["synthetic"][n]["table"]), f"{time.time()-t0:.0f}s", flush=True)
    bys, meta = R.load(real_pkl)
    with Pool(4) as p:
        out = p.map(real_unit, [(k, bys[k], n) for n in NAMES for k in sorted(bys)], chunksize=2)
    rr = {n: [] for n in NAMES}
    for n, o in out: rr[n].append(o)
    import real_checks as RC
    results["real"] = RC.summarise(rr, meta)
    json.dump(results, open(outp, "w"), indent=1, default=float)
    print("done", f"{time.time()-t0:.0f}s")
