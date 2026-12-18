"""Speakers of the live resonance research (docs/research/prereg-live-resonance.md). Standard library only.
   python3 -I bench/live/pick_speakers.py > bench/live/speakers.json   (run from the repo root)
Fresh dev speakers: LibriSpeech train-clean-360, M3 dev folds 0-4 of data/splits/m3_speakers.json, not touched or disputed, and in no list
under bench/real/ (the M3b fit, every locked test list). Per sex, ordered by sha256("20261218:live:<speaker>"): the first 10 explore
(calibration), the next 30 confirm (scored once)."""
import glob, hashlib, json, os

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
used = set()


def walk(x):
    if isinstance(x, dict):
        for k, v in x.items():
            used.add(str(k))
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)
    elif isinstance(x, (str, int)):
        used.add(str(x))


for f in sorted(glob.glob(os.path.join(REPO, "bench/real/*.json"))):
    walk(json.load(open(f)))
spk = json.load(open(os.path.join(REPO, "data/splits/m3_speakers.json")))["speakers"]
out = {"rule": __doc__.split("\n", 2)[2].strip(), "subset": "train-clean-360", "explore": {}, "confirm": {}, "sex": {}}
for sex in ("F", "M"):
    el = [
        r["speaker"]
        for r in spk
        if r["corpus"] == "librispeech"
        and r["subset"] == "train-clean-360"
        and r["label"] == sex
        and r["fold"] in (0, 1, 2, 3, 4)
        and not r.get("touched")
        and not r.get("disputed")
        and r["speaker"] not in used
    ]
    el.sort(key=lambda s: hashlib.sha256(f"20261218:live:{s}".encode()).hexdigest())
    out["explore"][sex] = el[:10]
    out["confirm"][sex] = el[10:40]
    for s in el[:40]:
        out["sex"][s] = sex
print(json.dumps(out, indent=1))
