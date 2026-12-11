"""DAP (order 10) formant features on a ceiling grid, for synthetic and real tokens.

Uses the M0 estimators unchanged (spikes/formants/estimators.py: 25 ms Hann frames, 10 ms hop, middle 70% of the token,
audio resampled to 2 x ceiling, pre-emphasis, DAP order 10 with the per-sample F0 track).  Per token and ceiling: F1..F3
frames (n x 3) and relative bandwidth (n).  Ceiling grid 3500..8000 step 250 Hz (contains 5000, 5500 and the M0 grid 4500..6500).
"""
import os, sys
import numpy as np
import parselmouth

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spikes", "formants"))
import estimators as E  # noqa: E402

FS = 16000
GRID = list(range(3500, 8001, 250))
MIN_DUR = 0.080


def f0_track(x):
    pt = parselmouth.Sound(x, FS).to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
    return pt.xs(), pt.selected_array["frequency"]


def utterance_tokens(x, intervals, grid=GRID):
    """intervals: list of (key, t0, t1).  Returns list of dict(key, f0, res={ceiling: (F float32 [n,3], bw float32 [n])})."""
    x = np.asarray(x, float)
    t, f = f0_track(x)
    out = []
    for key, s0, s1 in intervals:
        if s1 - s0 < MIN_DUR:
            continue
        seg = x[int(s0 * FS): int(s1 * FS)]
        m = (t >= s0 + 0.15 * (s1 - s0)) & (t <= s1 - 0.15 * (s1 - s0)) & (f > 0)
        if m.sum() < 3:
            continue
        f0med = float(np.median(f[m]))
        sel = (t >= s0) & (t <= s1) & (f > 0)
        ts = np.arange(len(seg)) / FS + s0
        f0s = np.clip(np.interp(ts, t[sel], f[sel]), 60, 450)
        tok = dict(x=seg, f0=f0s)
        res = {}
        for c in grid:
            F, bw = E.run(tok, "dap", c, order=10)
            res[c] = (F.astype(np.float32), bw.astype(np.float32))
        out.append(dict(key=key, f0=f0med, res=res))
    return out
