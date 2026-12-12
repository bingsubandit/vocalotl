"""Adapters for the synthetic shards (bench/vtlgen/shard.py output)."""
import glob, json, pickle
import numpy as np
import methods as M

VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
VIDX = {v: i for i, v in enumerate(VOWELS)}


def load(dirs):
    """Shard records (audio features) with the truth replaced by the truth_*.pkl records when present (revised labelling)."""
    recs, tr = [], {}
    for d in dirs:
        for f in sorted(glob.glob(f"{d}/shard_*.pkl")):
            recs += pickle.load(open(f, "rb"))
        for f in sorted(glob.glob(f"{d}/truth_*.pkl")):
            for r in pickle.load(open(f, "rb")):
                tr[r["spec"]["id"]] = r
    for r in recs:
        if r["spec"]["id"] in tr:
            r["truth"], r["ref"] = tr[r["spec"]["id"]]["truth"], tr[r["spec"]["id"]]["ref"]
    return recs


def s_true(rec, vowels):
    """log s_true over the given vowels: mean of log(F_speaker / F_reference) over F1..F3, unambiguous formants only.
    Returns (value, number of excluded formants)."""
    vals, ex = [], 0
    for w in vowels:
        F, amb = np.array(rec["truth"][w]["F"]), np.array(rec["truth"][w]["amb"])
        r = np.array(rec["ref"][w])
        ex += int(amb.sum())
        vals += list(np.log(F[~amb] / r[~amb]))
    return float(np.mean(vals)), ex


def units(rec, vowels, tok_filter=None):
    """List of (band, Unit, half masks) of one speaker, restricted to tokens with vowel in `vowels`."""
    out = []
    for u in rec["utts"]:
        toks, half = [], []
        seen = {}
        for t in u["tokens"]:
            w = t["key"][1]
            k = seen.get(w, 0); seen[w] = k + 1
            if w in vowels:
                toks.append(dict(vowel=w, f0=t["f0"], res=t["res"])); half.append(0 if k < 2 else 1)
        if len(toks) < 8: continue
        un = M.Unit(toks, VIDX)
        out.append(dict(band=u["band"], unit=un, half=np.array(half), f0=float(np.median([t["f0"] for t in toks]))))
    return out
