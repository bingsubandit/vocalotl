"""Stage 1: tuning on the synthetic DEV set only (dev-seed speakers; all vowels for norms and kappa_v; dev-scored vowels for the
objectives c_ref and tau).  Writes dev_tuned.json.   python3 run_dev.py SHARD_DIR [SHARD_DIR ...] OUT.json"""
import json, sys, time
import numpy as np
import methods as M, pipeline as P, synth_data as S

dirs, outp = sys.argv[1:-1], sys.argv[-1]
man = json.load(open("vtlgen/manifest.json"))
recs = [r for r in S.load(dirs) if r["spec"]["group"] == "dev"]
dev_v = man["dev_scored"]
print(len(recs), "dev speakers", flush=True)
t0 = time.time()
U_all, spk_all, st_all, U_dv, st_dv, spk_dv = [], [], [], [], [], []
st_c = {}
mean_all = np.mean([S.s_true(r, S.VOWELS)[0] for r in recs])
mean_dv = np.mean([S.s_true(r, dev_v)[0] for r in recs])
for r in recs:
    sa, sd = S.s_true(r, S.VOWELS)[0] - mean_all, S.s_true(r, dev_v)[0] - mean_dv
    for d in S.units(r, S.VOWELS):
        U_all.append(d["unit"]); spk_all.append(r["spec"]["id"]); st_all.append(sa)
    for d in S.units(r, dev_v):
        U_dv.append(d["unit"]); spk_dv.append(r["spec"]["id"]); st_dv.append(sd)
nv = len(S.VOWELS)
print("units", len(U_all), len(U_dv), f"{time.time()-t0:.0f}s", flush=True)
# 1. norms under fixed 5000 (initialiser), 2. per-vowel ceiling multipliers on all dev vowels, 3. c_ref on dev-scored vowels
f5 = P.make_methods(dict(cref=5500.0, kappa=np.ones(nv), tau=0.0))["fixed5000"]
mu0 = P.fit_norms(U_all, f5, nv, spk_of=spk_all)
cref0, kappa, m = P.tune_kappa(U_all, st_all, spk_all, mu0, nv)
print("m_v (ceiling per unit s):", dict(zip(S.VOWELS, m.round(0))), "cref0", round(cref0), f"{time.time()-t0:.0f}s", flush=True)
# norms under A with these parameters, then c_ref refinement on dev-scored vowels
mu_a = P.fit_norms(U_all, P.make_methods(dict(cref=cref0, kappa=kappa, tau=0.0))["A"], nv, spk_of=spk_all, mu0=mu0)
cref, rm = P.tune_cref(U_dv, st_dv, mu_a, kappa, np.arange(0.8 * cref0, 1.2 * cref0 + 1, 0.02 * cref0))
print("c_ref", round(cref), "dev rmse (dev-scored vowels)", round(rm, 4), f"{time.time()-t0:.0f}s", flush=True)
mu_a = P.fit_norms(U_all, P.make_methods(dict(cref=cref, kappa=kappa, tau=0.0))["A"], nv, spk_of=spk_all, mu0=mu_a)
# tau by empirical Bayes (marginal pseudo-likelihood, no truth) and, for the secondary variant, by dev RMSE
terms = [M.method_b_terms(u, mu_a, cref, kappa) for u in U_dv]
taus = [0.005, 0.01, 0.02, 0.03, 0.04, 0.06, 0.08, 0.12, 0.2, 0.4]
tau_eb = M.tau_eb(terms, taus)
rm_tau = {}
for tau in [0.0] + taus:
    e = [M.method_b(tm, tau) - st for tm, st in zip(terms, st_dv)]
    rm_tau[tau] = float(np.sqrt(np.nanmean(np.square(e))))
tau_rmse = min(rm_tau, key=rm_tau.get)
print("tau EB", tau_eb, "tau by dev RMSE", tau_rmse, {k: round(v, 4) for k, v in rm_tau.items()}, flush=True)
par = dict(cref=cref, kappa=kappa.tolist(), tau=tau_eb, tau_rmse=tau_rmse, m_v=m.tolist(), tau_rmse_table=rm_tau, vowels=S.VOWELS)
# norms for every method (dev units, all vowels)
meths = P.make_methods(dict(cref=cref, kappa=kappa, tau=tau_eb))
par["mu"] = {}
for name, fn in meths.items():
    par["mu"][name] = P.fit_norms(U_all, fn, nv, spk_of=spk_all, mu0=mu_a if name in ("A", "B") else mu0).tolist()
    print("norms", name, f"{time.time()-t0:.0f}s", flush=True)
par["dev_center"] = dict(mean_all=mean_all, mean_dv=mean_dv)
json.dump(par, open(outp, "w"), indent=1)

# dev-set evaluation (for the record; the methods were tuned on this data, so these numbers are optimistic)
import metrics as MT
mu = {k: np.array(v) for k, v in par["mu"].items()}
ev = {}
for name, fn in meths.items():
    rows = []
    for r in recs:
        st = S.s_true(r, dev_v)[0] - mean_dv
        for d in S.units(r, dev_v):
            u, h = d["unit"], d["half"]
            ia, ib = np.where(h == 0)[0], np.where(h == 1)[0]
            s_ = fn(u, mu[name])[0]
            rows.append(dict(spk=r["spec"]["id"], bin=r["spec"]["bin"], band=d["band"], f0=d["f0"], logs=s_, logsA=fn(u.subset(ia), mu[name])[0],
                             logsB=fn(u.subset(ib), mu[name])[0], logtrue=st, lo=np.nan, hi=np.nan))
    u_ = {k: np.array([x[k] for x in rows]) for k in rows[0]}
    ev[name] = MT.table(u_)
    print("DEV", name, {k: round(v, 4) for k, v in ev[name].items()}, flush=True)
par["dev_eval"] = ev
json.dump(par, open(outp, "w"), indent=1)
