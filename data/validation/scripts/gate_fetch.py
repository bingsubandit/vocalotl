#!/usr/bin/env python3
"""Fetch for the F0-gating check (workflow f0-gate.yml): the utterances of data/validation/selection_f0.v1.tsv (as audio_shard.py fetch does) plus up to
MAX_EXTRA utterances of each extra dev speaker that the F0-refresh selection does not hold (item (b) of docs/research/f0-gating-hum.md names
dev speaker 815). Only DEV speakers are fetched: an extra speaker of the test fold is refused. Writes W/manifest_full.tsv and W/selected.tsv
(roles full,praat for the first 30 utterances by hash order, full otherwise), the files `vocalotl-cues` and `audio_shard.py praat-pool` read.
  gate_fetch.py --subset S --shard K --shards N --work W --selection selection_f0.v1.tsv [--extra 815,...]"""

import argparse, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
import vcommon as V

MAX_EXTRA = 120
N_PRAAT = 30


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--work", required=True)
    ap.add_argument("--selection", required=True)
    ap.add_argument("--extra", default="")
    a = ap.parse_args()
    import common, librispeech

    splits = V.load_splits()
    extra = {s for s in a.extra.split(",") if s}
    for s in extra:
        if not V.is_dev(splits.get(("librispeech", s))):
            sys.exit(
                f"extra speaker {s} is not a dev speaker: refused (honest evaluation)"
            )
    sel = {}
    with open(a.selection) as f:
        next(f)
        for l in f:
            c, s, u, fo, roles = l.rstrip("\n").split("\t")
            if c == "librispeech":
                sel[(s, u)] = (fo, set(roles.split(",")))
    os.makedirs(a.work, exist_ok=True)
    man = common.Manifest(a.work)
    n_extra = {}
    kept = []
    args = argparse.Namespace(
        subset=a.subset, shard=a.shard, shards=a.shards, work=a.work
    )
    pool = {}  # extra speaker -> [(hash, utt, text, bytes)] kept to the cap by hash order
    for r in librispeech.iter_hf(args):
        spk, utt = str(r["speaker_id"]), r["id"]
        if (spk, utt) in sel:
            man.add("librispeech", spk, utt, r["audio"]["bytes"], "flac", r["text"], {})
            kept.append((spk, utt))
        elif spk in extra:
            pool.setdefault(spk, []).append(
                (V.hkey("gate", utt), utt, r["text"], r["audio"]["bytes"])
            )
    for spk, items in pool.items():
        items.sort()
        for _, utt, text, b in items[:MAX_EXTRA]:
            man.add("librispeech", spk, utt, b, "flac", text, {})
            kept.append((spk, utt))
            n_extra[spk] = n_extra.get(spk, 0) + 1
    man.close()
    lines = {}
    for l in open(os.path.join(a.work, "manifest.tsv"), encoding="utf-8"):
        f = l.rstrip("\n").split("\t")
        lines[(f[1], f[2])] = f
    rank = {}
    for spk, utt in lines:
        rank.setdefault(spk, []).append((V.hkey("gatepraat", utt), utt))
    first = {spk: {u for _, u in sorted(v)[:N_PRAAT]} for spk, v in rank.items()}
    with (
        open(os.path.join(a.work, "selected.tsv"), "w") as sf,
        open(os.path.join(a.work, "manifest_full.tsv"), "w") as mf,
    ):
        for (spk, utt), f in lines.items():
            if (spk, utt) in sel:
                fold, roles = sel[(spk, utt)]
            else:
                fold = str(splits[("librispeech", spk)]["fold"])
                roles = {"full"} | ({"praat"} if utt in first[spk] else set())
            sf.write(
                "\t".join(
                    ["librispeech", spk, utt, fold, ",".join(sorted(roles)), f[3]]
                )
                + "\n"
            )
            if "full" in roles:
                mf.write("\t".join(f[:5]) + "\n")
    print(f"kept {len(lines)} utterances; extra: {n_extra}")


if __name__ == "__main__":
    main()
