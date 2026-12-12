"""Variants at the collapse rungs, loss of F1/F2 per cell, close vowels at long tracts.  Same args as diag_eval.py."""
import sys
sys.argv = sys.argv[:]  # reuse loaders
import numpy as np
exec(open("diag/diag_eval.py").read().split('if __name__ == "__main__":')[0])
fm = lambda o: {a: (round(b, 3) if isinstance(b, float) else b) for a, b in o.items() if a in ("slope_huber", "rmse_huber", "corr_huber", "n")}
print("== estimator variants (Huber s_true reference)")
for cfg in [(c, "low3") for c in ("dap10", "dap12", "dap14", "lp10", "lp12", "lp14")] + [("dap10", "bw0.2"), ("dap10", "bw0.5")]:
    rows = ladder(cfg, rungs=("R3", "R4"))
    for k, o in rows.items(): print(cfg, k, fm(o), flush=True)
print("== close vs open vowels, dap10 low3, R4 (bias_by_bin: s_hat - s_true_H per tract-length bin 0..5, mean-removed)")
for nm, vs in (("close i u o U", ["i", "u", "o", "U"]), ("open a E @ I O", ["a", "E", "@", "I", "O"])):
    for k, o in ladder(("dap10", "low3"), vowels=vs, rungs=("R4",), by_band=True).items():
        print(nm, k, fm(o), "bias by bin", o["bias_by_bin"], flush=True)
print("== share of tokens losing F1 or F2 (median frame off the truth by > 20%), dap10 low3 ceiling 5000, per rung / tract bin / vowel group")
CL = {"i", "u", "o", "U", "e"}
for rung in ("R1", "R2", "R3", "R4a", "R4"):
    cnt = {}
    for sp in res:
        tr = truth[sp["spec"]["id"]]; b = sp["spec"]["bin"]
        for u in sp["utts"]:
            if u["rung"] != rung: continue
            for t in u["tokens"]:
                w = t["key"][1]; F = t["res"][("dap10", "low3")][5000]
                T = np.array(tr["truth"][w]["F"]); A_ = np.array(tr["truth"][w]["amb"])
                if len(F) == 0: continue
                med = np.nanmedian(F, 0)
                lost = [np.isnan(med[j]) or (not A_[j] and abs(np.log(med[j] / T[j])) > 0.2) for j in (0, 1)]
                g = (b >= 3, w in CL); c = cnt.setdefault(g, [0, 0, 0]); c[0] += 1; c[1] += lost[0]; c[2] += lost[1]
    print(rung, {("long" if k[0] else "short") + "/" + ("close" if k[1] else "open"): f"F1 {v[1]/v[0]:.2f} F2 {v[2]/v[0]:.2f} (n {v[0]})" for k, v in sorted(cnt.items())}, flush=True)
