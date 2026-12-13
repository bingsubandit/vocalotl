import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_splits as M


def rec(spk, fold):
    return {"corpus": "librispeech", "speaker": spk, "fold": fold}


def test_group_straddling_test_goes_to_lowest_dev_fold():
    res = [rec("a", "test"), rec("b", 3), rec("c", 1), rec("d", 4)]
    M.apply_groups(res, [["librispeech/a", "librispeech/b", "librispeech/c"]], set())
    assert [r["fold"] for r in res] == [1, 1, 1, 4]
    assert res[0]["fold_before"] == "test" and "fold_before" not in res[2]


def test_group_inside_test_stays_and_excluded_is_removed_first():
    res = [rec("a", "test"), rec("b", "test"), rec("c", 2), rec("d", 0)]
    M.apply_groups(
        res,
        [["librispeech/a", "librispeech/b"], ["librispeech/c", "librispeech/d"]],
        {"librispeech/d"},
    )
    assert [r["fold"] for r in res] == ["test", "test", 2, "excluded"]


def test_committed_split_is_consistent():
    d = json.load(open(os.path.join(HERE, "m3_speakers.json")))
    g = json.load(open(os.path.join(HERE, "../validation/groups.json")))["groups"]
    e = json.load(open(os.path.join(HERE, "../validation/exclusions.json")))["speakers"]
    fold = {f"{x['corpus']}/{x['speaker']}": x["fold"] for x in d["speakers"]}
    assert all(fold[k] == "excluded" for k in e)
    for grp in g:
        folds = {fold[k] for k in grp if fold[k] != "excluded"}
        assert len(folds) <= 1, (
            grp,
            folds,
        )  # a duplicate group never straddles folds or the test fold
    assert not any(x["touched"] and x["fold"] == "test" for x in d["speakers"])
    assert not any(x["disputed"] and x["fold"] == "test" for x in d["speakers"])


def test_multivoice_ids_excluded_and_r1_fields_present():
    d = json.load(open(os.path.join(HERE, "m3_speakers.json")))
    e = json.load(open(os.path.join(HERE, "../validation/exclusions.json")))["speakers"]
    ids = "4455 6032 3546 2262 8097 1734 3793 8295 157".split()
    assert all(e[f"librispeech/{i}"]["reason"] == "LibriTTS-P multi-voice" for i in ids)
    assert all(
        "perceived_ltp" in x and x["perceived_owner"] is None for x in d["speakers"]
    )
