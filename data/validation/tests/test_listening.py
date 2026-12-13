import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../listening"))
import score as S
import select_items as L

ITEMS = os.path.join(HERE, "../listening/items.v1.json")


def speakers(n=60):
    out = {}
    for i in range(n):
        f = i % 2 == 0
        out[f"librispeech/{i}"] = {
            "label": "F" if f else "M",
            "f0": (210 if f else 110) * (1 + 0.01 * (i % 7)),
            "scale": (1.1 if f else 0.92) * (1 + 0.003 * (i % 5)),
            "libritts_p": "none" if i % 10 == 0 else ("F" if f else "M"),
            "corpus": "librispeech",
        }
    # a female label on a clearly male voice, and the reverse
    out["librispeech/900"] = {
        "label": "F",
        "f0": 100.0,
        "scale": 0.9,
        "libritts_p": "F",
        "corpus": "librispeech",
    }
    out["librispeech/901"] = {
        "label": "M",
        "f0": 230.0,
        "scale": 1.12,
        "libritts_p": "M",
        "corpus": "librispeech",
    }
    return out


def test_posterior_flags_cue_outliers_only():
    post = L.own_label_posterior(speakers())
    assert post["librispeech/900"] < 0.05 and post["librispeech/901"] < 0.05
    assert sum(p < 0.05 for p in post.values()) == 2


def test_selection_is_deterministic_and_has_the_groups():
    a, _ = L.select_speakers(speakers())
    b, _ = L.select_speakers(dict(reversed(list(speakers().items()))))
    assert a == b
    cue = {k for k, g in a.items() if "cue" in g}
    nolabel = {k for k, g in a.items() if "nolabel" in g}
    control = {k for k, g in a.items() if "control" in g}
    assert cue == {"librispeech/900", "librispeech/901"}
    assert nolabel == {f"librispeech/{i}" for i in range(0, 60, 10)}
    assert len(control) == len(cue | nolabel)
    assert not control & (cue | nolabel)


def test_repeat_share_and_determinism():
    keys = [f"k{i}" for i in range(50)]
    r = L.repeats(keys)
    assert len(r) == 10 and r == L.repeats(list(reversed(keys)))


def utts(rows):
    return [
        {"utt": u, "group": "c", "idx": i, "snr": s, "dur": d} for u, i, s, d in rows
    ]


def test_utterance_avoids_the_map_clip_and_targets_10_s():
    u = utts(
        [("a-1", 1, 30, 14), ("a-2", 2, 30, 9.5), ("a-3", 3, 30, 4), ("a-4", 4, 5, 10)]
    )
    w = L.choose(u, set())
    assert [i["utt"] for i in w] == [
        "a-2"
    ]  # 9.5 s: closest to 10 s; a-4 is too noisy (SNR 5 < median 30 - 3 dB)
    assert "a-2" not in [i["utt"] for i in L.choose(u, {"a-2"})]


def test_short_utterances_are_joined_when_closer_to_10_s():
    u = utts([("p-1", 1, 30, 4), ("p-2", 2, 30, 4), ("p-3", 3, 30, 4)])
    w = L.choose(u, set())
    assert [i["utt"] for i in w] == [
        "p-1",
        "p-2",
    ]  # 8.3 s; three would be 12.6 s, over the limit


def test_committed_items_are_dev_only_and_blinded_ids():
    d = json.load(open(ITEMS))
    split = {
        f"{s['corpus']}/{s['speaker']}": s["fold"]
        for s in json.load(open(os.path.join(HERE, "../../splits/m3_speakers.json")))[
            "speakers"
        ]
    }
    excl = set(json.load(open(os.path.join(HERE, "../exclusions.json")))["speakers"])
    for it in d["items"]:
        assert (
            split[it["speaker"]] not in ("test", "excluded")
            and it["speaker"] not in excl
        )
        assert it["speaker"].split("/")[0] in ("librispeech", "vctk")
    ids = [i["id"] for i in d["items"]]
    assert len(set(ids)) == len(ids)
    for it in d["items"]:
        if "repeat_of" in it:
            assert it["audio"] == it["repeat_of"] and it["id"] != it["audio"]


def test_icc_known_values():
    # identical ratings: perfect reliability
    assert S.icc([(1, 1), (2, 2), (3, 3), (-1, -1)])[0] == 1.0
    # a constant offset between occasions lowers absolute agreement (2,1) but not consistency (3,1)
    i21, i31 = S.icc([(1, 2), (2, 3), (3, 4), (-1, 0)])
    assert i31 == 1.0 and i21 < 1.0
    # hand-computed: pairs (1,2),(3,3),(5,4): row means 1.5, 3, 4.5 -> MSR 4.5; column means equal -> MSC 0; residual SS 1 on 2 df -> MSE 0.5
    # ICC(3,1) = (4.5 - 0.5) / (4.5 + 0.5) = 0.8; ICC(2,1) has the same value as MSC = MSE correction vanishes only when MSC = MSE: here (4 / 4.5+0.5+2*(0-0.5)/3)
    i21, i31 = S.icc([(1, 2), (3, 3), (5, 4)])
    assert abs(i31 - 0.8) < 1e-9
    assert abs(i21 - 4 / (4.5 + 0.5 + 2 * (0 - 0.5) / 3)) < 1e-9


def mk_items():
    its = []
    for spk, lab, groups in [
        ("librispeech/1", "F", ["control"]),
        ("librispeech/2", "M", ["control"]),
        ("librispeech/3", "F", ["cue"]),
        ("librispeech/4", "M", ["cue"]),
        ("librispeech/5", "F", ["cue"]),
        ("librispeech/6", "M", ["nolabel"]),
        ("librispeech/7", "M", ["control"]),
    ]:
        n = spk.split("/")[1]
        its.append(
            {
                "id": f"i{n}",
                "audio": f"i{n}",
                "speaker": spk,
                "label": lab,
                "groups": groups,
            }
        )
    its.append(
        {
            "id": "r3",
            "audio": "i3",
            "speaker": "librispeech/3",
            "label": "F",
            "groups": ["cue", "repeat"],
            "repeat_of": "i3",
        }
    )
    its.append(
        {
            "id": "r4",
            "audio": "i4",
            "speaker": "librispeech/4",
            "label": "M",
            "groups": ["cue", "repeat"],
            "repeat_of": "i4",
        }
    )
    its.append(
        {
            "id": "r5",
            "audio": "i5",
            "speaker": "librispeech/5",
            "label": "F",
            "groups": ["cue", "repeat"],
            "repeat_of": "i5",
        }
    )
    return {"items": its}


def rate(d):
    return {
        k: {"item": k, "rating": v, "at": "2026-12-13T10:00:00Z"} for k, v in d.items()
    }


def test_exclusion_rule():
    r = rate(
        {
            "i1": 2,  # F control, feminine: agrees
            "i2": 0,  # M control, neutral: on the midpoint
            "i7": 1,  # M control, feminine: opposite, single rating -> proposed
            "i3": -2,
            "r3": -3,  # F, masculine twice -> proposed
            "i4": 2,
            "r4": -1,  # M: one opposite, one agreeing -> not proposed
            "i5": -2,
            "r5": "unsure",  # F: second rating is can't tell -> never excludes
            "i6": "multi",  # more than one voice -> proposed
        }
    )
    out = S.score(mk_items(), r)
    p = out["proposed_exclusions"]
    assert sorted(p) == ["librispeech/3", "librispeech/6", "librispeech/7"]
    assert p["librispeech/6"]["why"] == "more than one voice"
    assert p["librispeech/3"]["why"].endswith("both ratings")
    c = out["controls"]
    assert (c["n"], c["agree"], c["opposite"], c["neutral"]) == (3, 1, 1, 1)
    assert (
        out["test_retest"]["repeated_items"] == 3
        and out["unsure"] == 1
        and out["multi"] == 1
    )


def test_single_unsure_never_excludes_and_unrated_is_ignored():
    out = S.score(mk_items(), rate({"i7": "unsure", "i1": -3}))
    assert sorted(out["proposed_exclusions"]) == ["librispeech/1"]


def test_cli_roundtrip(tmp_path):
    f = tmp_path / "r.json"
    f.write_text(
        json.dumps(
            {"ratings": [{"item": "i1", "rating": -3, "at": "2026-12-13T10:00:00Z"}]}
        )
    )
    g = tmp_path / "items.json"
    g.write_text(json.dumps(mk_items()))
    o = subprocess.run(
        [
            sys.executable,
            "-I",
            os.path.join(HERE, "../listening/score.py"),
            str(g),
            str(f),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(o.stdout)["proposed_exclusions"].keys() == {"librispeech/1"}
