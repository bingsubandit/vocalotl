import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../scripts"))
import cv_r3 as R

S = lambda *x: set(x)
F, M = "female_feminine", "male_masculine"


def test_r3_counts_and_drops():
    per = {
        "af": {"a": S(F), "b": S(F), "w": S(F)},  # w also in am: both filtered, equal labels
        "am": {"c": S(M), "w": S(F), "x": S(M)},  # x also in br with another label
        "br": {"x": S(F), "d": S(F, M), "e": S(M), "a": S(F)},  # d changes label within the subset; a is in af and br with the same label (kept)
    }
    drop, counts, totals = R.r3(per, ["af", "am"])
    assert drop == {"w", "x", "d"}
    assert (
        counts["af"]["dropped_by_r3"] == 1
        and counts["af"]["in_both_gender_filtered_subsets"] == 1
    )
    assert counts["am"]["label_conflict_across_subsets"] == 1  # x
    assert counts["br"]["label_changes_within_subset"] == 1
    assert totals["clients_unique"] == 7 and totals["kept_by_r3"] == 4
    assert totals["in_both_filtered_with_equal_labels"] == 1  # w


def test_labels_by_client_hashes_ids_and_keeps_label_sets():
    rows = [
        {"client_id": "c1", "gender": F},
        {"client_id": "c1", "gender": ""},
        {"client_id": "c2", "gender": M},
    ]
    m = R.labels_by_client(rows)
    assert len(m) == 2 and all(len(k) == 16 for k in m) and "c1" not in m
    assert sorted(len(v) for v in m.values()) == [1, 2]


def test_adapter_reads_a_drop_list(tmp_path):
    sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
    import commonvoice as cv

    p = tmp_path / "d.json"
    p.write_text(json.dumps({"sids": ["aa", "bb"]}))
    assert cv.load_drop(str(p)) == ["aa", "bb"] and cv.load_drop("") == []
