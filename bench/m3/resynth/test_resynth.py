import math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resynth as R

REF = {"f0_st_re100": {"F": 12.0, "M": 3.0}, "ln_s": {"F": 0.09, "M": -0.08}}


def test_recipes_directions():
    rc = R.recipes("M", 110.0, -0.08, REF)
    assert rc["hc_both"][0] > 110 and rc["hc_both"][1] > 1  # man shifted up
    rc = R.recipes("F", 200.0, 0.09, REF)
    assert rc["hc_both"][0] < 200 and rc["hc_both"][1] < 1  # woman shifted down
    assert rc["control"] == (None, 1.0) and rc["hc_f0"][1] == 1.0 and rc["hc_ff"][0] is None
    assert [rc[f"gb_{t}"][0] for t in R.GB_TARGETS] == [116, 145, 155, 165, 207]
    assert all(rc[f"gb_{t}"][1] == 1.0 for t in R.GB_TARGETS)
    r = [rc[f"ss_ff_{l}"][1] for l in R.SS_LEVELS]
    assert r[0] < r[1] < r[2] and all(rc[f"ss_ff_{l}"][0] == 140.0 for l in R.SS_LEVELS)
    f = [rc[f"ss_f0_{l}"][0] for l in R.SS_LEVELS]
    assert f == [94.0, 149.0, 203.0]


def test_f0_target_hit_on_synthetic_voice():
    parselmouth = __import__("pytest").importorskip("parselmouth")
    fs, f0 = 16000, 120.0
    t = np.arange(int(2.5 * fs)) / fs
    x = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 40))
    x = x / np.abs(x).max() * 0.5
    snd = parselmouth.Sound(x, fs)
    med, lo, hi = R.speaker_f0_range([snd])
    assert abs(R.st(med, f0)) < 0.5
    out = R.change(snd, 1.0, 165.0 / med, lo, hi)
    got = float(np.median(R.f0_frames(out, lo, hi)))
    assert abs(R.st(got, 165.0)) < 1.0
