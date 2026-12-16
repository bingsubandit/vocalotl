import json, os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../scripts"))
import band_check as B
import make_exclusions as ME


def rec(spk, low, cutoff=6500.0):
    return {"speaker": spk, "band_limited": low, "cutoff_hz": cutoff if low else None}


def test_rule_matches_make_exclusions():
    recs = (
        [rec("a", True)] * 7 + [rec("a", False)] * 5  # 7 of 12
        + [rec("b", True)] * 6 + [rec("b", False)] * 6  # exactly half: not blanked
        + [rec("c", True)] * 2  # fewer than 3 files
        + [rec("d", True, 7400.0)] * 12  # cliff above the /s/ band
    )
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/x")
        with open(f"{t}/x/utt_stats.jsonl", "w") as f:
            for i, r in enumerate(recs):
                f.write(json.dumps({"corpus": "librispeech", "speaker": r["speaker"], "utt": str(i),
                                    "band": {"band_limited": r["band_limited"], "cutoff_hz": r["cutoff_hz"]}}) + "\n")
        old = ME.band_limited_speakers(t)
    new = B.blank_rule(recs)
    assert {k.split("/")[1]: tuple(v) for k, v in old.items()} == new == {"a": (7, 12)}
