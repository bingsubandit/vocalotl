"""Recompute test 6 (PTMV, descriptive) with the frozen scoring and write the report ONLY to a folder outside the checkout.
Why: the score-once report of test 6 lives outside the repository (the PTMV terms; score_locked.test6 writes it to --ptmv-out) and must reach the private
data release ext-ptmv without passing through any public place. score-locked refuses a second run (marker results/locked/test6_ptmv.done.json), so this
separate entry point calls the same frozen `score_locked.test6` on the same cue file. It changes no marker, writes no file inside the checkout, creates
the report exclusively, and prints only the sha256 of the report, never its content.
  M3_LOCKED_OK=1 PYTHONPATH=bench python3 -m m3.ptmv_recompute --ptmv-cues FILE --out DIR_OUTSIDE_THE_CHECKOUT
Needs the marker of the first (real) scoring, with the same FROZEN.json sha256, and the whole G2 guard (score_locked.Frozen)."""
import argparse
import hashlib
import json
import os
import sys

from . import data, score_locked
from .run import load_cfg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ptmv-cues", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    paths = data.Paths()
    if not score_locked._outside_repo(paths, a.out):
        raise ValueError("--out must be outside the checkout")
    target = os.path.join(a.out, "test6_ptmv.txt")
    if os.path.exists(target):
        raise score_locked.ScoreOnceError("a report already exists in --out")
    marker = json.load(open(score_locked.report_path(paths, "6")))  # raises if test 6 was never scored: this tool does not score for the first time
    fz = score_locked.Frozen(paths, load_cfg(paths))
    if marker["frozen_sha256"] != fz.sha:
        raise ValueError("FROZEN.json differs from the one of the original scoring")
    text = score_locked.test6(fz, argparse.Namespace(ptmv_cues=a.ptmv_cues))
    os.makedirs(a.out, exist_ok=True)
    score_locked.write_once(target, text)
    print("test 6 recomputed; report sha256 %s (content not printed)" % hashlib.sha256(text.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
