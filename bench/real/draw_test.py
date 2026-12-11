"""Draw the fresh locked real-voice test list (before any computation on it).  Seed 20261212.
VCTK 0.92: 15 F + 15 M speakers not listed anywhere in spikes/formants-real/ (dev 12 + test 28 of the M0 spike), with 24 sentences each.
LibriSpeech dev-clean: 15 F + 15 M of its 40 speakers (disjoint from the M0 test-clean speakers by construction), utterances drawn in
the fetch job with the same seed (recorded in its output).  Inputs: vctk_speaker_info.txt and vctk_names.txt (file names inside the
VCTK zip), SPEAKERS.TXT (LibriSpeech).   python3 draw_test.py INPUT_DIR OUT.json"""
import json, random, re, sys, gzip, os
SEED = 20261212
inp, outp = sys.argv[1:3]
rng = random.Random(SEED)
here = os.path.dirname(os.path.abspath(__file__))
used = set(re.findall(r"p\d{3}", open(os.path.join(here, "../../spikes/formants-real/results.md")).read()))
for l in gzip.open(os.path.join(here, "../../spikes/formants-real/vowels.tsv.gz"), "rt"):
    c, s = l.split()[:2]
    if c == "vctk": used.add(s)
names = set(open(f"{inp}/vctk_names.txt").read().split("\n"))
sg = {}
for l in open(f"{inp}/vctk_speaker_info.txt").read().splitlines()[1:]:
    p = l.split()
    if len(p) >= 3 and p[0] not in used and f"wav48_silence_trimmed/{p[0]}/{p[0]}_001_mic2.flac" in names:
        sg[p[0]] = p[2]
def pick(d, n):
    f = sorted(s for s, g in d.items() if g == "F"); m = sorted(s for s, g in d.items() if g == "M")
    rng.shuffle(f); rng.shuffle(m)
    return sorted(f[: n // 2]), sorted(m[: n // 2])
f, m = pick(sg, 30)
vctk = {}
for s in f + m:
    ids = sorted(n.split("/")[-1][:-4] for n in names if n.startswith(f"txt/{s}/") and n.endswith(".txt"))
    ids = [i for i in ids if f"wav48_silence_trimmed/{s}/{i}_mic1.flac" in names and f"wav48_silence_trimmed/{s}/{i}_mic2.flac" in names]
    rng.shuffle(ids)
    vctk[s] = dict(gender="F" if s in f else "M", utts=sorted(ids[:24]))
lg = {}
for l in open(f"{inp}/SPEAKERS_dev-clean.TXT"):
    q = [x.strip() for x in l.split("|")]
    if len(q) > 2 and q[0].isdigit() and q[2] == "dev-clean": lg[q[0]] = q[1]
lf, lm = pick(lg, 30)
libri = {s: dict(gender="F" if s in lf else "M") for s in lf + lm}
json.dump(dict(seed=SEED, excluded_vctk=sorted(used), vctk=vctk, libri_dev_clean=libri), open(outp, "w"), indent=1)
print(len(used), "excluded;", len(vctk), "vctk,", len(libri), "libri speakers")
