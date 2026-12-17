"""Loader for the per-session Common Voice pass (docs/research/prereg-pitch-sdc-alerts-DRAFT.md).
Reads private files given on the command line; never writes per-speaker values."""
import json
import math
from collections import defaultdict


def load(splits_path, jsonl_paths):
    """Return {speaker: {'sex','fold','sessions':[dict ordered by session index]}}; one dict per session line.
    Folds come from the public split file (data/splits/m3_speakers_commonvoice.json)."""
    fold = {s["speaker"]: str(s["fold"]) for s in json.load(open(splits_path))["speakers"] if s["corpus"] == "commonvoice"}
    spk = {}
    for p in jsonl_paths:
        for line in open(p):
            j = json.loads(line)
            s = spk.setdefault(j["speaker"], {"sex": j["meta"]["sex"], "fold": fold.get(j["speaker"]), "sessions": {}})
            s["sessions"][int(j["session"])] = j
    for s in spk.values():
        s["sessions"] = [s["sessions"][k] for k in sorted(s["sessions"])]
    return spk


def pitch(j, min_voiced=2.0):
    """Session median F0 in semitones re 100 Hz (gated, hum-cleaned) or None by the app's 2 s rule."""
    if j.get("status") != "ok" or not j.get("complete"):
        return None
    c = j["cues"]
    if (j.get("voiced_s") or 0) < min_voiced or c.get("f0g_median_st_re100") is None:
        return None
    return float(c["f0g_median_st_re100"])


def reson(j):
    """log fuse scale, or None (incomplete, or fell back from fuse)."""
    if j.get("status") != "ok" or not j.get("complete"):
        return None
    c = j["cues"]
    if c.get("criterion") != "fuse" or not c.get("scale"):
        return None
    return math.log(c["scale"])
