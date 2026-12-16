#!/usr/bin/env python3
"""Dev-only reference values for the Test 4 resynthesis tool: per-sex mean speech-gated median F0 (semitones re 100 Hz) and mean ln s of the
LibriSpeech DEVELOPMENT folds (0-4) in the committed v3 cue table. Used for the size of the sex shift (H&C analogue) and the morph
endpoints (S&S analogue). Locked-fold, excluded and unlisted speakers are skipped by speaker id before any value is read.
Usage: make_reference.py OUT.json   (run from anywhere)"""

import json, math, os, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
TABLE = os.path.join(REPO, "data/cues/librispeech.speakers.v3.jsonl")
SPLITS = os.path.join(REPO, "data/splits/m3_speakers.json")


def main():
    dev = {
        s["speaker"]
        for s in json.load(open(SPLITS))["speakers"]
        if s["corpus"] == "librispeech" and s["fold"] in (0, 1, 2, 3, 4, "0", "1", "2", "3", "4")
    }
    acc = {"F": [[], []], "M": [[], []]}
    for l in open(TABLE):
        r = json.loads(l)
        if r.get("kind") != "speaker" or r["speaker"] not in dev or r["status"] != "ok":
            continue
        c, sex = r["cues"], r["meta"].get("sex")
        if sex not in acc or c.get("f0g_median_st_re100") is None or not c.get("scale"):
            continue
        acc[sex][0].append(c["f0g_median_st_re100"])
        acc[sex][1].append(math.log(c["scale"]))
    out = {
        "source": "data/cues/librispeech.speakers.v3.jsonl, dev folds 0-4 only (data/splits/m3_speakers.json)",
        "f0_st_re100": {k: sum(v[0]) / len(v[0]) for k, v in acc.items()},
        "ln_s": {k: sum(v[1]) / len(v[1]) for k, v in acc.items()},
        "n": {k: len(v[0]) for k, v in acc.items()},
    }
    out["f0_hz"] = {k: 100 * 2 ** (v / 12) for k, v in out["f0_st_re100"].items()}
    json.dump(out, open(sys.argv[1], "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
