"""Unit tests of bench/m3b_report.py helpers: python3 -I bench/test_m3b_report.py"""

import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m3b_report as R

assert (
    R.warp_noninferior(-0.03)
    and R.warp_noninferior(0.01)
    and not R.warp_noninferior(-0.0301)
)

rows = []
for i in range(6):
    for a in (0.90, 0.95, 1.05, 1.10):
        rows.append(
            dict(
                kind="var",
                id=f"s{i}",
                variant=f"warp{a:.2f}",
                m0=0.8 * np.log(a),
                hs=1.0 * np.log(a),
            )
        )
    rows.append(dict(kind="full", id=f"s{i}", variant="", m0=0.0, hs=0.0))
df = pd.DataFrame(rows)
assert (
    abs(R.world(df, "hs")["warp_slope"] - 1.0) < 1e-9
    and abs(R.world(df, "m0")["warp_slope"] - 0.8) < 1e-9
)
lo = R.warp_diff_lower(df, "hs", list(df.id.unique()), 50)
assert R.warp_noninferior(lo) and abs(lo - 0.2) < 1e-9
assert (
    R.warp_noninferior(
        R.warp_diff_lower(df.assign(m0=df.hs, hs=df.m0), "hs", list(df.id.unique()), 50)
    )
    is False
)

ex = R.load_exclusions()
assert "2074" in ex, ex
d2 = R.drop_excluded(
    pd.DataFrame(dict(id=["2074", "1", "2074"], kind=["full", "full", "var"])), ex
)
assert list(d2.id) == ["1"]
d3 = R.drop_ids(pd.DataFrame(dict(id=["12345678e1234567", "b", "c"], kind=["full"] * 3)), ["b", 12345678])
assert list(d3.id) == ["12345678e1234567", "c"]

# real report on a list with only sex/vctk keys (Common Voice: one corpus, ICC within sex), hashed ids that look like numbers
rng = np.random.default_rng(0)
ids = ["1234567890123456", "12345678e1234567"] + [f"{i:016x}" for i in range(2, 22)]
lst = dict(sex={i: "FM"[k % 2] for k, i in enumerate(ids)}, vctk=[], world=[])
rows = []
for i in ids:
    t = rng.normal(0, 0.1)
    for kind in ("full", "A", "B", "S1", "S2"):
        rows.append(dict(kind=kind, id=i, variant="", **{c: t + rng.normal(0, 0.02) for c in R.CANDS}))
tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp_real.csv")
pd.DataFrame(rows).to_csv(tmp, index=False)
try:
    df = pd.read_csv(tmp, dtype={"id": str})
    assert (R.real_prep(df, lst).sex.notna()).all()
    m = R.real_metrics(df, lst, "m0")
    assert m["n"] == len(ids) and 0.5 < m["icc"] <= 1 and m["sdc"] > 0, m
    sub = R.drop_ids(df, ids[:6])
    assert R.real_metrics(sub, lst, "m0")["n"] == len(ids) - 6
finally:
    os.remove(tmp)
print("ok")
