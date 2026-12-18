"""Synthetic check of analyze.py and libri_halves.py helpers (no audio, no real data). python3 -I bench/vq_sameday/test_analyze.py"""

import json, math, os, random, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402
from libri_halves import halves, flac_seconds  # noqa: E402


def line(spk, take, sex, h1h2, cpps, f0_st, scale, nw=300, nc=2000, nf=500, status="ok"):
    return {"kind": "speaker", "speaker": f"{spk}-{take}", "status": status, "meta": {"sex": sex},
            "cues": {"f0g_median_st_re100": f0_st, "f0g_median_hz": 100 * 2 ** (f0_st / 12), "f0g_uncensored_frames": nf,
                     "scale": scale},
            "dsp": {"weight": {"h1h2_star_db": h1h2, "n_frames_corrected": nw, "cpps_praat_vowels_db": cpps,
                               "cpps_praat_vowels_frames": nc}}}


def make(path, n, sd_w, sd_c, sd_p, sd_r, shift_w=0.0, seed=1):
    rng = random.Random(seed)
    with open(path, "w") as fo:
        for i in range(n):
            sex = "F" if i % 2 else "M"
            w, c, p, r = rng.gauss(5, 4), rng.gauss(14, 1.5), rng.gauss(8, 3), rng.gauss(0, 0.1)
            e = lambda sd: rng.gauss(0, sd / math.sqrt(2))
            fo.write(json.dumps(line(i, "a", sex, w + e(sd_w), c + e(sd_c), p + e(sd_p), math.exp(r + e(sd_r) / 100))) + "\n")
            fo.write(json.dumps(line(i, "b", sex, w + e(sd_w) + shift_w, c + e(sd_c), p + e(sd_p), math.exp(r + e(sd_r) / 100))) + "\n")
            fo.write(json.dumps({"kind": "utterance", "speaker": f"{i}-a"}) + "\n")


def main():
    d = tempfile.mkdtemp()
    p1, p2 = os.path.join(d, "a.jsonl"), os.path.join(d, "b.jsonl")
    make(p1, 800, 2.0, 0.5, 0.4, 1.5, shift_w=1.0)
    make(p2, 800, 2.6, 0.5, 0.4, 1.5, seed=2)
    res = analyze.analyse([("one", p1, "a", "b"), ("two", p2, "a", "b")])
    for s in ("F", "M"):
        c = res["one"]["weight"][s]
        assert c["pairs"] == 400, c
        assert abs(c["sdc"] - 1.96 * 2.0) < 0.3, c["sdc"]
        assert c["sdc_ci"][0] < c["sdc"] < c["sdc_ci"][1]
        assert abs(c["mean_d"] - 1.0) < 0.3, c["mean_d"]
        assert abs(res["one"]["breath"][s]["sdc"] - 1.96 * 0.5) < 0.1
        assert abs(res["one"]["pitch"][s]["sdc"] - 1.96 * 0.4) < 0.1
        assert abs(res["one"]["resonance"][s]["sdc"] - 1.96 * 1.5) < 0.2
    b = analyze.band(res, "weight")
    ups = [res[k]["weight"][s]["sdc_ci"][1] for k in res for s in "FM"]
    assert b == math.ceil(max(ups) * 10) / 10 and b >= max(ups), (b, ups)
    assert analyze.agree(res, "weight") and analyze.agree(res, "breath")
    assert not analyze.agree(res, "weight", ratio=1.0)
    # suppression, pitch gate, scorability
    p3 = os.path.join(d, "c.jsonl")
    with open(p3, "w") as fo:
        for i in range(40):
            fo.write(json.dumps(line(i, "a", "F", 5, 14, 8, 1.0, nw=149 if i < 5 else 300)) + "\n")
            fo.write(json.dumps(line(i, "b", "F", 6, 14.5, 8 + (4 if i >= 35 else 0), 1.0, nc=999 if i < 3 else 2000)) + "\n")
        fo.write(json.dumps(line(99, "a", "M", 5, 14, 8, 1.0)) + "\n")
        fo.write(json.dumps(line(99, "b", "M", 5, 14, 8, 1.0, status="failed")) + "\n")
    r = analyze.analyse([("c", p3, "a", "b")])["c"]
    assert r["weight"]["F"]["suppressed_takes"] == 5 and r["weight"]["F"]["f0_gated"] == 5 and r["weight"]["F"]["pairs"] == 30
    assert r["weight"]["F"]["scorable"]
    assert r["breath"]["F"]["suppressed_takes"] == 3 and r["breath"]["F"]["f0_gated"] == 5 and r["breath"]["F"]["pairs"] == 32
    assert r["pitch"]["F"]["pairs"] == 40
    assert r["weight"]["M"]["pairs"] == 0 and not r["weight"]["M"]["scorable"]
    assert analyze.band({"c": r}, "weight") is None
    assert "not scorable" in analyze.markdown({"c": r})
    # halves
    assert halves([("u1", 20), ("u2", 15), ("u3", 30), ("u4", 3), ("u5", 9)]) == (["u1", "u2"], ["u3", "u4", "u5"])
    assert halves([("u1", 20), ("u2", 15), ("u3", 30)]) is None
    # FLAC STREAMINFO: 16 kHz, 48,000 samples = 3 s
    si = bytearray(34)
    rate, total = 16000, 48000
    si[10], si[11], si[12] = rate >> 12, (rate >> 4) & 0xFF, (rate & 0xF) << 4
    si[13] = (total >> 32) & 0xF
    si[14:18] = (total & 0xFFFFFFFF).to_bytes(4, "big")
    assert abs(flac_seconds(b"fLaC" + b"\x00\x00\x00\x22" + bytes(si)) - 3.0) < 1e-9
    print("ok")


if __name__ == "__main__":
    main()
