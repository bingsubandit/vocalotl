#!/usr/bin/env python3
"""PTMV, A Palette of Transmasculine Voices (Dolquist & Munson 2023, Data Repository for the University of Minnesota,
doi:10.13020/0fas-n510; CC BY-NC-ND 3.0 US) adapter for the M3 descriptive test (docs/research/m3-external-sets.md,
bench/PREREGISTRATION_M3_DRAFT.md decision 7).

TERMS, binding on everything built on this adapter: the licence is NonCommercial-NoDerivs, and the authors ask users to "draw no
conclusions about these people" and not to identify them. Therefore (1) the output (manifest, WAV, cue JSONL) may go ONLY to the
private data repo (release `ext-ptmv` of vocalotl/vocalotl-data), never to an artifact, the log or the public repo; (2) only
aggregates may become public; (3) no per-speaker value is printed anywhere (this adapter prints counts only, ids are hashed); (4) no
audio is shared, trimmed or resynthesised outside the private runner.

Source: one zip, `PaletteOfVoices.zip` (187 MB), downloaded whole through the DSpace API address (the HTML pages sit behind a WAF) and
checked against the repository's MD5 e92b31a1c5ff8e901b71d4678030a7c3. The identity text of each talker is Table 1 of the separate
`ReadMe.rtf.txt` bitstream (sha256 pinned). Per talker folder `POV_0XX/`: used are `POV_0XX_sentNN.wav` (27 sentences, text from Table 2
of the ReadMe) and the Rainbow Passage (`POV_0XX_rain*.wav`; the file name is written "rainXX" in the ReadMe, so any `rain*` is taken; text
`crates/align/data/rainbow.txt`). The CAPE-V files are not used (5 files for 6 sentences: no reliable transcript); TextGrids are ignored.

GROUPING RULE (decision 7, fixed before extraction): groups are "all 20" and, within them, "non-binary" versus "other". A talker is
non-binary iff the self-described gender identity text (Table 1, column Gender; write-in, no fixed categories), after Unicode NFKC,
casefolding, mapping dash characters to '-' and collapsing whitespace, contains the literal substring "non-binary", "non binary" or "nonbinary".
Every other talker is "other" (the other 13 of 20; the draft's count of non-binary is 7). Nothing else of the text is used: no
cis/trans/male reading, no pronouns, no age, no race. The rule is `identity_group()`; its test is `test_ptmv.py`. The adapter keeps the
text in memory only; the manifest meta holds `group` (nonbinary|other) and `kind` (sentence|rainbow), and `sex=?` (no ground truth for F/M).
Speaker id = first 16 hex digits of sha256('ptmv:' + folder name). All 20 talkers go in one shard unless --shards says otherwise.
Usage: ptmv.py --subset all --shard 0 --shards 1 --work DIR [--root DIR_WITH_ZIP_AND_README (PaletteOfVoices.zip, ReadMe.rtf.txt)]
"""

import argparse, hashlib, os, re, sys, unicodedata, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

API = "https://conservancy.umn.edu/server/api/core/bitstreams/{}/content"
ZIP_ID, README_ID = "eba88a5d-f80e-4264-80ba-8da61076547d", "32be37e7-1c0f-42d8-8c4f-ca3e461c99ac"
ZIP_MD5 = "e92b31a1c5ff8e901b71d4678030a7c3"
README_SHA256 = "7d7d9380b03b3b32dde3023008c279a33697e530a75b6ea6321928e611ed896d"
RAINBOW = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "align", "data", "rainbow.txt"))
EXPECTED_NONBINARY = 7  # decision 7; a different count is reported (not fatal)

FILE = re.compile(r"(?:^|/)(POV_\d{3})/\1_(?:(sent)(\d\d)|(rain\w*))\.wav$")


def identity_group(text):
    """'nonbinary' if the self-described identity text contains non-binary / non binary / nonbinary, else 'other' (module docstring)."""
    t = unicodedata.normalize("NFKC", text or "").casefold()
    t = re.sub(r"[‐-―−﹘﹣－]", "-", t)
    t = re.sub(r"\s+", " ", t)
    return "nonbinary" if re.search(r"non-binary|non binary|nonbinary", t) else "other"


def parse_readme(txt):
    """(identities {'001': 'Non-binary trans man', ...}, sentences {1: text, ...}) from ReadMe.rtf.txt. Table 1 is a list of records of 5
    lines (ID, Gender, Pronouns, Age, Race/Ethnicity) after the header lines; Table 2 pairs of lines (number, sentence) after 'Sentence'."""
    L = [l.rstrip("\r\n") for l in txt.splitlines()]
    ident, sent = {}, {}
    i = next(k for k, l in enumerate(L) if l.strip() == "Race/Ethnicity") + 1
    while i + 4 < len(L) and re.fullmatch(r"\d{3}", L[i].strip()):
        ident[L[i].strip()] = L[i + 1].strip()
        i += 5
    j = next(k for k, l in enumerate(L) if l.strip() == "Table 2. Sentence Stimuli")
    j = next(k for k in range(j, len(L)) if L[k].strip() == "Sentence") + 1
    while j + 1 < len(L) and re.fullmatch(r"\d{1,2}", L[j].strip()):
        sent[int(L[j])] = L[j + 1].strip().replace("\u2019", "'")  # typographic apostrophe: the aligner reads plain ones
        j += 2
    return ident, sent


def select_files(names):
    """[(member, folder 'POV_0XX', utt, kind, sentence number or 0)] of the usable WAVs, sorted. Utterance names are 'sentNN' and 'rainbow'."""
    out = []
    for n in names:
        m = FILE.search(n) if not n.startswith("__MACOSX/") else None
        if m:
            out.append((n, m.group(1), f"sent{m.group(3)}" if m.group(2) else "rainbow", "sentence" if m.group(2) else "rainbow", int(m.group(3)) if m.group(2) else 0))
    return sorted(out, key=lambda t: (t[1], t[2]))


def hash_id(folder):
    return hashlib.sha256(("ptmv:" + folder).encode()).hexdigest()[:16]


def fetch(url, path, md5=None):
    h = hashlib.md5()
    with common.open_url(url) as r, open(path, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            h.update(b)
            f.write(b)
    if md5 and h.hexdigest() != md5:
        raise SystemExit("PaletteOfVoices.zip: MD5 differs from the repository's")


def main():
    ap = common.add_common_args(argparse.ArgumentParser())
    args = ap.parse_args()
    os.makedirs(args.work, exist_ok=True)
    zpath, rpath = (os.path.join(args.root or args.work, n) for n in ("PaletteOfVoices.zip", "ReadMe.rtf.txt"))
    if not args.root:
        fetch(API.format(README_ID), rpath)
        fetch(API.format(ZIP_ID), zpath, ZIP_MD5)
    readme = open(rpath, "rb").read()
    if hashlib.sha256(readme).hexdigest() != README_SHA256:
        raise SystemExit("ReadMe.rtf.txt: sha256 differs from the pinned file")
    ident, sent = parse_readme(readme.decode("utf-8"))
    if len(ident) != 20 or len(sent) < 27:
        raise SystemExit(f"ReadMe tables not as expected: {len(ident)} talkers, {len(sent)} sentences")
    rainbow = " ".join(open(RAINBOW, encoding="utf-8").read().split())
    group = {f"POV_{k}": identity_group(v) for k, v in ident.items()}
    z = zipfile.ZipFile(zpath)
    files = select_files(z.namelist())
    keep = common.pick_speakers({f[1] for f in files}, args.shard, args.shards, args.limit_speakers)
    man = common.Manifest(args.work)
    n = 0
    for member, folder, utt, kind, k in files:
        if folder not in keep or folder not in group or (kind == "sentence" and k not in sent):
            continue
        man.add("ptmv", hash_id(folder), utt, z.read(member), "wav", rainbow if kind == "rainbow" else sent[k], {"sex": "?", "group": group[folder], "kind": kind})
        n += 1
    man.close()
    nb = sum(group[f] == "nonbinary" for f in keep if f in group)
    print(f"ptmv: {len(keep)} talkers ({nb} nonbinary, {len(keep) - nb} other), {n} files")
    if args.shards == 1 and nb != EXPECTED_NONBINARY:
        print(f"WARNING: {nb} non-binary talkers, decision 7 expects {EXPECTED_NONBINARY}", file=sys.stderr)
    if not args.root:
        os.remove(zpath)


if __name__ == "__main__":
    main()
