"""Second fresh real test list (seed 20261213), drawn only from speakers unused by the M0 spike (dev) and by test_list.json (scored once).
VCTK: up to 30 of the remaining speakers with mic1 and mic2 (15 F + 15 M if available); LibriSpeech: 30 of the 33 test-other speakers.
Also records the new synthetic test seed.  Nothing is computed on any of these.   python3 draw_test_v2.py INPUT_DIR OUT.json"""
import json, os, random, re, sys, gzip
SEED = 20261213
inp, outp = sys.argv[1:3]
rng = random.Random(SEED); here = os.path.dirname(os.path.abspath(__file__))
used = set(re.findall(r"p\d{3}", open(os.path.join(here, "../../spikes/formants-real/results.md")).read()))
for l in gzip.open(os.path.join(here, "../../spikes/formants-real/vowels.tsv.gz"), "rt"):
    c, s = l.split()[:2]
    if c == "vctk": used.add(s)
used |= set(json.load(open(os.path.join(here, "test_list.json")))["vctk"])
names = set(open(f"{inp}/vctk_names.txt").read().split("\n"))
sg = {}
for l in open(f"{inp}/vctk_speaker_info.txt").read().splitlines()[1:]:
    p = l.split()
    if len(p) >= 3 and p[0] not in used and f"wav48_silence_trimmed/{p[0]}/{p[0]}_001_mic2.flac" in names: sg[p[0]] = p[2]
f = sorted(s for s, g in sg.items() if g == "F"); m = sorted(s for s, g in sg.items() if g == "M"); rng.shuffle(f); rng.shuffle(m)
n = min(15, len(f), len(m)); chosen = sorted(f[:n]) + sorted(m[:n]); vctk = {}
for s in chosen:
    ids = sorted(x.split("/")[-1][:-4] for x in names if x.startswith(f"txt/{s}/") and x.endswith(".txt"))
    ids = [i for i in ids if f"wav48_silence_trimmed/{s}/{i}_mic1.flac" in names and f"wav48_silence_trimmed/{s}/{i}_mic2.flac" in names]
    rng.shuffle(ids); vctk[s] = dict(gender="F" if s in f[:n] else "M", utts=sorted(ids[:24]))
lg = {}
for l in open(f"{inp}/SPEAKERS_dev-clean.TXT"):
    q = [x.strip() for x in l.split("|")]
    if len(q) > 2 and q[0].isdigit() and q[2] == "test-other": lg[q[0]] = q[1]
lf = sorted(s for s, g in lg.items() if g == "F"); lm = sorted(s for s, g in lg.items() if g == "M"); rng.shuffle(lf); rng.shuffle(lm)
k = min(15, len(lf), len(lm)); libri = {s: dict(gender="F" if s in lf[:k] else "M") for s in sorted(lf[:k]) + sorted(lm[:k])}
json.dump(dict(seed=SEED, synthetic_test_seed_v2=7129009, excluded_vctk=sorted(used), vctk=vctk, libri_test_other=libri), open(outp, "w"), indent=1)
print(len(used), "excluded;", len(vctk), "vctk,", len(libri), "libri (test-other) speakers; remaining unused VCTK before draw", len(sg))
