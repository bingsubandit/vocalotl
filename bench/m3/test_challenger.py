"""Tests for bench/m3/challenger.py. Run: python3 -I bench/m3/test_challenger.py (or pytest bench/m3). Synthetic data only."""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402

from m3 import challenger, data, metrics  # noqa: E402
from m3.test_m3 import CFG, Env, make_tree  # noqa: E402


def _line(c, s, n, v):
    return json.dumps({"corpus": c, "speaker": s, "n_utts": n, "embedding": [float(x) for x in v]})


def test_merge_weights_a_repeated_speaker_by_utterance_count():
    root = tempfile.mkdtemp()
    try:
        a, b = os.path.join(root, "a.jsonl"), os.path.join(root, "b.jsonl")
        open(a, "w").write(_line("commonvoice", "x", 20, np.full(192, 1.0)) + "\n" + _line("commonvoice", "y", 3, np.zeros(192)) + "\n")
        open(b, "w").write(_line("commonvoice", "x", 5, np.full(192, 6.0)) + "\n" + _line("vctk", "p1", 2, np.ones(192)) + "\n")
        out = os.path.join(root, "out")
        res = challenger.merge_shards([a, b], out, "vT")
        assert res == {"commonvoice": (2, 1), "vctk": (1, 0)}, res
        rows = [json.loads(l) for l in open(os.path.join(out, "commonvoice.embeddings.vT.jsonl"))]
        assert [r["speaker"] for r in rows] == ["x", "y"] and rows[0]["n_utts"] == 25
        assert abs(rows[0]["embedding"][0] - (20 * 1 + 5 * 6) / 25) < 1e-4
    finally:
        shutil.rmtree(root)


def test_head_separates_and_choose_lambda_uses_training_folds_only():
    rng = np.random.default_rng(0)
    n = 400
    y = (rng.random(n) < 0.3).astype(int)
    X = rng.normal(size=(n, 192))
    X[:, 0] += 2.0 * y
    folds = np.array([str(i % 4) for i in range(n)])
    lam, score = challenger.choose_lambda(X, y, folds)
    assert lam in challenger.LAMBDAS and set(score) == set(challenger.LAMBDAS)
    m = challenger.fit_head(X, y, lam)
    p = challenger.predict_head(m, X)
    assert metrics.auc(y, p) > 0.9 and np.all((p > 0) & (p < 1))
    # class weights: the prior is 0.5, so a feature-free fit predicts 0.5 whatever the class balance
    m0 = challenger.fit_head(rng.normal(size=(n, 192)) * 0, y, 1.0)
    assert abs(challenger.predict_head(m0, np.zeros((1, 192)))[0] - 0.5) < 1e-6


def test_dev_report_reads_dev_folds_only_and_offers_no_locked_path():
    root = tempfile.mkdtemp()
    try:
        p = make_tree(root)
        ed = os.path.join(root, "emb")
        os.makedirs(ed)
        rng = np.random.default_rng(1)
        ids = {"librispeech": ["10", "11", "12", "13"], "vctk": ["p1", "p2"], "commonvoice": ["aa", "bb", "cc"]}
        for c, l in ids.items():
            with open(os.path.join(ed, "%s.embeddings.vT.jsonl" % c), "w") as f:
                for s in l:
                    f.write(_line(c, s, 20, rng.normal(size=192)) + "\n")
        p.embeddings = ed
        with Env(None):
            df, X, missing = challenger.load_frame("vT", p, CFG)
        assert missing == [] and sorted(df["speaker"]) == ["10", "11", "aa", "cc", "p1"]  # no test (12, p2, bb), no excluded (13)
        assert X.shape == (5, 192)
        # the dev commands offer no locked path: load_frame reads dev folds only, and the CLI has no --locked
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "challenger.py")).read()
        assert "--locked" not in src and "locked=True" not in src.split("def main")[1]
    finally:
        shutil.rmtree(root)


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   ", name)
            except Exception:  # noqa: BLE001
                fails += 1
                import traceback

                print("FAIL ", name)
                traceback.print_exc()
    print("%d failed" % fails)
    sys.exit(1 if fails else 0)
