"""R0: truth formants straight into the scale model (dev speakers, new truth).  python3 diag_r0.py SHARD_DIRS... """
import glob, sys, numpy as np, json
sys.path.insert(0, ".")
import synth_data as S, methods as M
recs = [r for r in S.load(sys.argv[1:]) if r["spec"]["group"] == "dev"]
V = S.VOWELS
LF = np.full((len(recs), 10, 3), np.nan)
for i, r in enumerate(recs):
    for k, w in enumerate(V):
        F, amb = np.array(r["truth"][w]["F"]), np.array(r["truth"][w]["amb"])
        LF[i, k] = np.where(amb, np.nan, np.log(F))
ref = np.array([[np.log(r["ref"][w]) for w in V] for r in recs[:1]])[0]
st = np.array([S.s_true(r, V)[0] for r in recs]); st -= st.mean()
mu = np.nanmedian(LF, 0)
def est(i, sel=slice(None)):
    return M.huber((LF[i][sel] - mu[sel]).ravel())
s0 = np.array([est(i) for i in range(len(recs))]); s0 -= s0.mean()
bins = np.array([r["spec"]["bin"] for r in recs]); L = np.array([r["spec"]["length_cm"] for r in recs])
ols = lambda x, y: np.polyfit(x, y, 1)[0]
print("n speakers", len(recs), "sd s_true", st.std().round(4))
print("R0 slope (Huber of truth vs s_true)", ols(st, s0).round(3), "corr", np.corrcoef(st, s0)[0, 1].round(3), "rmse", np.std(s0 - st).round(4))
print("s_true vs log length slope", ols(np.log(L), st).round(3), "corr", np.corrcoef(np.log(L), st)[0, 1].round(3), "(ideal -1 if F ~ 1/L)")
for b in range(6):
    m = bins == b
    print(f"bin {b} n {m.sum()} mean s_true {st[m].mean():+.3f} sd within bin {st[m].std():.3f} mean R0 {s0[m].mean():+.3f} R0 slope-in-bin sd {s0[m].std():.3f}")
# errors in variables: split-half over vowels
A = [0, 2, 4, 6, 8]; B = [1, 3, 5, 7, 9]
def sv(idx):
    out = []
    for i in range(len(recs)):
        out.append(np.nanmean(LF[i][idx] - np.log([recs[i]["ref"][V[k]] for k in idx])))
    return np.array(out)
a, b_ = sv(A), sv(B); r = np.corrcoef(a, b_)[0, 1]
print("split-half (vowels) corr of s_true", r.round(3), "reliability of full s_true (Spearman-Brown)", (2 * r / (1 + r)).round(3), "-> attenuation of slopes on s_true ~ reliability")
for nm, idx in (("close a-i-u-o-U", [1, 2, 3, 4, 8]), ("open a E @ I O", [0, 5, 9, 6, 7])):
    sub = np.array([est(i, idx) if False else M.huber((LF[i][idx] - mu[idx]).ravel()) for i in range(len(recs))]); sub -= sub.mean()
    print(nm, "R0 slope vs s_true", ols(st, sub).round(3), "corr", np.corrcoef(st, sub)[0, 1].round(3))
