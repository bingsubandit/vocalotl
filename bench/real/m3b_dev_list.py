"""Real DEV list of the M3b round (drawn 2026-12-12; dev only, no test fold, no step-1 draw).
  A. the 132 real dev speakers already used for M1: the 72 M0 spike speakers (spikes/formants-real/vowels.tsv.gz) and the 60 of
     bench/real/test_list.json (v1 list, dev since M1 v2);
  B. M3 dev folds 0-3 (data/splits/m3_speakers.json), not `touched`, not `disputed`: every VCTK speaker (p315 has no text) and the LibriSpeech
     speakers of the four small subsets dev-clean, dev-other, test-clean, test-other (the large training subsets would need 20 GB per job).
Never fold 4 (the fresh test draw) or the locked test fold; never the v2 test list, eval_human/ data, EARS or the Speech Accent Archive.
WORLD variants are made for group A (12 utterances per speaker).    python3 -I m3b_dev_list.py OUT.json"""

import gzip, json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "../..")
sp = json.load(open(os.path.join(root, "data/splits/m3_speakers.json")))
subset = {(s["corpus"], s["speaker"]): s for s in sp["speakers"]}
A_vctk, A_libri = {}, {}
for l in gzip.open(os.path.join(root, "spikes/formants-real/vowels.tsv.gz"), "rt"):
    c, s = l.split()[:2]
    (A_vctk if c == "vctk" else A_libri)[s] = "test-clean"
t = json.load(open(os.path.join(here, "test_list.json")))
A_vctk.update({s: 1 for s in t["vctk"]})
A_libri.update({s: "dev-clean" for s in t["libri_dev_clean"]})
B_vctk, B_libri = {}, {}
small = {"dev-clean", "dev-other", "test-clean", "test-other"}
for (c, s), r in sorted(subset.items()):
    if (
        r["touched"]
        or r["disputed"]
        or str(r["fold"]) not in "0123"
        or r["fold"] == "test"
    ):
        continue
    if c == "vctk" and s != "p315":
        B_vctk[s] = 1
    if c == "librispeech" and r["subset"] in small:
        B_libri[s] = r["subset"]
out = dict(
    vctk=sorted(set(A_vctk) | set(B_vctk)),
    libri={s: sub for s, sub in sorted({**A_libri, **B_libri}.items())},
    world=sorted(set(A_vctk) | set(A_libri)),
    sex={},
)
for (c, s), r in subset.items():
    if s in out["vctk"] or s in out["libri"]:
        out["sex"][s] = r["label"]
print(
    len(A_vctk),
    len(A_libri),
    "group A;",
    len(B_vctk),
    len(B_libri),
    "group B; total",
    len(out["vctk"]),
    "VCTK",
    len(out["libri"]),
    "LibriSpeech",
)
json.dump(out, open(sys.argv[1], "w"), indent=0, sort_keys=True)
