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


def shard_of(spk, shards):
    """Speakers are split by number (speaker ids are integers), so no speaker list is needed while streaming."""
    return int(spk) % shards


def iter_members(args):
    """Yields (speaker, chapter, file name, bytes) for this shard's speakers, plus ('', '', 'SPEAKERS.TXT', bytes).
    From a local root (LibriSpeech/ folder) or by streaming the tarball (nothing else is written to disk)."""
    if args.root:
        yield "",
        "",
        "SPEAKERS.TXT",
        open(os.path.join(args.root, "SPEAKERS.TXT"), "rb").read(),
        base = os.path.join(args.root, args.subset)
        for spk in sorted(os.listdir(base)):
            if shard_of(spk, args.shards) != args.shard:
                continue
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
            if len(parts) == 2 and parts[1] == "SPEAKERS.TXT":
                yield "", "", "SPEAKERS.TXT", tf.extractfile(m).read()
            elif len(parts) == 5 and shard_of(parts[2], args.shards) == args.shard:
                yield parts[2], parts[3], parts[4], tf.extractfile(m).read()


def parse_speakers(txt):
    """SPEAKERS.TXT: 'ID | SEX | SUBSET | MINUTES | NAME'."""
    out = {}
    for l in txt.splitlines():
        if l.startswith(";") or "|" not in l:
            continue
        f = [x.strip() for x in l.split("|")]
        out[f[0]] = f[1]
    return out


def main():
    args = common.add_common_args(argparse.ArgumentParser()).parse_args()
    sex, trans, pending = {}, {}, {}
    # The shard's audio is held in memory until the stream ends (SPEAKERS.TXT may come late): use enough shards that a shard fits.
    for spk, ch, name, data in iter_members(args):
        if name == "SPEAKERS.TXT":
            sex = parse_speakers(data.decode("utf-8", "replace"))
        elif name.endswith(".trans.txt"):
            trans[(spk, ch)] = dict(
                l.split(" ", 1) for l in data.decode("utf-8").splitlines() if " " in l
            )
        elif name.endswith(".flac"):
            pending.setdefault(spk, {}).setdefault(ch, []).append((name[:-5], data))
    keep = common.pick_speakers(pending.keys(), 0, 1, args.limit_speakers)
    man = common.Manifest(args.work)
    for spk in keep:
        for ch, items in sorted(pending[spk].items()):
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
                        {"sex": sex.get(spk, "?"), "subset": args.subset},
                    )
    man.close()


if __name__ == "__main__":
    main()
