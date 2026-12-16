#!/usr/bin/env python3
"""Command line. Dev only by default.

  python3 bench/m3/run.py dev    --version v21 [--workers 4] [--out FILE]
  python3 bench/m3/run.py freeze --version v3     (fits the core and the voice-quality ablation model; see model.vq_config)
  python3 bench/m3/run.py score-locked --version v3 --locked     (also needs M3_LOCKED_OK=1 and a matching FROZEN.json; not run in dev)
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from m3 import data, evaluate, features, freeze, metrics  # noqa: E402
from m3.model import Model, vq_config  # noqa: E402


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
    ap.add_argument("--cues", help="folder of <corpus>.speakers.<version>.jsonl (default data/cues); dev and freeze only")
    ap.add_argument("--locked", action="store_true", help="read the locked fold (guarded; score-locked only)")
    a = ap.parse_args(argv)
    paths = paths or data.Paths()
    if a.cues:
        paths.cues = a.cues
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
        print(evaluate.block("locked fold, core", s))
        print("  LibriTTS-P graded check, core (Spearman of P(F) with the listener femininity sum):")
        print("\n".join(evaluate.graded_lines(evaluate.graded_check(df, pr))))
        pv = os.path.join(paths.m3, freeze.PARAMS_VQ_NAME)
        if os.path.exists(pv):  # the voice-quality ablation is scored beside the core (decided on EARS, plan 106)
            with open(pv) as f:
                mv = Model.from_dict(vq_config(cfg), json.load(f))
            prv = mv.predict(df)
            print(evaluate.block("locked fold, core + voice quality", evaluate._sum(df, prv)))
            print("  LibriTTS-P graded check, core + voice quality:")
            print("\n".join(evaluate.graded_lines(evaluate.graded_check(df, prv))))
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
        model_vq = fit_model(df, vq_config(cfg), workers=a.workers)
        h = freeze.freeze(paths, model, a.version, inputs, model_vq=model_vq)
        print(json.dumps(h, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
