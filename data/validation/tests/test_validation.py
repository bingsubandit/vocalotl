import json, math, os, sys, tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../scripts"))
import audio_lib as L
import audio_merge as M
import mfa_compare as MC
import table_checks as T
import vcommon as V


def test_hash_is_stable():
    a, b = V.hkey("sel", "x"), V.hkey("sel", "x")
    assert a == b and a != V.hkey("sel", "y")


def test_mad_outliers():
    x = np.r_[np.random.default_rng(1).normal(0, 1, 200), 12.0]
    assert T.mad_outliers(x)[-1] and T.mad_outliers(x).sum() <= 3


def test_cluster_boot_covers_known_difference():
    a = np.c_[np.full(40, 5.0), np.full(40, 100.0)]
    b = np.c_[np.full(40, 1.0), np.full(40, 100.0)]
    lo, hi = T.cluster_boot_diff(a, b, T.rate)
    assert lo <= 0.04 <= hi


def test_band_limit_detects_lowpass():
    rng = np.random.default_rng(0)
    fs = 44100
    x = rng.normal(size=fs * 4)
    full = L.band_limit(x, fs)
    from scipy.signal import firwin, lfilter

    y = lfilter(firwin(1025, 5000, fs=fs), 1.0, x)
    lim = L.band_limit(y, fs)
    assert not full["band_limited"]
    assert lim["band_limited"] and 4000 <= lim["cutoff_hz"] <= 6500


def test_octave_jump_and_low_f0():
    f0 = np.r_[np.full(50, 200.0), np.full(10, 100.0), np.full(50, 200.0)]
    assert L.octave_jump_rate(f0) == 2 / (len(f0) - 1)
    assert L.octave_jump_rate(np.full(50, 200.0)) == 0
    assert (
        L.low_f0_rate(np.r_[np.full(10, 60.0), np.full(10, 150.0), np.zeros(5)]) == 0.5
    )


def test_f0_agreement_octave_error():
    a = np.full(100, 200.0)
    b = np.r_[np.full(80, 200.0), np.full(20, 100.0)]
    r = L.f0_agreement(a, b, 0.01, 0.01)
    assert abs(r["octave_error"] - 0.2) < 1e-9 and abs(r["gross_error"] - 0.2) < 1e-9


def test_classify_tokens_finds_swapped_labels():
    rng = np.random.default_rng(3)
    n = 1500
    lab = np.array(["A", "B", "C"])[rng.integers(0, 3, n)]
    ctr = {"A": (0.0, 0.0), "B": (1.5, 0.0), "C": (0.0, 1.5)}
    Z = np.array([ctr[l] for l in lab]) + rng.normal(0, 0.15, (n, 2))
    lab_noisy = lab.copy()
    sw = rng.choice(n, 75, replace=False)
    lab_noisy[sw] = [{"A": "B", "B": "C", "C": "A"}[l] for l in lab[sw]]
    folds = rng.integers(0, 5, n)
    mism, gross, _ = L.classify_tokens(Z, lab_noisy, folds)
    assert mism[sw].mean() > 0.95 and gross[sw].mean() > 0.9
    assert mism[np.setdiff1d(np.arange(n), sw)].mean() < 0.02


def test_split_half():
    rng = np.random.default_rng(0)
    t = rng.normal(size=300)
    r = L.split_half(t + rng.normal(0, 0.5, 300), t + rng.normal(0, 0.5, 300))
    assert 0.6 < r["r"] < 0.9 and r["spearman_brown"] > r["r"]


def test_genuine_impostor_threshold_between_means():
    rng = np.random.default_rng(0)
    g, i = rng.normal(0.7, 0.1, 5000), rng.normal(0.1, 0.1, 5000)
    assert 0.35 < L.genuine_impostor_threshold(g, i) < 0.45


def test_flip_model_recovers_rate():
    rng = np.random.default_rng(1)
    spk = []
    for i in range(1500):
        f = rng.random() < 0.5
        y_true = f
        y = (not f) if rng.random() < 0.1 else f
        spk.append(
            {
                "meta": {"sex": "F" if y else "M"},
                "cues": {
                    "f0_median_st_re100": rng.normal(14 if y_true else 3, 3),
                    "scale": math.exp(rng.normal(0.1 if y_true else -0.1, 0.05)),
                    "f2_norm_median": rng.normal(0, 0.05),
                },
            }
        )
    r = T.flip_model(spk)
    assert 0.05 < r["flip_rate"] < 0.15


def test_textgrid_and_matching():
    tg = 'item [1]:\n class = "IntervalTier"\n name = "words"\n intervals [1]:\n xmin = 0\n xmax = 1\n text = "hi"\n\n item [2]:\n class = "IntervalTier"\n name = "phones"\n intervals [1]:\n xmin = 0.0\n xmax = 0.1\n text = "HH"\n intervals [2]:\n xmin = 0.1\n xmax = 0.3\n text = "AY"\n'
    with tempfile.NamedTemporaryFile("w", suffix=".TextGrid", delete=False) as f:
        f.write(tg)
    iv = MC.parse_textgrid(f.name)
    assert iv == [("HH", 0.0, 0.1), ("AY", 0.1, 0.3)]
    ours = [("AH", 0.1, 0.2), ("IY", 0.5, 0.6)]
    theirs = [("AH", 0.12, 0.22), ("EH", 0.3, 0.4), ("IY", 0.52, 0.58)]
    pr = MC.match_vowels(ours, theirs)
    assert len(pr) == 2
    c = MC.compare(pr)
    assert all(c["mid_ours_in_mfa"]) and abs(c["d_start"][0] - 0.02) < 1e-9


def test_binom_upper():
    assert M.binom_upper(100, 0.05) >= 5
