#!/usr/bin/env python3
"""Command line. Dev only by default.

  python3 bench/m3/run.py dev    --version v21 [--workers 4] [--out FILE]
  python3 bench/m3/run.py freeze --version v3 --emb-dir DIR [--cues DIR]
        fits the core, the voice-quality ablation model (model.vq_config) and the challenger head (ECAPA embedding, penalty 0.01 fixed) on all dev
        speakers and writes FROZEN.json (hashes of config, code, parameters and saa_frozen_list.json)
  python3 bench/m3/run.py score-locked --version v3 --locked --emb-dir DIR [--cues DIR] [--tests 1,2,3,6]
        --ears-cues P --ears-cues-highpitch P --ears-cues-lowpitch P [--ears-cues-all P] --ears-emb P --saa-cues P --saa-emb P --ptmv-cues FILE --ptmv-out DIR_OUTSIDE_THE_CHECKOUT
        also needs M3_LOCKED_OK=1 and a matching FROZEN.json; each report is written once (bench/m3/results/locked/); see score_locked.py
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from m3 import data, evaluate, features, freeze, metrics, score_locked  # noqa: E402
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
    for c in ("librispeech", "vctk", "commonvoice"):
        p = os.path.join(paths.embeddings, "%s.embeddings.%s.jsonl" % (c, version))
        if os.path.exists(p):
            h["embeddings/%s.%s" % (c, version)] = freeze.sha256_file(p)
    return h


def main(argv=None, paths=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["dev", "freeze", "score-locked"])
    ap.add_argument("--version", required=True, help="cue table version, e.g. v21 or v3")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out")
    ap.add_argument("--cues", help="folder of <corpus>.speakers.<version>.jsonl (default data/cues)")
    ap.add_argument("--emb-dir", help="folder of <corpus>.embeddings.<version>.jsonl (merged; default data/embeddings); freeze and score-locked")
    ap.add_argument("--locked", action="store_true", help="read the locked fold and the external sets (guarded; score-locked only)")
    ap.add_argument("--tests", default="1,2,3,6", help="score-locked: tests to run, in the pre-registered order 1 (locked fold), 2 (EARS), 3 (SAA), 6 (PTMV); 4 is a stub that refuses")
    ap.add_argument("--ears-cues", help="EARS REGULAR-style cue JSONL file(s) or a folder of downloaded artifacts cues-ears-rainbow-regular-*-m2 (primary view)")
    ap.add_argument("--ears-cues-highpitch", help="EARS high-pitch cue JSONL file(s) or folder of artifacts cues-ears-rainbow-highpitch-*-m2 (within-speaker change of P(F))")
    ap.add_argument("--ears-cues-lowpitch", help="EARS low-pitch cue JSONL file(s) or folder of artifacts cues-ears-rainbow-lowpitch-*-m2 (within-speaker change of P(F))")
    ap.add_argument("--ears-cues-all", help="optional: EARS all-seven-styles pooled cue JSONL file(s) or folder of the older artifacts cues-ears-rainbow-<k>of8-m2 (labelled sensitivity line only)")
    ap.add_argument("--ears-emb", help="EARS REGULAR-only embedding JSONL file(s) or folder of artifacts emb-ears-rainbow-regular-*")
    ap.add_argument("--saa-cues", help="SAA cue JSONL file(s) or folder of artifacts cues-saa-all-* (scale method 2)")
    ap.add_argument("--saa-emb", help="SAA embedding JSONL file(s) or folder of artifacts emb-saa-all-*")
    ap.add_argument("--ptmv-cues", help="PTMV cue JSONL (private release ext-ptmv)")
    ap.add_argument("--ptmv-out", help="folder OUTSIDE the checkout for the PTMV report (never printed)")
    a = ap.parse_args(argv)
    paths = paths or data.Paths()
    if a.cues:
        paths.cues = a.cues
    cfg = load_cfg(paths)
    if a.cmd != "score-locked" and a.locked:
        ap.error("--locked is only accepted by score-locked")
    if a.emb_dir:
        paths.embeddings = a.emb_dir
    if a.cmd == "score-locked":
        return score_locked.run_tests(paths, cfg, a)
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
        from m3 import challenger
        from m3.model import fit_model

        if not a.emb_dir:
            ap.error("freeze needs --emb-dir: the frozen package includes the challenger head")
        model = fit_model(df, cfg, workers=a.workers)
        model_vq = fit_model(df, vq_config(cfg), workers=a.workers)
        dfe, X, missing = challenger.load_frame(a.version, paths, cfg)  # dev folds only
        head = challenger.fit_frozen(dfe, X)  # penalty fixed at the dev choice; no inner tuning
        print("challenger head: %d dev speakers (%d without an embedding), penalty %g" % (len(dfe), len(missing), head["penalty"]), file=sys.stderr)
        h = freeze.freeze(paths, model, a.version, inputs, model_vq=model_vq, head=head)
        print(json.dumps(h, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
