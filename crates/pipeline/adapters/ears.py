#!/usr/bin/env python3
"""EARS (Expressive Anechoic Recordings of Speech; Richter et al., Interspeech 2024; CC BY-NC 4.0;
https://github.com/facebookresearch/ears_dataset) adapter for the M3 external test (docs/research/m3-external-sets.md,
bench/PREREGISTRATION_M3_DRAFT.md decision 7).

Only the Rainbow Passage files are fetched: `pXXX/rainbow_NN_<style>.wav`, NN 01..08, style regular, highpitch, lowpitch,
fast, slow, loud, whisper (56 files per speaker). Each speaker is one release zip (`pXXX.zip`, 0.6 to 0.8 GB, 69 GB for all
107); the zip's central directory and the 56 members are read with HTTP range requests (`common.RangeFile`), so a runner never
holds a whole zip, let alone the 69 GB. 48 kHz 32-bit WAV is converted to the pipeline's 16-bit mono WAV at its own rate.

Speakers: the 107 ids of `speaker_statistics.json` (pinned commit, sha256 checked), sorted, split over shards by index mod shards.
Subset: 'rainbow' (the only one). Transcript of a file: `transcripts.json` of the same commit.
Meta per utterance: speaker (the corpus id pNNN, pseudonymous), sex, report, gender_ears, style, part, age.
  sex = F or M (self-reported 'female'/'male'); the 4 other speakers ('non-binary / third gender', 'prefer not to answer')
  are kept with their label (gender_ears) and sex=O, report=no: groups under 5 are never reported (decision 7). report=yes for F/M.
  age = the corpus age band as given (e.g. 36-45, or 'prefer not to answer'); men's bands are merged later, in the analysis.
Styles: `--styles regular` (or highpitch, lowpitch, or a comma list) keeps only those styles' files (8 per style and speaker), so the
speaker line the cue binary pools is that style only. Default (no --styles) = all seven styles pooled, as before. The style filter is
applied to the member list before any file is read, so a runner downloads only the wanted files of each zip.
Usage: ears.py --subset rainbow --shard 0 --shards 8 --work DIR [--styles regular] [--root DIR_WITH_pXXX_FOLDERS_AND_THE_TWO_JSON_FILES]
"""

import argparse, hashlib, json, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

COMMIT = "613935413a2eac115d191fffc5c74b34ca7cc884"
RAW = f"https://raw.githubusercontent.com/facebookresearch/ears_dataset/{COMMIT}/"
ZIP_URL = "https://github.com/facebookresearch/ears_dataset/releases/download/dataset/{spk}.zip"
SHA256 = {
    "speaker_statistics.json": "3157ecdfa46e5faf1b2774180038ecb0514a4dee341d272765d0c2c117b292c4",
    "transcripts.json": "c8be56989f2cef88b004d92f5c706a56648c56de5f9bfddfb295ddc7fbfd9fd8",
}
STYLES = ("regular", "highpitch", "lowpitch", "fast", "slow", "loud", "whisper")
MEMBER = re.compile(r"(?:^|/)rainbow_(0[1-8])_(" + "|".join(STYLES) + r")\.wav$")


def select_members(names):
    """Rainbow members of one speaker's zip: [(member name, part 'NN', style)] sorted by (part, style). Anything else (sentences,
    emotions, freeform, vegetative, __MACOSX copies) is ignored."""
    out = []
    for n in names:
        if n.startswith("__MACOSX/") or n.endswith("/"):
            continue
        m = MEMBER.search(n)
        if m:
            out.append((n, m.group(1), m.group(2)))
    return sorted(out, key=lambda t: (t[1], STYLES.index(t[2])))


def parse_styles(text):
    """'' -> all styles; otherwise a comma list of style names (each must be one of STYLES). Returns a tuple in STYLES order."""
    want = [t.strip() for t in str(text or "").split(",") if t.strip()]
    bad = [t for t in want if t not in STYLES]
    if bad:
        raise SystemExit("ears: unknown style %s; styles are %s" % (", ".join(bad), ", ".join(STYLES)))
    return tuple(s for s in STYLES if s in want) if want else STYLES


def label_meta(entry):
    """Meta of a speaker from its speaker_statistics.json entry. Only 'female' and 'male' are F and M; every other label is kept
    verbatim in gender_ears, with sex=O and report=no."""
    g = str(entry.get("gender", "")).strip().lower()
    sex = {"female": "F", "male": "M"}.get(g, "O")
    return {
        "sex": sex,
        "report": "yes" if sex in ("F", "M") else "no",
        "gender_ears": g,
        "age": str(entry.get("age", "")).strip().lower() or "na",
    }


def load_json(name, root):
    if root and os.path.exists(os.path.join(root, name)):
        data = open(os.path.join(root, name), "rb").read()
    else:
        data = common.open_url(RAW + name).read()
    if hashlib.sha256(data).hexdigest() != SHA256[name]:
        raise SystemExit(f"{name}: sha256 differs from the pinned commit {COMMIT[:8]}")
    return json.loads(data.decode("utf-8"))


class ZipSource:
    """One speaker's release zip over range requests; reopened (fresh redirect URL) for a retry."""

    def __init__(self, spk):
        self.url = ZIP_URL.format(spk=spk)
        self.z = zipfile.ZipFile(common.RangeFile(self.url))

    def names(self):
        return self.z.namelist()

    def read(self, name):
        return self.z.read(name)


class DirSource:
    def __init__(self, root, spk):
        self.d = os.path.join(root, spk)

    def names(self):
        return [f"x/{f}" for f in sorted(os.listdir(self.d))]

    def read(self, name):
        return open(os.path.join(self.d, os.path.basename(name)), "rb").read()


def open_source(spk, root):
    if root:
        return DirSource(root, spk)
    last = None
    for _ in range(3):
        try:
            return ZipSource(spk)
        except Exception as e:
            last = e
    raise last


def fetch_speaker(spk, root, trans, styles=STYLES):
    """[(part, style, wav bytes, text)] of one speaker, only the given styles. A failed read reopens the zip (new signed URL) and continues
    with the missing files."""
    src = open_source(spk, root)
    members = [m for m in select_members(src.names()) if m[2] in styles]
    got = {}
    for attempt in range(3):
        try:
            for name, part, style in members:
                if (part, style) not in got:
                    got[(part, style)] = src.read(name)
            break
        except Exception as e:
            print(f"read retry {attempt + 1}: {type(e).__name__}", file=sys.stderr)
            if attempt == 2:
                raise
            src = open_source(spk, root)
    out = []
    for _, part, style in members:
        text = trans.get(f"rainbow_{part}_{style}")
        if text:
            out.append((part, style, got[(part, style)], text))
    return out


def main():
    ap = common.add_common_args(argparse.ArgumentParser())
    ap.add_argument("--styles", default="", help="comma list of styles to keep (regular, highpitch, lowpitch, ...); default all seven pooled")
    args = ap.parse_args()
    styles = parse_styles(args.styles)
    if args.subset != "rainbow":
        raise SystemExit("ears: --subset must be 'rainbow'")
    stats = load_json("speaker_statistics.json", args.root)
    trans = load_json("transcripts.json", args.root)
    keep = common.pick_speakers(stats.keys(), args.shard, args.shards, args.limit_speakers)
    man = common.Manifest(args.work)
    n_files = 0
    for spk in keep:
        meta = label_meta(stats[spk])
        for part, style, wav, text in fetch_speaker(spk, args.root, trans, styles):
            man.add("ears", spk, f"rainbow_{part}_{style}", wav, "wav", text, {**meta, "style": style, "part": part})
            n_files += 1
    man.close()
    print(f"ears: {len(keep)} speakers, {n_files} rainbow files, styles {','.join(styles)}")


if __name__ == "__main__":
    main()
