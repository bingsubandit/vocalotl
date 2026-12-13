#!/usr/bin/env python3
"""Fetch for the synthetic hum experiment (workflow hum-sim.yml, docs/research/f0-gating-hum.md item (a)): N_SPEAKERS dev VCTK speakers chosen by seeded hash,
N_UTT utterances each (mic1, silence trimmed). Writes W/manifest.tsv (full speakers) and W/manifest_half.tsv (each speaker split into halves
`spk~A` and `spk~B` by hash order, for the split-half noise). DEV speakers only: a test-fold speaker is never selected.
  hum_sim_fetch.py --work W [--speakers 24] [--utts 16]"""

import argparse, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
import vcommon as V


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--speakers", type=int, default=24)
    ap.add_argument("--utts", type=int, default=16)
    a = ap.parse_args()
    import common, vctk

    splits = V.load_splits()
    dev = sorted(V.dev_speakers("vctk", splits), key=lambda s: V.hkey("humsim-spk", s))[
        : a.speakers
    ]
    src = vctk.Source("")
    src.nameset = set(src.names)
    os.makedirs(a.work, exist_ok=True)
    man = common.Manifest(a.work)
    for spk in dev:
        utts = [u for u in src.utts(spk) if src.exists(f"txt/{spk}/{u}.txt")]
        utts.sort(key=lambda u: V.hkey("humsim-utt", u))
        for u in utts[: a.utts]:
            text = src.read(f"txt/{spk}/{u}.txt").decode().strip()
            man.add(
                "vctk",
                spk,
                u,
                src.read(f"wav48_silence_trimmed/{spk}/{u}_mic1.flac"),
                "flac",
                text,
                {},
            )
    man.close()
    rows = [
        l.rstrip("\n").split("\t")
        for l in open(os.path.join(a.work, "manifest.tsv"), encoding="utf-8")
    ]
    by = {}
    for f in rows:
        by.setdefault(f[1], []).append(f)
    with open(os.path.join(a.work, "manifest_half.tsv"), "w") as mh:
        for spk, fs in by.items():
            fs.sort(key=lambda f: V.hkey("humsim-half", f[2]))
            for i, f in enumerate(fs):
                g = list(f[:5])
                g[1] = f"{spk}~{'AB'[i % 2]}"
                mh.write("\t".join(g) + "\n")
    print(f"{len(dev)} speakers, {len(rows)} utterances")


if __name__ == "__main__":
    main()
