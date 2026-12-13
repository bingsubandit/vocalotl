#!/usr/bin/env python3
"""Merge of the hum-sim workflow (item (a)). Usage: hum_sim_merge.py DIR OUT.json, DIR holding clean.jsonl, clean_half.jsonl and hum_<mains>_<level>.jsonl
(speaker lines of `vocalotl-cues`). For every hum condition and F0 variant (all_raw = all frames, as the first tables; gated_raw = speech frames;
gated_clean = speech frames after line removal): the shift of each speaker's pooled F0 median and p90 (semitones) against the same speaker in the clean
condition (same padding, no hum), summarised over speakers (median of |shift|, 90th percentile, maximum), and the share of speakers the detector flagged.
Split-half noise: |median(A) - median(B)| per speaker over the two halves of its utterances in the clean condition (the F0 of a full speaker has a
standard error of about half the standard deviation of that difference). DEV speakers only (the fetch selects them)."""

import glob, json, math, os, sys

import numpy as np

HOP = 0.01
MIN_S = 2.0
VARIANTS = ["all_raw", "gated_raw", "gated_clean"]


def load(path):
    out = {}
    for l in open(path):
        r = json.loads(l)
        if r.get("kind") == "speaker" and r["status"] == "ok":
            out[r["speaker"]] = r
    return out


def stat(r, variant, key):
    v = r["dsp"]["f0_variants"][variant]
    if v["n_uncensored"] * HOP < MIN_S:
        return None
    x = v[key]
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else x


def med_st(r, variant):
    return stat(r, variant, "median_st_re100")


def p90_st(r, variant):
    return stat(r, variant, "p90_st_re100")


def summarise(d):
    d = [x for x in d if x is not None]
    if not d:
        return None
    a = np.abs(d)
    return {
        "n": len(d),
        "median_abs": float(np.median(a)),
        "p90_abs": float(np.percentile(a, 90)),
        "max_abs": float(a.max()),
        "median_signed": float(np.median(d)),
    }


def main():
    d, out = sys.argv[1:3]
    clean = load(os.path.join(d, "clean.jsonl"))
    half = load(os.path.join(d, "clean_half.jsonl"))
    res = {"n_speakers_clean": len(clean), "conditions": {}}
    # speakers with hum already in the clean condition are not hum-free: left out of every comparison
    hum_free = {s for s, r in clean.items() if (r["cues"]["hum_found_frac"] or 0) == 0}
    res["n_hum_free_speakers"] = len(hum_free)
    res["clean_hum_found_frac_speakers"] = sorted(set(clean) - hum_free)
    noise = {}
    for variant in VARIANTS:
        dm, dp = [], []
        for s in hum_free:
            a, b = half.get(f"{s}~A"), half.get(f"{s}~B")
            if a and b:
                x, y = med_st(a, variant), med_st(b, variant)
                if x is not None and y is not None:
                    dm.append(x - y)
                x, y = p90_st(a, variant), p90_st(b, variant)
                if x is not None and y is not None:
                    dp.append(x - y)
        noise[variant] = {
            "median": summarise(dm),
            "p90": summarise(dp),
            "full_sample_se_median_st": float(np.std(dm) / 2) if len(dm) > 1 else None,
            "full_sample_se_p90_st": float(np.std(dp) / 2) if len(dp) > 1 else None,
        }
    res["split_half_noise"] = noise
    for f in sorted(glob.glob(os.path.join(d, "hum_*.jsonl"))):
        name = os.path.basename(f)[4:-6]  # <mains>_<level>
        hum = load(f)
        c = {}
        for variant in VARIANTS:
            dm = [
                med_st(hum[s], variant) - med_st(clean[s], variant)
                for s in hum_free
                if s in hum
                and med_st(hum[s], variant) is not None
                and med_st(clean[s], variant) is not None
            ]
            dp = [
                p90_st(hum[s], variant) - p90_st(clean[s], variant)
                for s in hum_free
                if s in hum
                and p90_st(hum[s], variant) is not None
                and p90_st(clean[s], variant) is not None
            ]
            c[variant] = {
                "median_shift_st": summarise(dm),
                "p90_shift_st": summarise(dp),
                "blank": sum(
                    1 for s in hum_free if s in hum and med_st(hum[s], variant) is None
                ),
            }
        found = [
            hum[s]["cues"]["hum_found_frac"]
            for s in hum_free
            if s in hum and hum[s]["cues"]["hum_found_frac"] is not None
        ]
        mains = [
            hum[s]["cues"]["hum_mains_hz"]
            for s in hum_free
            if s in hum and hum[s]["cues"]["hum_found_frac"]
        ]
        c["detector"] = {
            "mean_utterance_found_frac": float(np.mean(found)) if found else None,
            "speakers_flagged_in_half_or_more": int(sum(1 for x in found if x >= 0.5)),
            "n_speakers": len(found),
            "wrong_mains": int(
                sum(
                    1
                    for m in mains
                    if m is not None and f"{int(m)}" != name.split("_")[0]
                )
            ),
        }
        res["conditions"][name] = c
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res["split_half_noise"], indent=1))
    for name, c in sorted(res["conditions"].items()):
        row = [name]
        for v in VARIANTS:
            m, p = c[v]["median_shift_st"], c[v]["p90_shift_st"]
            row.append(
                f"{v}: med {m and round(m['median_abs'], 2)} (max {m and round(m['max_abs'], 2)}) p90 {p and round(p['median_abs'], 2)}"
            )
        row.append(
            f"found {c['detector']['mean_utterance_found_frac'] and round(c['detector']['mean_utterance_found_frac'], 2)}"
        )
        print(" | ".join(row))


if __name__ == "__main__":
    main()
