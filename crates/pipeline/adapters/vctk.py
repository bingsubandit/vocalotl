#!/usr/bin/env python3
"""VCTK 0.92 (CC BY 4.0, https://datashare.ed.ac.uk/handle/10283/3443) adapter. Reads single members of the 11.7 GB zip
over HTTP range requests, so a shard downloads only its own speakers (mic1 FLAC, 48 kHz, silence trimmed; the
trimming leaves little silence, so the SNR estimate is often null). Subset: 'all' (the only one). Meta: sex, accent, age.
Usage: vctk.py --subset all --shard 0 --shards 4 --work DIR [--root EXTRACTED_VCTK_DIR]"""

import argparse, os, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

URL = "https://datashare.ed.ac.uk/bitstream/handle/10283/3443/VCTK-Corpus-0.92.zip"


class Source:
    def __init__(self, root):
        self.root = root
        self.z = None if root else zipfile.ZipFile(common.RangeFile(URL))
        self.names = None if root else self.z.namelist()

    def read(self, name):
        if self.root:
            return open(os.path.join(self.root, name), "rb").read()
        return self.z.read(name)

    def exists(self, name):
        return (
            os.path.exists(os.path.join(self.root, name))
            if self.root
            else name in self.nameset
        )

    def utts(self, spk):
        pre = f"wav48_silence_trimmed/{spk}/"
        if self.root:
            d = os.path.join(self.root, pre)
            return sorted(
                f[: -len("_mic1.flac")]
                for f in os.listdir(d)
                if f.endswith("_mic1.flac")
            )
        return sorted(
            n[len(pre) : -len("_mic1.flac")]
            for n in self.names
            if n.startswith(pre) and n.endswith("_mic1.flac")
        )


def main():
    args = common.add_common_args(argparse.ArgumentParser()).parse_args()
    src = Source(args.root)
    if src.names is not None:
        src.nameset = set(src.names)
    info = {}
    for l in src.read("speaker-info.txt").decode("utf-8").splitlines()[1:]:
        f = l.split()
        if len(f) >= 3:
            info[f[0]] = {
                "age": f[1],
                "sex": f[2],
                "sex_src": "speaker-info.txt",
                "accent": f[3] if len(f) > 3 else "",
            }
    keep = common.pick_speakers(
        info.keys(), args.shard, args.shards, args.limit_speakers
    )
    man = common.Manifest(args.work)
    for spk in keep:
        for utt in src.utts(spk):
            tn = f"txt/{spk}/{utt}.txt"
            if not src.exists(tn):
                continue
            text = src.read(tn).decode("utf-8").strip()
            man.add(
                "vctk",
                spk,
                utt,
                src.read(f"wav48_silence_trimmed/{spk}/{utt}_mic1.flac"),
                "flac",
                text,
                info[spk],
            )
    man.close()


if __name__ == "__main__":
    main()
