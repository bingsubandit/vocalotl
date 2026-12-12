#!/usr/bin/env python3
"""LibriSpeech (CC BY 4.0, https://www.openslr.org/12) adapter. Subsets: dev-clean, test-clean, train-clean-100, ...
Streams the subset's tarball and keeps only this shard's speakers (nothing else is written to disk).
Meta: sex (F/M from SPEAKERS.TXT), subset. Usage: librispeech.py --subset dev-clean --shard 0 --shards 4 --work DIR [--root DIR]"""

import argparse, os, sys, tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

URL = (
    "https://openslr.elda.org/resources/12/{subset}.tar.gz"
)  # OpenSLR mirror, as crates/align/train/fetch_data.sh


def iter_members(args):
    """Yields (speaker, chapter, name, bytes) for every flac and (speaker, chapter, 'TRANS', text lines) per chapter, from the tarball or a local root."""
    if args.root:
        base = os.path.join(args.root, args.subset)
        for spk in sorted(os.listdir(base)):
            for ch in sorted(os.listdir(os.path.join(base, spk))):
                d = os.path.join(base, spk, ch)
                for fn in sorted(os.listdir(d)):
                    yield spk, ch, fn, open(os.path.join(d, fn), "rb").read()
        return
    resp = common.open_url(URL.format(subset=args.subset))
    with tarfile.open(fileobj=resp, mode="r|gz") as tf:
        for m in tf:
            if not m.isfile():
                continue
            parts = m.name.split("/")  # LibriSpeech/<subset>/<spk>/<chapter>/<file>
            if len(parts) == 5:
                yield parts[2], parts[3], parts[4], tf.extractfile(m).read()


def speakers_table(args):
    """SPEAKERS.TXT: 'ID | SEX | SUBSET | MINUTES | NAME'."""
    txt = None
    if args.root and os.path.exists(os.path.join(args.root, "SPEAKERS.TXT")):
        txt = open(os.path.join(args.root, "SPEAKERS.TXT"), encoding="utf-8").read()
    else:
        txt = (
            common.open_url("https://openslr.elda.org/resources/12/SPEAKERS.TXT")
            .read()
            .decode("utf-8", "replace")
        )
    out = {}
    for l in txt.splitlines():
        if l.startswith(";") or "|" not in l:
            continue
        f = [x.strip() for x in l.split("|")]
        out[f[0]] = {"sex": f[1], "subset": f[2]}
    return out


def main():
    args = common.add_common_args(argparse.ArgumentParser()).parse_args()
    table = speakers_table(args)
    all_spk = [s for s, v in table.items() if v["subset"] == args.subset]
    keep = set(
        common.pick_speakers(all_spk, args.shard, args.shards, args.limit_speakers)
    )
    man = common.Manifest(args.work)
    trans = {}
    pending = {}
    for spk, ch, name, data in iter_members(args):
        if spk not in keep:
            continue
        if name.endswith(".trans.txt"):
            trans[(spk, ch)] = dict(
                l.split(" ", 1) for l in data.decode("utf-8").splitlines() if " " in l
            )
        elif name.endswith(".flac"):
            pending.setdefault((spk, ch), []).append((name[:-5], data))
        if (spk, ch) in trans and (spk, ch) in pending:  # a chapter's transcript file may come before or after its audio
            pass
    for (spk, ch), items in sorted(pending.items()):
        t = trans.get((spk, ch), {})
        for utt, data in sorted(items):
            if utt in t:
                man.add(
                    "librispeech",
                    spk,
                    utt,
                    data,
                    "flac",
                    t[utt],
                    {"sex": table[spk]["sex"], "subset": args.subset},
                )
    man.close()


if __name__ == "__main__":
    main()
