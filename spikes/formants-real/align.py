"""Forced alignment with the Montreal Forced Aligner (offline; english_us_arpa acoustic model + dictionary).
Usage: python3 align.py DATA_DIR WORK_DIR MODEL_ZIP DICT   (run inside the MFA environment, see README)
Aligns mic1 of VCTK and all LibriSpeech utterances in the manifest, then writes
DATA_DIR/../vowels.tsv.gz-style table: corpus spk utt phone start end  (vowel phones only)."""
import sys, os, json, subprocess, gzip, re, shutil

VOWELS = {"AA", "AE", "AH", "AO", "EH", "ER", "IH", "IY", "UH", "UW"}  # monophthongs (diphthongs move)

def build(data, work):
    man = json.load(open(f"{data}/manifest.json"))
    for corp in ("vctk", "libri"):
        for s, d in man[corp].items():
            out = f"{work}/{corp}/{s}"; os.makedirs(out, exist_ok=True)
            for u in d["utts"]:
                src = f"{data}/{corp}/{s}/{u}" + ("_mic1" if corp == "vctk" else "")
                dst = f"{out}/{u}"
                for ext in (".flac",):
                    if not os.path.exists(dst + ext):
                        shutil.copyfile(src + ext, dst + ext)
                txt = open(f"{data}/{corp}/{s}/{u}.txt").read()
                txt = re.sub(r"[^A-Za-z' ]", " ", txt.replace("’", "'")).lower()
                open(dst + ".lab", "w").write(" ".join(txt.split()))
    return man

def parse_tg(path):
    """Minimal long-format TextGrid reader: returns {tier: [(xmin, xmax, text)]}."""
    t = open(path, encoding="utf-8").read().split("\n")
    tiers, cur = {}, None
    i = 0
    while i < len(t):
        l = t[i].strip()
        if l.startswith("name ="):
            cur = l.split('"')[1]; tiers[cur] = []
        elif l.startswith("intervals [") and cur is not None:
            a = float(t[i + 1].split("=")[1]); b = float(t[i + 2].split("=")[1]); x = t[i + 3].split('"')[1] if '"' in t[i + 3] else ""
            tiers[cur].append((a, b, x)); i += 3
        i += 1
    return tiers

def main(data, work, model, dic):
    man = build(data, work)
    rows = []
    for corp in ("vctk", "libri"):
        out = f"{work}/aligned_{corp}"
        if not os.path.isdir(out):
            subprocess.check_call(["mfa", "align", f"{work}/{corp}", dic, model, out, "-j", "4", "--clean", "--single_speaker",
                                   "--output_format", "long_textgrid", "--use_mp"])
        for s in man[corp]:
            for u in man[corp][s]["utts"]:
                p = f"{out}/{s}/{u}.TextGrid"
                if not os.path.exists(p):
                    continue
                for a, b, x in parse_tg(p).get("phones", []):
                    if x.rstrip("012") in VOWELS:
                        rows.append(f"{corp}\t{s}\t{u}\t{x.rstrip('012')}\t{a:.3f}\t{b:.3f}")
    with gzip.open("vowels.tsv.gz", "wt") as f:
        f.write("\n".join(rows) + "\n")
    print(len(rows), "vowel intervals")

if __name__ == "__main__":
    main(*sys.argv[1:5])
