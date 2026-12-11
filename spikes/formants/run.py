"""Formant-estimator benchmark. Stage 1 selects settings on the DEV set (dev vowels, dev speakers,
dev seed); stage 2 scores the TEST set once (different vowels, speakers, seed).
Usage: python3 run.py [--quick]"""
import sys, time, json
import numpy as np
from multiprocessing import Pool
import synth, estimators as E
from synth import F0_BANDS, ref_formants

DEV_SEED, TEST_SEED = 1001, 9009
NSPK = 4 if "--quick" in sys.argv else 12

VARIANTS = {  # name -> (method, params); dev set picks one per method
    "lp":   [("lp", dict(order=10)), ("lp", dict(order=12))],
    "swlp": [("swlp", dict(order=10, M=m)) for m in (4, 8, 16)] + [("swlp", dict(order=12, M=8))],
    "ame":  [("ame", dict(order=10, DQ=d)) for d in (0.1, 0.2, 0.3)] + [("ame", dict(order=12, DQ=0.2))],
    "dap":  [("dap", dict(order=10)), ("dap", dict(order=12))],
}

def key(m, par): return m + ":" + ",".join(f"{k}={v}" for k, v in sorted(par.items()))

def job(a):
    tok, cfgs = a
    out = {}
    for m, par in cfgs:
        for c in E.CEILS:
            out[(key(m, par), c)] = E.run(tok, m, c, **par)
    return out

def compute(toks, cfgs):
    with Pool(4) as p:
        return p.map(job, [(t, cfgs) for t in toks], chunksize=4)

def d_of(tok, F):
    return np.log(F) - np.log(ref_formants(tok["vowel"])[:3])

def huber(x, k=1.345):
    x = x[np.isfinite(x)]
    if len(x) == 0: return np.nan
    mu = np.median(x)
    for _ in range(30):
        sc = 1.4826 * np.median(np.abs(x - mu)) + 1e-9
        w = np.minimum(1, k * sc / np.maximum(np.abs(x - mu), 1e-12))
        mu = (w * x).sum() / w.sum()
    return mu

def spk_ceiling(toks, res, k, mode):
    """Per-speaker ceiling. 'fit': robust spread (MAD) of scale-model residuals;
    'smooth': mean |2nd difference| of log tracks (Fast Track style). Missing frames cost a penalty."""
    chosen = {}
    for sp in sorted({t["spk"] for t in toks}):
        idx = [i for i, t in enumerate(toks) if t["spk"] == sp]
        best = None
        for c in E.CEILS:
            if mode == "fit":
                d = np.concatenate([d_of(toks[i], res[i][(k, c)][0]).ravel() for i in idx])
                fin = np.isfinite(d)
                if fin.sum() < 10: sc = 9
                else: sc = 1.4826 * np.median(np.abs(d[fin] - np.median(d[fin]))) + 0.5 * (1 - fin.mean())
            else:
                v = np.concatenate([np.abs(np.diff(np.log(res[i][(k, c)][0]), 2, axis=0)).ravel() for i in idx])
                fin = np.isfinite(v)
                sc = (v[fin].mean() if fin.any() else 9) + 0.5 * (1 - fin.mean())
            if best is None or sc < best[0]: best = (sc, c)
        chosen[sp] = best[1]
    return chosen

def metrics(toks, FB, smooth=False):
    nb = len(F0_BANDS)
    Fs = [fb[0] for fb in FB]
    if smooth: Fs = [E.kalman_smooth(fb[0], fb[1]) for fb in FB]
    err = [[] for _ in range(nb)]; errhz = [[] for _ in range(nb)]; miss = [[] for _ in range(nb)]
    logs = {}
    for t, F in zip(toks, Fs):
        Ft = t["F"][:3]
        err[t["band"]].append((np.abs(F - Ft) / Ft * 100).ravel()); errhz[t["band"]].append(np.abs(F - Ft).ravel())
        miss[t["band"]].append(~np.isfinite(F).ravel())
        logs.setdefault((t["spk"], t["band"]), []).append(d_of(t, F).ravel())
    ft = np.concatenate
    row = dict(err_pct=[float(np.nanmedian(ft(err[b]))) for b in range(nb)],
               err_hz=[float(np.nanmedian(ft(errhz[b]))) for b in range(nb)],
               miss=[float(ft(miss[b]).mean() * 100) for b in range(nb)])
    spk = sorted({t["spk"] for t in toks}); strue = {t["spk"]: t["s"] for t in toks}
    sh = np.array([[huber(ft(logs[(sp, b)])) - np.log(strue[sp]) for b in range(nb)] for sp in spk])
    row["bias_pct"] = [float((np.exp(np.nanmean(sh[:, b])) - 1) * 100) for b in range(nb)]
    row["rmse_pct"] = float(np.sqrt(np.nanmean(sh ** 2)) * 100)
    dd = sh[:, -1] - sh[:, 0]
    row["f0shift_pct"] = float((np.exp(np.nanmean(dd)) - 1) * 100)
    row["f0shift_sd"] = float(np.nanstd(dd) * 100)
    row["pooled_bias_pct"] = float((np.exp(np.nanmean(sh)) - 1) * 100)
    return row

def evaluate(toks, res, k, how):
    if how[0] == "fixed": return metrics(toks, [res[i][(k, how[1])] for i in range(len(toks))])
    ch = spk_ceiling(toks, res, k, how[1])
    return metrics(toks, [res[i][(k, ch[t["spk"]])] for i, t in enumerate(toks)], smooth=(len(how) > 2))

def fmt(name, r):
    f = lambda v, p=1: " ".join(f"{x:6.{p}f}" for x in v)
    return (f"{name:22s}| err% {f(r['err_pct'])} | errHz {f(r['err_hz'],0)} | bias% {f(r['bias_pct'],2)} "
            f"| pooled {r['pooled_bias_pct']:5.2f} | rmse {r['rmse_pct']:4.1f} | F0shift {r['f0shift_pct']:5.2f}+-{r['f0shift_sd']:.1f} "
            f"| miss% {np.mean(r['miss']):.1f}")

if __name__ == "__main__":
    t0 = time.time()
    hdr = "bands: " + " ".join(f"{lo}-{hi}" for lo, hi in F0_BANDS)
    dev = synth.make_set(DEV_SEED, synth.DEV_VOWELS, NSPK)
    cfgs = [("burg", {})] + [v for vs in VARIANTS.values() for v in vs]
    dres = compute(dev, cfgs)
    print(f"[dev] {len(dev)} tokens, vowels {synth.DEV_VOWELS}, {NSPK} speakers, seed {DEV_SEED}; {time.time()-t0:.0f}s\n{hdr}")
    chosen = {}
    for name, vs in VARIANTS.items():
        sc = []
        for m, par in vs:
            k = key(m, par)
            r = {md: evaluate(dev, dres, k, ("sel", md)) for md in ("fit", "smooth")}
            sc.append((r["fit"]["rmse_pct"], k, m, par))
            print(f"  dev {k:28s} sel-fit rmse {r['fit']['rmse_pct']:.2f}  sel-smooth rmse {r['smooth']['rmse_pct']:.2f}")
        best = min(sc, key=lambda z: z[0]); chosen[name] = (best[2], best[3])
        print(f"  -> dev choice for {name}: {best[1]}")
    for c in (5000, 5500):
        print("  dev burg fixed", c, "rmse", round(evaluate(dev, dres, "burg:", ("fixed", c))["rmse_pct"], 2),
              "bias by band", [round(b, 1) for b in evaluate(dev, dres, "burg:", ("fixed", c))["bias_pct"]])
    rb = {md: evaluate(dev, dres, "burg:", ("sel", md))["rmse_pct"] for md in ("fit", "smooth")}
    crit = "fit" if rb["fit"] <= rb["smooth"] else "smooth"
    print(f"  dev burg ceiling-selection rmse: {rb} -> criterion '{crit}'")
    json.dump(dict(chosen={k: [v[0], v[1]] for k, v in chosen.items()}, criterion=crit), open("dev_choice.json", "w"))
    test = synth.make_set(TEST_SEED, synth.TEST_VOWELS, NSPK)
    tres = compute(test, [("burg", {})] + list(chosen.values()))
    print(f"\n[test] {len(test)} tokens, vowels {synth.TEST_VOWELS}, {NSPK} speakers, seed {TEST_SEED}; {time.time()-t0:.0f}s")
    print(hdr + "\n(err%/errHz: median abs frame error F1-F3 per band; bias%: speaker scale s bias per band; F0shift: s(300-350)/s(100-150)-1, mean+-sd over speakers, same formants)")
    rows = {}
    for name, (m, par) in [("burg", ("burg", {}))] + list(chosen.items()):
        k = key(m, par)
        for c in (5000, 5500):
            if name in ("burg", "lp") or c == 5000:
                rows[f"{name} {c}"] = evaluate(test, tres, k, ("fixed", c))
        rows[f"{name} sel-{crit}"] = evaluate(test, tres, k, ("sel", crit))
        rows[f"{name} sel-{crit}+KS"] = evaluate(test, tres, k, ("sel", crit, "ks"))
    for n, r in rows.items(): print(fmt(n, r))
    json.dump(rows, open("test_results.json", "w"), indent=1)
    print(f"total {time.time()-t0:.0f}s")
