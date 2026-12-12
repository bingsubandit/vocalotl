"""Ladder evaluation on the diagnostic pickles (dev speakers only).  python3 diag_eval.py DIAG_DIR TRUTH_DIRS... > out
Per rung: slope (log s_hat on log s_true), RMSE, n units, for fixed 5000 / M0 fit / A; two references: s_true (mean of log ratios, as scored)
and s_true_H (Huber of the same log ratios, the scale model's own aggregator)."""
import glob, json, pickle, sys
import numpy as np
sys.path.insert(0, "."); sys.path.insert(0, "diag")
import methods as M, pipeline as P, synth_data as S

dd, tdirs = sys.argv[1], sys.argv[2:]
tn = json.load(open("dev_tuned.json"))
meths = P.make_methods(dict(cref=tn["cref"], kappa=np.array(tn["kappa"]), tau=0.0))
USE = ["fixed5000", "m0fit", "A"]
truth = {r["spec"]["id"]: r for r in S.load(tdirs) if r["spec"]["group"] == "dev"}
res = []
for f in sorted(glob.glob(f"{dd}/diag_*.pkl")): res += pickle.load(open(f, "rb"))
V = S.VOWELS

def true_s(r, subset=None):
    d = []
    for w in (subset or V):
        F, amb = np.array(r["truth"][w]["F"]), np.array(r["truth"][w]["amb"])
        d += list(np.log(F[~amb] / np.array(r["ref"][w])[~amb]))
    return float(np.mean(d)), float(M.huber(np.array(d)))

def mk_unit(toks, cfg, vowels=None):
    out = []
    for t in toks:
        w = t["key"][1]
        if vowels is not None and w not in vowels: continue
        r = t["res"][cfg]
        full = {int(c): (r[min(max(c, 4500), 6500)], None) for c in M.GRID}
        out.append(dict(vowel=w, f0=t["f0"], res=full))
    return M.Unit(out, S.VIDX) if len(out) >= 6 else None

def ladder(cfg, vowels=None, rungs=("R1", "R2", "R3", "R4a", "R4"), by_band=False):
    rows = {}
    for rung in rungs:
        units, spk, st, sh, band, binn = [], [], [], [], [], []
        for sp in res:
            tr = truth[sp["spec"]["id"]]
            a, b = true_s(tr, vowels)
            for u in sp["utts"]:
                if u["rung"] != rung: continue
                un = mk_unit(u["tokens"], cfg, vowels)
                if un is None: continue
                units.append(un); spk.append(sp["spec"]["id"]); st.append(a); sh.append(b); band.append(u["band"]); binn.append(sp["spec"]["bin"])
        st, sh = np.array(st), np.array(sh)
        mu0 = P.fit_norms(units, meths["fixed5000"], 10, spk_of=spk)
        for name in USE:
            mu = mu0 if name != "A" else P.fit_norms(units, meths[name], 10, spk_of=spk, mu0=mu0)
            s = np.array([meths[name](u, mu)[0] for u in units])
            ok = np.isfinite(s)
            c = np.array([np.mean(s[np.array(spk) == k]) for k in spk]); 
            def sl(x, y, m=ok): return float(np.polyfit(x[m], y[m], 1)[0]) if m.sum() > 3 else np.nan
            o = dict(n=int(ok.sum()), slope_mean=sl(st, s), slope_huber=sl(sh, s), rmse_huber=float(np.sqrt(np.nanmean((s - s[ok].mean() - (sh - sh.mean())) ** 2))),
                     corr_huber=float(np.corrcoef(sh[ok], s[ok])[0, 1]))
            if by_band:
                bd, bn = np.array(band), np.array(binn)
                o["slope_by_band"] = [round(sl(sh, s, ok & (bd == b)), 2) for b in range(5)]
                o["bias_by_bin"] = [round(float(np.nanmean((s - sh)[bn == b]) - np.nanmean(s - sh)), 3) for b in range(6)]
            rows[(rung, name)] = o
    return rows

if __name__ == "__main__":
    which = "dap10"
    print("== ladder, dap10 low3, all vowels")
    for k, o in ladder(("dap10", "low3"), by_band=True).items(): print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in o.items()})
