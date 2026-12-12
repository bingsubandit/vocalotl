#!/usr/bin/env python3
"""Writes data/splits/rosters.tsv: every speaker of the fit-pool corpora known before extraction, with its label and source.
Columns: corpus, speaker, label (F/M), subset, label_src, libritts_p_sum, libritts_p_majority (F/M/tie/none).
Sources (metadata only, no audio): LibriSpeech SPEAKERS.TXT (head of the OpenSLR dev-clean tarball; the names column is dropped), VCTK 0.92 speaker-info.txt
(range read of the zip), LibriTTS-P df1_en.csv..df3_en.csv (github.com/line/LibriTTS-P, CC BY 4.0). Common Voice is added when its
adapter has run (speaker lists exist only then).
LibriTTS-P femininity: per annotator slightly/plain/very feminine = +1/+2/+3 (masculine negative), sum over the three annotators;
majority = sign of the sum (0 = tie, no row = none). No relabelling: the label column is the corpus label.
Usage: python3 -I fetch_rosters.py OUT.tsv   (needs network)"""

import io, os, re, sys, tarfile, urllib.request, zipfile

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "../../crates/pipeline/adapters"
    ),
)
import common

TTSP = "https://raw.githubusercontent.com/line/LibriTTS-P/main/data/df{}_en.csv"


def femininity(words):
    s = 0
    for w in words.split(","):
        m = re.fullmatch(r"\s*(slightly |very )?(feminine|masculine)\s*", w)
        if m:
            s += {"slightly ": 1, None: 2, "very ": 3}[m.group(1)] * (
                1 if m.group(2) == "feminine" else -1
            )
    return s


def libritts_p():
    tot = {}
    for k in (1, 2, 3):
        for l in common.open_url(TTSP.format(k)).read().decode("utf-8").splitlines():
            if "|" in l:
                spk, words = l.split("|", 1)
                tot[spk.strip()] = tot.get(spk.strip(), 0) + femininity(words)
    return tot


def librispeech():
    resp = common.open_url("https://openslr.elda.org/resources/12/dev-clean.tar.gz")
    with tarfile.open(fileobj=resp, mode="r|gz") as tf:
        for m in tf:
            if m.name.endswith("SPEAKERS.TXT"):
                txt = tf.extractfile(m).read().decode("utf-8", "replace")
                break
    out = []
    for l in txt.splitlines():
        if l.startswith(";") or "|" not in l:
            continue
        f = [x.strip() for x in l.split("|")]
        out.append((f[0], f[1], f[2]))
    return out


def vctk():
    z = zipfile.ZipFile(
        common.RangeFile(
            "https://datashare.ed.ac.uk/bitstream/handle/10283/3443/VCTK-Corpus-0.92.zip"
        )
    )
    out = []
    for l in z.read("speaker-info.txt").decode("utf-8").splitlines()[1:]:
        f = l.split()
        if len(f) >= 3:
            out.append((f[0], f[2]))
    return out


def main():
    tp = libritts_p()
    rows = []
    for spk, sex, sub in librispeech():
        s = tp.get(spk)
        maj = "none" if s is None else "F" if s > 0 else "M" if s < 0 else "tie"
        rows.append(
            (
                "librispeech",
                spk,
                sex,
                sub,
                "SPEAKERS.TXT",
                "" if s is None else str(s),
                maj,
            )
        )
    for spk, sex in vctk():
        rows.append(("vctk", spk, sex, "all", "speaker-info.txt", "", "none"))
    rows.sort()
    with open(sys.argv[1], "w") as f:
        f.write(
            "corpus\tspeaker\tlabel\tsubset\tlabel_src\tlibritts_p_sum\tlibritts_p_majority\n"
        )
        for r in rows:
            f.write("\t".join(r) + "\n")
    print(len(rows), "speakers")


if __name__ == "__main__":
    main()
