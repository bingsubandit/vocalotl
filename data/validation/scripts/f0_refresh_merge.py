#!/usr/bin/env python3
"""Compare the F0 cues of the censoring run (workflow f0-refresh.yml shard outputs) with the committed tables data/cues/*.speakers.v1.jsonl.
Usage: f0_refresh_merge.py ART_DIR OUT.json     DEV speakers only (the committed splits); both sets of cues are the pipeline's, Praat is the reference.
For every refreshed speaker: F0 median before (table), after (new run), Praat pooled median (30 utterances), creak_frac, label. Summary: agreement
with Praat before and after (median abs difference in semitones, speakers within 1 semitone), how many affected speakers move into a plausible range
for their label, and whether the unaffected speakers' F0 cues are unchanged (exactly, or within 1e-9)."""

import glob, json, math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcommon as V

F0_CUES = [
    "f0_median_hz",
    "f0_median_st_re100",
    "f0_p90_st_re100",
    "f0_sd_st",
    "f0_voiced_frac",
]


# plausible habitual speaking F0 (Hz) by corpus label: the 1st and 99th percentile of the OTHER dev speakers of the label (not the refreshed ones)
def st(hz):
    return 12 * math.log2(hz / 100)


def main():
    art, out = sys.argv[1:3]
    sp = V.load_splits()
    new, praat = {}, {}
    for d in glob.glob(os.path.join(art, "f0r-*")):
        f = os.path.join(d, "speakers.jsonl")
        if os.path.exists(f):
            for l in open(f):
                r = json.loads(l)
                new[(r["corpus"], r["speaker"])] = r
        f = os.path.join(d, "praat.json")
        if os.path.exists(f):
            for k, v in json.load(open(f)).items():
                praat[tuple(k.split("/", 1))] = v
    old = {c: V.speaker_table(c) for c in ("librispeech", "vctk")}
    rows, ref_hz = [], {"F": [], "M": []}
    for c in old:
        for s, r in old[c].items():
            rec = sp.get((c, s))
            if (
                V.is_dev(rec)
                and r["status"] == "ok"
                and (c, s) not in new
                and r["cues"]["f0_median_hz"]
            ):
                ref_hz[rec["label"]].append(r["cues"]["f0_median_hz"])
    lo = {l: float(np.percentile(v, 1)) for l, v in ref_hz.items()}
    hi = {l: float(np.percentile(v, 99)) for l, v in ref_hz.items()}
    for (c, s), r in sorted(new.items()):
        o = old[c][s]
        rec = sp[(c, s)]
        if not V.is_dev(rec) or r["status"] != "ok":
            continue
        p = praat.get((c, s), {})
        rows.append(
            {
                "corpus": c,
                "speaker": s,
                "label": rec["label"],
                "before_hz": o["cues"]["f0_median_hz"],
                "after_hz": r["cues"]["f0_median_hz"],
                "praat_hz": p.get("median_hz"),
                "praat_above_censor_hz": p.get("median_above_censor_hz"),
                "creak_frac": r["cues"]["f0_creak_frac"],
                "uncensored_frames": r["cues"]["f0_uncensored_frames"],
                "cues_before": {k: o["cues"][k] for k in F0_CUES},
                "cues_after": {k: r["cues"][k] for k in F0_CUES},
                "other_cues_identical": all(
                    o["cues"][k] == r["cues"][k]
                    for k in o["cues"]
                    if not k.startswith("f0_")
                ),
            }
        )
    for x in rows:
        x["affected"] = x["creak_frac"] > 0
    res = {"plausible_hz_1_99": {"lo": lo, "hi": hi}, "speakers": rows}
    summ = {}
    for name, sel in (
        (
            "floor_speakers",
            [
                x
                for x in rows
                if x["before_hz"]
                and x["before_hz"] < 80
                or (x["affected"] and x["creak_frac"] > 0.05)
            ],
        ),
        ("all_refreshed", rows),
    ):
        d = {"n": len(sel)}
        for tag, key in (("before", "before_hz"), ("after", "after_hz")):
            diff = [
                abs(st(x[key]) - st(x["praat_hz"]))
                for x in sel
                if x[key] and x["praat_hz"]
            ]
            d[tag] = {
                "n": len(diff),
                "median_abs_diff_st_vs_praat": float(np.median(diff)) if diff else None,
                "within_1st": int(sum(v < 1 for v in diff)),
                "beyond_6st": int(sum(v > 6 for v in diff)),
            }
        d["in_plausible_range_before"] = int(
            sum(
                x["before_hz"] and lo[x["label"]] <= x["before_hz"] <= hi[x["label"]]
                for x in sel
            )
        )
        d["in_plausible_range_after"] = int(
            sum(
                x["after_hz"] is not None
                and not math.isnan(x["after_hz"])
                and lo[x["label"]] <= x["after_hz"] <= hi[x["label"]]
                for x in sel
            )
        )
        d["blank_after"] = int(sum(x["after_hz"] is None for x in sel))
        summ[name] = d
    unaff = [x for x in rows if not x["affected"]]
    summ["unaffected"] = {
        "n": len(unaff),
        "f0_cues_bit_identical": int(
            sum(x["cues_before"] == x["cues_after"] for x in unaff)
        ),
        "max_abs_diff": max(
            [
                abs(x["cues_before"][k] - x["cues_after"][k])
                for x in unaff
                for k in F0_CUES
                if x["cues_before"][k] is not None and x["cues_after"][k] is not None
            ]
            or [0]
        ),
        "other_cues_identical": int(sum(x["other_cues_identical"] for x in unaff)),
    }
    aff = [x for x in rows if x["affected"]]
    summ["affected_with_any_censored_frame"] = {
        "n": len(aff),
        "creak_frac_quantiles_50_90_100": [
            float(np.percentile([x["creak_frac"] for x in aff], q))
            for q in (50, 90, 100)
        ]
        if aff
        else None,
        "median_abs_change_st": float(
            np.median(
                [
                    abs(st(x["after_hz"]) - st(x["before_hz"]))
                    for x in aff
                    if x["after_hz"]
                ]
            )
        )
        if aff
        else None,
        "changed_by_more_than_0.5st": int(
            sum(
                1
                for x in aff
                if x["after_hz"] and abs(st(x["after_hz"]) - st(x["before_hz"])) > 0.5
            )
        ),
        "other_cues_identical": int(sum(x["other_cues_identical"] for x in aff)),
    }
    res["summary"] = summ
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
