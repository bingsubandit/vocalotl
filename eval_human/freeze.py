"""Writes eval_human/FROZEN.json: sha256 of the scorer, converters, workflow-independent runner, MFA script, the training-side modules the evaluation imports,
the shipped model and the decoder parameter files. Run after the unit tests pass and before the pre-registration is committed.
`python3 eval_human/freeze.py --check` (also run by the workflow before scoring) fails if anything changed.
`--check --except PATH ...` leaves the named files out of the check (mfa-labels.yml: a retrained align.bin scored with everything else frozen)."""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FILES = [
    "eval_human/phones.py",
    "eval_human/labels.py",
    "eval_human/matching.py",
    "eval_human/stats.py",
    "eval_human/run_eval.py",
    "eval_human/run_mfa.sh",
    "eval_human/fetch.sh",
    "eval_human/UTTERANCES.txt",
    "eval_human/tests/test_scorer.py",
    "eval_human/tests/synth.py",
    "crates/align/train/common.py",
    "crates/align/train/score.py",
    "crates/align/train/evalsets.py",
    "crates/align/train/augment.py",
    "crates/align/train/codec.py",
    "crates/align/train/pools.py",
    "crates/align/train/prep_pools.py",
    "crates/align/train/classes.json",
    "crates/align/results/dev/strict_params.txt",
    "crates/align/results/dev/robust_params.txt",
    "crates/align/models/align.bin",
    "crates/align/data/eval_utterances_m0.json",
]


def current():
    return {
        f: hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest()
        for f in FILES
    }


if __name__ == "__main__":
    p = os.path.join(HERE, "FROZEN.json")
    cur = current()
    if "--check" in sys.argv:
        old = json.load(open(p))
        skip = set(sys.argv[sys.argv.index("--except") + 1:]) if "--except" in sys.argv else set()
        bad = [k for k in cur if k not in skip and old.get(k) != cur[k]]
        if skip:
            print("not checked: %s" % sorted(skip))
        print("FROZEN OK" if not bad else "CHANGED: %s" % bad)
        sys.exit(1 if bad else 0)
    json.dump(cur, open(p, "w"), indent=1)
    print(json.dumps(cur, indent=1))
