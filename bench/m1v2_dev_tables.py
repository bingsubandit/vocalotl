"""Prints the dev tables of DEV_M1V2.md.  python3 m1v2_dev_tables.py dev_syn.pkl dev_real.pkl SHARD_DIRS..."""

import sys, pickle
import numpy as np
import run_m1v2_dev as R, m1v2_report as RP, metrics as MT

syn, real, dirs = sys.argv[1], sys.argv[2], sys.argv[3:]
d = pickle.load(open(syn, "rb"))
rows = R.build(dirs)
meta = {(r["spk"], r["band"]): r for r in rows}
coll = RP.collect(d["res"], meta, d["a_length"])
tab = RP.summarise(coll, draws=200)
for ref in RP.REFS:
    print("== synthetic dev, 5-fold CV by speaker, reference", ref)
    for cfg in d["configs"]:
        t = tab[(cfg, ref)]["pt"]
        b = tab[(cfg, ref)]["bs"]
        print(
            f"{cfg[0]:5s} {cfg[1]:10s} slope {t['slope']:.2f}"
            + (f" [{b['slope'][1]:.2f},{b['slope'][2]:.2f}]" if b else "")
            + f" rmse {t['rmse']:.3f}"
            + (f" [{b['rmse'][1]:.3f},{b['rmse'][2]:.3f}]" if b else "")
            + f" coverage {t['coverage']:.2f} sd {t['sd']:.3f} f0slope {t['f0slope']:.3f} icc {t['icc']:.2f}"
        )
out = pickle.load(open(real, "rb"))


def centred(rows, cellf):
    sa = np.array([r["sA"] for r in rows])
    sb = np.array([r["sB"] for r in rows])
    cell = np.array([cellf(r) for r in rows])
    ra, rb = sa.copy(), sb.copy()
    for g in np.unique(cell):
        m = cell == g
        if m.sum() > 1:
            mu = np.concatenate([sa[m], sb[m]]).mean()
            ra[m] -= mu
            rb[m] -= mu
    return MT.icc21(ra, rb), float(np.median(np.abs(np.exp(sa - sb) - 1)) * 100)


def boot(rows, f, draws=500):
    rng = np.random.default_rng(1)
    v = [
        f([rows[i] for i in rng.integers(0, len(rows), len(rows))])
        for _ in range(draws)
    ]
    return np.percentile(v, [2.5, 97.5])


print(
    "== real dev (72 M0 spike + 60 M1-list speakers), within-sex ICC [CI], split-half disagreement (%)"
)
for cfg, rr in out.items():
    s = f"{cfg[0]:5s} {cfg[1]:10s} "
    for corp in ("vctk", "libri"):
        r = [x for x in rr if x["corp"] == corp]
        i, dd = centred(r, lambda x: x["sex"])
        c = boot(r, lambda z: centred(z, lambda x: x["sex"])[0])
        s += f"{corp} {i:.2f} [{c[0]:.2f},{c[1]:.2f}] {dd:.2f}% | "
    print(s)
print(
    "== pooled within corpus x sex, difference to fixed5500/all (paired speaker bootstrap)"
)
base = out[("all", "fixed5500")]
f = lambda z: centred(z, lambda x: x["corp"] + x["sex"])[0]
rng = np.random.default_rng(3)
idx = [rng.integers(0, len(base), len(base)) for _ in range(500)]
b0 = [f([base[i] for i in ii]) for ii in idx]
for cfg, rr in out.items():
    p = f(rr)
    dl = [f([rr[i] for i in ii]) - b for ii, b in zip(idx, b0)]
    sdc = lambda z: float(
        np.exp(1.96 * np.sqrt(2) * np.std([x["sA"] - x["sB"] for x in z], ddof=1) / 2)
        - 1
    ) * 100
    neff = np.nanmean([x.get("neff", np.nan) for x in rr])
    print(
        cfg,
        f"SDC {sdc(rr):.2f}% (VCTK {sdc([x for x in rr if x['corp'] == 'vctk']):.2f}, Libri {sdc([x for x in rr if x['corp'] == 'libri']):.2f}) eff.ceilings {neff:.2f}",
        f"{p:.3f} diff {p - f(base):+.3f} [{np.percentile(dl, 2.5):.3f},{np.percentile(dl, 97.5):.3f}]  halves choose different ceiling {np.mean([x['ceilA'] != x['ceilB'] for x in rr]):.2f}",
    )
