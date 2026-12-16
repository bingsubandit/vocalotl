"""Test of tools/cv_session_lists.py with a fake session table and fake splits (no data): python3 -I tools/test_cv_session_lists.py"""

import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../bench/real"))
import cv_session_lists as L
import draw_test_v3 as D


def h(k):
    return f"{k:016x}"


class T(unittest.TestCase):
    def fake(self):
        # (id, fold, label, subset, session sizes)
        spec = [
            (1, "0", "F", "sa", [12, 30]),  # dev, eligible
            (2, "3", "M", "sb", [11, 40, 12]),  # dev, eligible (two sessions of >= 12)
            (3, "2", "M", "sa", [12, 11]),  # one big session only
            (4, "1", "F", "sa", [50]),  # one session
            (5, "4", "M", "sa", [12, 12]),  # locked, eligible
            (6, "4", "F", "sb", [20, 20, 3]),  # locked, eligible, but in the test list
            (7, "4", "M", "sb", [20, 20]),  # locked, eligible
            (8, "4", "M", "sa", [20, 20]),  # excluded
            (9, "0", "M", "sa", [20, 20]),  # R3 dropped
            (10, "0", "O", "sa", [20, 20]),  # label O
            (11, "test", "M", "sa", [20, 20]),  # test fold: not used
            (12, "4", "F", "sa", []),  # no table row
            (13, "3", "F", "sb", [20, 20]),  # table row only for the other subset: no own-subset session table
        ]
        splits = {"speakers": [dict(corpus="commonvoice", speaker=h(i), fold=int(f) if f.isdigit() else f, label=l, subset=s) for i, f, l, s, _ in spec]}
        splits["speakers"].append(dict(corpus="librispeech", speaker=h(99), fold=0, label="F", subset="dev-clean"))
        table = "".join(f"{h(i)}\tcommon-voice-{s}\t{l}\t{k}\t{n}\n" for i, f, l, s, z in spec for k, n in enumerate(z) if i != 13)
        table += f"{h(13)}\tcommon-voice-sa\tF\t0\t30\n{h(13)}\tcommon-voice-sa\tF\t1\t30\n"
        return spec, splits, table

    def test_lists(self):
        spec, splits, table = self.fake()
        d = tempfile.mkdtemp()
        w = lambda n, s: (open(f"{d}/{n}", "w").write(s), f"{d}/{n}")[1]
        t = w("t.tsv", "speaker\tdataset\tlabel\tsession\tn_clips\n" + table)
        sp = w("splits.json", json.dumps(splits))
        ex = w("ex.json", json.dumps({"speakers": {f"commonvoice/{h(8)}": {}}}))
        r3 = w("r3.json", json.dumps({"sids": [h(9)]}))
        tl = w("tl.json", json.dumps({"sex": {h(6): "F"}}))
        L.main(["--table", t, "--splits", sp, "--exclusions", ex, "--drop-clients", r3, "--test-list", tl, "--out-dev", f"{d}/dev.txt", "--out-locked", f"{d}/x.locked.txt", "--counts", f"{d}/c.json"])
        self.assertEqual(open(f"{d}/dev.txt").read().splitlines(), [f"{h(1)}\tsa", f"{h(2)}\tsb"])
        self.assertEqual(open(f"{d}/x.locked.txt").read().splitlines(), [f"{h(5)}\tsa", f"{h(7)}\tsb"])
        c = json.load(open(f"{d}/c.json"))
        self.assertEqual((c["dev"], c["locked"]), (2, 2))
        self.assertEqual(c["by_rule"]["fold4/F/removed_test_list"], 1)
        self.assertEqual(c["by_rule"]["fold0/O/dropped_label"], 1)
        self.assertEqual(c["by_rule"]["fold0/M/dropped_excluded_or_r3"], 1)
        self.assertEqual(c["by_rule"]["fold4/M/dropped_excluded_or_r3"], 1)
        self.assertFalse([k for k in c["by_rule"] if k.startswith("foldtest")])
        # the locked name is enforced
        with self.assertRaises(SystemExit):
            L.main(["--table", t, "--splits", sp, "--exclusions", ex, "--drop-clients", r3, "--test-list", tl, "--out-dev", f"{d}/dev.txt", "--out-locked", f"{d}/plain.txt"])

    def test_same_eligibility_as_the_v3_draw(self):
        spec, splits, table = self.fake()
        d = tempfile.mkdtemp()
        open(f"{d}/t.tsv", "w").write(table)
        tab = L.read_table(f"{d}/t.tsv")
        excl = {h(8), h(9)}
        sess = {s: next(v for dsn, v in ds.items() if dsn.endswith("-" + next(x["subset"] for x in splits["speakers"] if x["speaker"] == s))) if any(dsn.endswith("-" + next(x["subset"] for x in splits["speakers"] if x["speaker"] == s)) for dsn in ds) else [] for s, ds in tab.items()}
        theirs = {lab: sorted(x["speaker"] for _, x in c) for lab, c in D.eligible_commonvoice(splits, sess, excl, 12).items()}
        _, locked, _ = L.build(tab, splits, excl, set())
        lab = {x["speaker"]: x["label"] for x in splits["speakers"]}
        mine = {k: sorted(s for s, _ in locked if lab[s] == k) for k in "FM"}
        self.assertEqual(mine, theirs)


if __name__ == "__main__":
    unittest.main()
