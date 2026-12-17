"""Test 4 base voices (bench/PREREGISTRATION_M3_DRAFT.md, Amendment 2 item 9): 10 F and 10 M speakers of the locked LibriSpeech fold, chosen by a fixed
seeded hash of the speaker id (seed 20261216), after dropping the 4 band-limited speakers of data/validation/exclusions_test_librispeech.json.
Reads only speaker id, fold, label and subset of data/splits/m3_speakers.json (no cue, no audio, no score). Output: bench/m3/test4_base_voices.json,
committed before any resynthesis. Usage: python3 bench/m3/test4_select.py [--check]"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SEED = 20261216
PER_SEX = 10
OUT = os.path.join(HERE, "test4_base_voices.json")


def h(speaker):
    return hashlib.sha256(("%d:%s" % (SEED, speaker)).encode()).hexdigest()


def select(repo=REPO):
    split_path = os.path.join(repo, "data", "splits", "m3_speakers.json")
    excl_path = os.path.join(repo, "data", "validation", "exclusions_test_librispeech.json")
    excl = {k.split("/", 1)[1] for k in json.load(open(excl_path))["cue_blanks"] if k.startswith("librispeech/")}
    assert len(excl) == 4, excl
    cand = [s for s in json.load(open(split_path))["speakers"] if s["corpus"] == "librispeech" and s["fold"] == "test" and s["speaker"] not in excl]
    out = {"seed": SEED, "rule": "sha256('%d:' + speaker id), ascending, first 10 per label among locked-fold LibriSpeech speakers not in the exclusion list" % SEED,
           "excluded": sorted(excl),
           "inputs_sha256": {"splits/m3_speakers.json": hashlib.sha256(open(split_path, "rb").read()).hexdigest(),
                             "validation/exclusions_test_librispeech.json": hashlib.sha256(open(excl_path, "rb").read()).hexdigest()},
           "speakers": {}}
    for sex in "FM":
        c = sorted((s for s in cand if s["label"] == sex), key=lambda s: h(s["speaker"]))[:PER_SEX]
        assert len(c) == PER_SEX
        out["speakers"][sex] = [{"speaker": s["speaker"], "subset": s["subset"]} for s in c]
    return out


if __name__ == "__main__":
    res = select()
    text = json.dumps(res, indent=1, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        sys.exit(0 if open(OUT).read() == text else 1)
    with open(OUT, "x") as f:  # exclusive: the list is fixed once written
        f.write(text)
    print(text)
