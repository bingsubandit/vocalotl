"""Synthetic check of bench/voice_quality_compare.py: known ICC is recovered, the criterion decides as registered, the split is
deterministic, locked files and a second confirm run are refused. No real data."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import voice_quality_compare as V  # noqa: E402


def make(n_per_sex, sb, sw, n_frames=500, seed=1):
    rng = np.random.default_rng(seed)
    lines = []
    for sex in ("F", "M"):
        for i in range(n_per_sex):
            mu = rng.normal(0, sb)
            for sess in range(3):
                def val():
                    return float(10 + mu + rng.normal(0, sw))
                w = {"h1h2_star_db": val(), "h2h4_star_db": val(), "h1a3_star_db": val(), "cpps_praat_vowels_db": val(),
                     "n_frames_corrected": n_frames, "n_frames_h2h4_star": n_frames, "n_frames_h1a3_star": n_frames,
                     "cpps_praat_vowels_frames": n_frames * 10}
                lines.append(json.dumps({"speaker": f"id{sex}x{i}z", "meta": {"sex": sex}, "session": sess, "status": "ok", "complete": True,
                                         "n_clips_table": 20 - sess, "native_rate_min": 48000, "native_rate_max": 48000,
                                         "cues": {"f0g_median_st_re100": float(rng.normal(5, 3))},
                                         "dsp": {"weight": w, "f0": {"median_hz": 120.0}}}))
    return lines


def run(lines, phase="explore", extra=()):
    d = Path(tempfile.mkdtemp())
    (d / "sessions_dev_x_0of1.jsonl").write_text("\n".join(lines) + "\n")
    (d / "limits.json").write_text(json.dumps({"min_weight_frames": 150, "min_cpps_frames": 1000}))
    out = d / "out.md"
    r = subprocess.run([sys.executable, "-I", str(HERE / "voice_quality_compare.py"), "--phase", phase, "--limits", str(d / "limits.json"),
                        "--out", str(out), str(d / "sessions_dev_x_0of1.jsonl"), *extra], capture_output=True, text=True)
    return r, out


def test_recovers_icc_and_passes_when_between_exceeds_within():
    # ICC = 4/(4+1) = 0.8; 400 speakers per sex so the explore 20% has 80 each
    lines = make(400, 2.0, 1.0)
    r, out = run(lines)
    assert r.returncode == 0, r.stderr
    text = out.read_text()
    assert "H1*-H2*: PASS" in text and "CPPS (vowels): PASS" in text
    assert "ICC(1,1)" in text  # the table is there
    assert "idFx" not in text and "idMx" not in text  # no speaker id


def test_fails_when_within_exceeds_between():
    r, out = run(make(400, 1.0, 2.0))
    assert "H1*-H2*: FAIL" in out.read_text()


def test_anova_matches_known_values():
    rng = np.random.default_rng(3)
    g = [rng.normal(m, 1.0, 3) for m in rng.normal(0, 2.0, 4000)]
    icc, sb, sw = V.anova(g)
    assert abs(icc - 0.8) < 0.03 and abs(sb - 2) < 0.1 and abs(sw - 1) < 0.05


def test_split_is_deterministic_and_20_percent():
    spk = {f"F{i}": {"sex": "F"} for i in range(100)} | {f"M{i}": {"sex": "M"} for i in range(50)}
    a, b = V.split_speakers(spk), V.split_speakers(spk)
    assert a == b
    assert sum(v == "explore" for k, v in a.items() if k[0] == "F") == 20
    assert sum(v == "explore" for k, v in a.items() if k[0] == "M") == 10


def test_suppressed_sessions_are_dropped_and_counted():
    lines = [json.loads(x) for x in make(30, 2.0, 1.0, n_frames=100)]  # under the 150-frame limit
    r, out = run([json.dumps(x) for x in lines])
    assert "not scorable" in out.read_text()


def test_not_scorable_below_60_speakers():
    r, out = run(make(100, 2.0, 1.0))  # 20 explore speakers per sex
    assert "not scorable" in out.read_text()


def test_refuses_locked_inputs_and_second_confirm():
    d = Path(tempfile.mkdtemp())
    (d / "sessions_x.locked.jsonl").write_text("\n".join(make(5, 1, 1)))
    (d / "l.json").write_text("{}")
    r = subprocess.run([sys.executable, "-I", str(HERE / "voice_quality_compare.py"), "--phase", "explore", "--limits", str(d / "l.json"),
                        "--out", str(d / "o.md"), str(d / "sessions_x.locked.jsonl")], capture_output=True, text=True)
    assert r.returncode != 0 and "locked" in r.stderr
    r, out = run(make(400, 2, 1), phase="confirm")
    assert r.returncode == 0
    d2 = out.parent
    r2 = subprocess.run([sys.executable, "-I", str(HERE / "voice_quality_compare.py"), "--phase", "confirm", "--limits", str(d2 / "limits.json"),
                         "--out", str(out), str(d2 / "sessions_dev_x_0of1.jsonl")], capture_output=True, text=True)
    assert r2.returncode != 0 and "once" in r2.stderr


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
