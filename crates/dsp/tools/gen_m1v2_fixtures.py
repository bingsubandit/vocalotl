"""Parity fixtures for the M1 v2 `m0avg` estimator: reference values computed by bench/m1v2.py.

usage: python3 tools/gen_m1v2_fixtures.py BENCH_DIR SHARD_DIR REAL_DEV_PKL OUT.json
  BENCH_DIR     the repo's bench/ directory (m1v2.py, m1v2_data.py, m1v2_frozen_params.json)
  SHARD_DIR     a directory with a synthetic shard (shard_*.pkl of bench-gen run 48897664661); only records with
                spec.group == "dev" are used
  REAL_DEV_PKL  out_dev.pkl of the bench-real DEV artifact (run 48898000873)
DEV DATA ONLY: no v2 test seed, test shard record or test speaker is read (the loaders filter group == "dev"; the
real pickle is the dev artifact). Each case holds, for the five M0 ceilings (4500..6500 step 500), the log F frames
of every token exactly as the reference holds them (float32), the vowel norms (log Hz), and the reference outputs:
log s, weights, scores, chosen ceiling, effective number of ceilings, the 100 bootstrap index draws of
`X.token_bootstrap_ci`'s generator, the raw bootstrap interval of log s, and the interval inflated by 1.95.
Needs numpy and scipy. Run with the repo's bench/ on the path (this script adds it).
"""
import sys, json, zlib
import numpy as np

bench, shards, realpkl, out = sys.argv[1:5]
sys.path.insert(0, bench)
import m1v2 as X, m1v2_data as D, real_data as R, synth_data as S  # noqa: E402

P = json.load(open(f"{bench}/m1v2_frozen_params.json"))
K = P["infl"]["all|m0avg"]
DRAWS = 100
SEEDS = [11, 23, 37, 41, 53, 67, 71, 89]


def num(a):
    return [None if not np.isfinite(v) else float(v) for v in a]


def case(name, u, mu, labels, seed):
    X.set_weights(u, "all")
    s, ci = X.m0avg(u, mu)
    w = X.m0avg_weights(u, mu)
    sc = [X.m0_score(u, c, mu) for c in X.M0IDX]
    rng = np.random.default_rng(seed)
    idx = [rng.integers(0, u.ntok, u.ntok) for _ in range(DRAWS)]
    v = np.array([X.m0avg(u.subset(i), mu)[0] for i in idx])
    v = v[np.isfinite(v)]
    lo, hi = np.percentile(v, 2.5), np.percentile(v, 97.5)
    # same interval as the reference helper (same generator, same seed)
    lo2, hi2 = X.token_bootstrap_ci(u, lambda x: X.m0avg(x, mu)[0], draws=DRAWS, seed=seed)
    assert (lo, hi) == (lo2, hi2)
    ilo, ihi = s - K * (s - lo), s + K * (hi - s)
    toks = []
    for k in range(u.ntok):
        a, b = u.starts[k], u.starts[k + 1]
        toks.append(dict(vowel=labels[u.tokvowel[k]], logF={str(int(X.CEIL[c])): [num(r) for r in u.LL[c, a:b]] for c in X.M0IDX}))
    return dict(
        name=name, ntok=int(u.ntok), tokens=toks, log_s=float(s), weights=[float(x) for x in w], scores=[float(x) for x in sc],
        best=int(X.M0IDX.index(ci)), n_eff=float(1 / np.sum(w**2)), draws=[[int(j) for j in i] for i in idx],
        boot_lo=float(lo), boot_hi=float(hi), infl_lo=float(ilo), infl_hi=float(ihi), inflation=K,
    )


cases = []
mu_syn = np.array(P["mu_syn"]["all|m0avg"])
recs = D.load_synth([shards], "dev")
assert all(r["spec"]["group"] == "dev" for r in recs)
us = D.synth_units(recs[0], with_truth=False)
for j in (0, 3):
    u = us[j]["unit"]
    cases.append(case(f"synthetic dev, speaker {recs[0]['spec']['id']} band {us[j]['band']}", u, mu_syn, S.VOWELS, SEEDS[j]))
cases.append(case("synthetic dev, first 12 tokens of band 1", us[1]["unit"].subset(list(range(12))), mu_syn, S.VOWELS, SEEDS[2]))
mu_real = np.array(P["mu_real"]["all|m0avg"])
sp, _ = D.real_speakers(realpkl)
keys = sorted(sp, key=lambda k: sp[k].ntok)
for j, k in enumerate((keys[0], keys[len(keys) // 2], keys[-1])):
    cases.append(case(f"real dev {k[0]} {k[1]}", sp[k], mu_real, R.ARPA, SEEDS[3 + j]))
cases.append(case("real dev, first 12 tokens of a mid speaker", sp[keys[len(keys) // 3]].subset(list(range(12))), mu_real, R.ARPA, SEEDS[7]))
norms = {"syn": {v: [float(x) for x in r] for v, r in zip(S.VOWELS, mu_syn)}, "real": {v: [float(x) for x in r] for v, r in zip(R.ARPA, mu_real)}}
json.dump(dict(source="bench/m1v2.py m0avg on dev units (see tools/gen_m1v2_fixtures.py)", ceilings=[int(X.CEIL[c]) for c in X.M0IDX],
               norms_log_hz=norms, cases=cases), open(out, "w"))
for c in cases:
    print(c["name"], c["ntok"], "n_eff", round(c["n_eff"], 3), "w", np.round(c["weights"], 4))
