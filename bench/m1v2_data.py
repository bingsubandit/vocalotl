"""Unit builders for the M1 v2 pipeline (synthetic shards and real-voice pickles)."""

import glob, pickle
import numpy as np
import m1v2 as X
import m1v2_truth as T
import synth_data as S
import real_data as R

SYN_CLOSE = np.array([w in ("i", "u", "o", "U", "e") for w in S.VOWELS])
REAL_CLOSE = np.array([w in ("IY", "UW", "UH") for w in R.ARPA])


def synth_units(rec, with_truth=True):
    """Units (one per F0 band) of one speaker with all vowels; token half = occurrence < 2 (first two) or not, as in synth_data.units."""
    out = []
    for u in rec["utts"]:
        toks, seen = [], {}
        for t in u["tokens"]:
            w = t["key"][1]
            k = seen.get(w, 0)
            seen[w] = k + 1
            d = dict(vowel=w, f0=t["f0"], res=t["res"], half=0 if k < 2 else 1)
            if with_truth:
                F, amb = np.array(rec["truth"][w]["F"]), np.array(
                    rec["truth"][w]["amb"]
                )
                d["T"] = np.where(amb, np.nan, np.log(F))
            toks.append(d)
        if len(toks) < 8:
            continue
        un = X.U2(toks, S.VIDX, SYN_CLOSE)
        out.append(
            dict(band=u["band"], unit=un, f0=float(np.median([t["f0"] for t in toks])))
        )
    return out


def load_synth(dirs, group):
    return [r for r in S.load(dirs) if r["spec"]["group"] == group]


def real_speakers(pkl, var="orig"):
    """dict (corp, spk) -> U2 of all tokens of that variant, plus per-token utterance ids; and meta."""
    bys, meta = R.load(pkl)
    out = {}
    for k, toks in bys.items():
        tt = [t for t in toks if t["var"] == var]
        if not tt:
            continue
        u = X.U2(tt, R.RIDX, REAL_CLOSE)
        u.utt = np.array([t["utt"] for t in tt])
        out[k] = u
    return out, meta
