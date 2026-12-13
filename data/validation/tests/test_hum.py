import os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../scripts"))
import hum as H

FS = 16000
N = int(0.5 * FS)


def segs(rng, n_seg, amp=0.0, f=60.0):
    t = np.arange(N) / FS
    return [
        rng.normal(0, 1, N) + amp * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
        for _ in range(n_seg)
    ]


def test_sine_at_60hz_in_noise_is_detected():
    rng = np.random.default_rng(1)
    r = H.speaker_flag(
        segs(rng, 4, amp=0.15), FS
    )  # line power 0.011 vs noise 1: a weak line, about -19 dB overall
    assert r["hum_flag"] is True and r["hum_hz"] == 60.0 and r["p_min"] < H.ALPHA
    assert r["hum_db"] is not None and r["hum_db"] > -10


def test_50hz_is_told_from_60hz():
    rng = np.random.default_rng(2)
    r = H.speaker_flag(segs(rng, 4, amp=0.3, f=50.0), FS)
    assert r["hum_flag"] and r["hum_hz"] == 50.0


def test_line_power_estimate_matches_the_injected_sine():
    rng = np.random.default_rng(3)
    x = segs(rng, 1, amp=1.0)[0]
    _, _, db = H.harmonic_f(x, FS, [60.0])
    # A^2/2 = 0.5 over noise power in the 2W = 10 Hz band: variance 1 spread over 8000 Hz -> 10/8000
    want = 10 * np.log10(0.5 / (1.0 * 10 / 8000))
    assert abs(db[0] - want) < 3


def test_pure_noise_false_alarm_rate_is_about_alpha():
    rng = np.random.default_rng(4)
    n, hits = 1500, 0
    for _ in range(n):
        hits += H.speaker_flag(segs(rng, 2), FS)["hum_flag"] is True
    rate = hits / n
    assert 0.004 < rate < 0.02, (
        rate
    )  # alpha = 0.01 family-wise (Bonferroni is slightly conservative)


def test_too_little_pause_gives_no_flag():
    rng = np.random.default_rng(5)
    r = H.speaker_flag(segs(rng, 1), FS)
    assert r["hum_flag"] is None and r["hum_hz"] is None


def test_usable_trims_the_margin_and_drops_short_intervals():
    got = H.usable([(0.0, 0.5), (1.0, 1.4), (2.0, 2.5)], FS, 3 * FS)
    assert len(got) == 2 or len(got) == 1
    assert all((j - i) / FS >= H.MIN_INTERVAL_S for i, j in got)
    assert H.usable([(0.0, 0.43)], FS, FS) == []
