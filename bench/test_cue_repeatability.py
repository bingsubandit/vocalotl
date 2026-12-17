"""Synthetic check of bench/cue_repeatability.py: known ICC recovered, usable rule, ln transform and display unit, confirm refused twice,
locked files refused. No real data."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cue_repeatability as C  # noqa: E402


def make(n_per_sex, sb, sw, seed=1, s_tokens=20):
    rng = np.random.default_rng(seed)
    lines = []
    for sex in ("F", "M"):
        for i in range(n_per_sex):
            mu = rng.normal(0, sb)
            for sess in range(3):
                v = lambda base: float(base + mu + rng.normal(0, sw))
                cues = {"f0g_p90_st_re100": v(8), "f0g_sd_st": v(3), "f2_norm_median": v(0), "s_peak_hz_median": math_exp(v(8.5)),
                        "vowel_dispersion": v(0.4) + 5, "f0g_uncensored_frames": 500, "s_n_tokens": s_tokens, "vowel_n_categories": 8}
                lines.append(json.dumps({"speaker": f"id{sex}x{i}z", "meta": {"sex": sex}, "session": sess, "status": "ok", "complete": True,
                                         "n_clips_table": 20 - sess, "native_rate_min": 48000, "native_rate_max": 48000, "cues": cues}))
    return lines


def math_exp(x):
    return float(np.exp(x))


def run(lines, phase="explore", name="sessions_dev_x_0of1.jsonl", out=None):
    d = Path(tempfile.mkdtemp())
    (d / name).write_text("\n".join(lines) + "\n")
    (d / "limits.json").write_text((HERE / "cue_repeatability_limits.json").read_text())
    out = out or d / "out.md"
    r = subprocess.run([sys.executable, str(HERE / "cue_repeatability.py"), "--phase", phase, "--limits", str(d / "limits.json"),
                        "--out", str(out), str(d / name)], capture_output=True, text=True)
    return r, Path(out)


def test_pass_and_fail():
    r, out = run(make(400, 2.0, 0.5))
    assert r.returncode == 0, r.stderr
    t = out.read_text()
    assert "F0 p90: PASS" in t and "/s/ peak: PASS" in t and "Hz at" in t and "idFx" not in t
    r, out = run(make(400, 0.5, 2.0))
    assert "F0 SD: FAIL" in out.read_text()


def test_usable_rule():
    j = {"status": "ok", "complete": True, "cues": {"s_peak_hz_median": 5000.0, "s_n_tokens": 7, "vowel_dispersion": 0.4, "vowel_n_categories": 5,
                                                   "f0g_p90_st_re100": 5.0, "f0g_uncensored_frames": 199}}
    lim = json.load(open(HERE / "cue_repeatability_limits.json"))
    assert C.usable(j, "/s/ peak", lim) is None
    j["cues"]["s_n_tokens"] = 8
    assert abs(C.usable(j, "/s/ peak", lim) - np.log(5000.0)) < 1e-12
    assert C.usable(j, "F0 p90", lim) is None
    assert C.usable(j, "Vowel spread", lim) == 0.4
    j["cues"]["vowel_dispersion"] = None
    assert C.usable(j, "Vowel spread", lim) is None


def test_refusals():
    r, _ = run(make(5, 1, 1), name="sessions_locked_x.jsonl")
    assert r.returncode != 0 and "locked" in r.stderr
    d = Path(tempfile.mkdtemp())
    o = d / "o.md"
    assert run(make(40, 1, 1), "confirm", out=o)[0].returncode == 0
    r2, _ = run(make(40, 1, 1), "confirm", out=o)
    assert r2.returncode != 0 and "once" in r2.stderr


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
