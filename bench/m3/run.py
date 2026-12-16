#!/usr/bin/env python3
"""Command line. Dev only by default.

  python3 bench/m3/run.py dev    --version v21 [--workers 4] [--out FILE]
  python3 bench/m3/run.py freeze --version v3
  python3 bench/m3/run.py score-locked --version v3 --locked     (also needs M3_LOCKED_OK=1 and a matching FROZEN.json; not run in dev)
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from m3 import data, evaluate, features, freeze, metrics  # noqa: E402
from m3.model import Model  # noqa: E402


def load_cfg(paths):
    with open(os.path.join(paths.m3, freeze.CONFIG_NAME)) as f:
        return json.load(f)


def input_hashes(paths, version):
    h = {}
    for c in ("librispeech", "vctk", "commonvoice"):
        h["cues/%s.%s" % (c, version)] = freeze.sha256_file(os.path.join(paths.cues, "%s.speakers.%s.jsonl" % (c, version)))
    for fn in sorted(set(data.SPLIT_FILES.values())):
        h["splits/" + fn] = freeze.sha256_file(os.path.join(paths.splits, fn))
    return h


def main(argv=None, paths=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["dev", "freeze", "score-locked"])
    ap.add_argument("--version", required=True, help="cue table version, e.g. v21 or v3")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out")
    ap.add_argument("--locked", action="store_true", help="read the locked fold (guarded; score-locked only)")
    a = ap.parse_args(argv)
    paths = paths or data.Paths()
    cfg = load_cfg(paths)
    if a.cmd != "score-locked" and a.locked:
        ap.error("--locked is only accepted by score-locked")
    if a.cmd == "score-locked":
        rows = data.load_rows(a.version, locked=a.locked, paths=paths)  # raises LockedDataError unless fully authorised
        df = features.build_features(rows, cfg)
        with open(os.path.join(paths.m3, freeze.PARAMS_NAME)) as f:
            model = Model.from_dict(cfg, json.load(f))
        pr = model.predict(df)
        s = evaluate._sum(df, pr)
        print(evaluate.block("locked fold", s))
        return 0
    rows = data.load_rows(a.version, locked=False, paths=paths)
    df = features.build_features(rows, cfg)
    inputs = input_hashes(paths, a.version)
    if a.cmd == "dev":
        text, _ = evaluate.dev_report(df, cfg, a.version, a.workers, log=lambda m: print(m, file=sys.stderr), hashes=inputs)
        if a.out:
            with open(a.out, "w") as f:
                f.write(text)
        print(text)
    else:
        from m3.model import fit_model

        model = fit_model(df, cfg, workers=a.workers)
        h = freeze.freeze(paths, model, a.version, inputs)
        print(json.dumps(h, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
