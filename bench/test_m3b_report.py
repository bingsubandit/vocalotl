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
print("ok")
