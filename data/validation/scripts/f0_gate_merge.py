#!/usr/bin/env python3
"""Merge of the f0-gate workflow (docs/research/f0-gating-hum.md items (b) and (c)). Usage: f0_gate_merge.py ART_DIR OUT.json
DEV speakers only (V.is_dev). For every refreshed speaker the F0 median (Hz) of four variants: `table` (committed v1 table: all voiced frames, no censoring),
`all_raw` (this run's all-frame statistics with the floor censoring: the numbers of the f0-refresh run), `gated_raw` (frames inside the aligner's speech),
`gated_clean` (speech frames after mains-line removal), each against Praat pooled over up to 30 utterances. A variant with under 2 s of uncensored voice
(MIN_F0_VOICED_S) is blank for the speaker, as in the tables. Groups: `floor_speakers` (the definition of f0_refresh_merge.py: table median under 80 Hz or more
than 5% censored frames in all_raw), `all_refreshed`, `named_nine` (the nine dev map speakers named in the brief)."""

import glob, json, math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcommon as V

NINE = ["4681", "4433", "1800", "4071", "1715", "1367", "2553", "3641", "815"]
VARIANTS = ["table", "all_raw", "gated_raw", "gated_clean"]
MIN_S = 2.0  # crates/dsp checks::MIN_VOICE_S
HOP = 0.01


def st(hz):
    return 12 * math.log2(hz / 100)


def variant_hz(v):
    """Median Hz of an f0_variants entry, or None when under MIN_S of uncensored voice."""
    if (
        v["n_uncensored"] * HOP < MIN_S
        or v["median_hz"] is None
        or math.isnan(v["median_hz"])
    ):
        return None
    return v["median_hz"]


def stats(rows, key):
    d = [abs(st(x[key]) - st(x["praat_hz"])) for x in rows if x[key] and x["praat_hz"]]
    return {
        "n_compared": len(d),
        "blank": int(sum(1 for x in rows if not x[key])),
        "median_abs_diff_st_vs_praat": float(np.median(d)) if d else None,
        "within_1st": int(sum(v < 1 for v in d)),
        "beyond_6st": int(sum(v > 6 for v in d)),
    }


def main():
    art, out = sys.argv[1:3]
    sp = V.load_splits()
    new, praat = {}, {}
    for d in glob.glob(os.path.join(art, "f0g-*")):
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
    rows = []
    for (c, s), r in sorted(new.items()):
        rec = sp.get((c, s))
        if not V.is_dev(rec) or r["status"] != "ok":
            continue
        fv = r["dsp"]["f0_variants"]
        o = old[c].get(s)
        p = praat.get((c, s), {})
        hum = r["dsp"]["hum"]
        rows.append(
            {
                "corpus": c,
                "speaker": s,
                "label": rec["label"],
                "table_v1_hz": o["cues"]["f0_median_hz"]
                if o and o["status"] == "ok"
                else None,
                "all_raw_hz": variant_hz(fv["all_raw"]),
                "gated_raw_hz": variant_hz(fv["gated_raw"]),
                "gated_clean_hz": variant_hz(fv["gated_clean"]),
                "praat_hz": p.get("median_hz"),
                "all_raw_creak_frac": fv["all_raw"]["creak_frac"],
                "gated_raw": {
                    k: fv["gated_raw"][k]
                    for k in ("creak_frac", "hum_frac", "n_uncensored", "voiced_frac")
                },
                "gated_clean": {
                    k: fv["gated_clean"][k]
                    for k in ("creak_frac", "hum_frac", "n_uncensored", "voiced_frac")
                },
                "hum_found_frac": r["cues"]["hum_found_frac"],
                "hum_mains_hz": hum["mains_hz"],
                "hum_level_db": hum["level_db"],
                "hum_line_db": hum["line_db"],
                "hum_freq_hz": hum["freq_hz"],
                "hum_n_blocks": hum["n_blocks"],
            }
        )
    for x in rows:
        x["table_v1_hz"] = x["table_v1_hz"] or None
    key = {
        "table": "table_v1_hz",
        "all_raw": "all_raw_hz",
        "gated_raw": "gated_raw_hz",
        "gated_clean": "gated_clean_hz",
    }
    groups = {
        "floor_speakers": [
            x
            for x in rows
            if (x["table_v1_hz"] and x["table_v1_hz"] < 80)
            or (x["all_raw_creak_frac"] > 0.05)
        ],
        "all_refreshed": rows,
        "librispeech": [x for x in rows if x["corpus"] == "librispeech"],
        "vctk_controls": [x for x in rows if x["corpus"] == "vctk"],
        "named_nine": [
            x for x in rows if x["speaker"] in NINE and x["corpus"] == "librispeech"
        ],
    }
    summ = {
        g: {"n": len(v), **{name: stats(v, key[name]) for name in VARIANTS}}
        for g, v in groups.items()
    }
    hum_sp = [
        x
        for x in rows
        if x["hum_found_frac"] is not None and x["hum_found_frac"] >= 0.5
    ]
    summ["hum"] = {
        "speakers_with_hum_in_half_or_more_of_checked_utterances": len(hum_sp),
        "of_n_speakers": len(rows),
        "median_level_db": float(np.median([x["hum_level_db"] for x in hum_sp]))
        if hum_sp
        else None,
        "median_line_db_per_harmonic": [
            float(
                np.nanmedian(
                    [
                        x["hum_line_db"][h]
                        if x["hum_line_db"][h] is not None
                        else np.nan
                        for x in hum_sp
                    ]
                )
            )
            for h in range(4)
        ]
        if hum_sp
        else None,
        "mains_hz_counts": {
            m: sum(1 for x in hum_sp if x["hum_mains_hz"] == m) for m in (50.0, 60.0)
        },
    }

    # speakers whose median moved more than 0.5 st by gating alone, and by line removal on top of it
    def moved(a, b):
        return int(
            sum(1 for x in rows if x[a] and x[b] and abs(st(x[a]) - st(x[b])) > 0.5)
        )

    summ["moved_more_than_0.5st"] = {
        "all_raw_to_gated_raw": moved("all_raw_hz", "gated_raw_hz"),
        "gated_raw_to_gated_clean": moved("gated_raw_hz", "gated_clean_hz"),
    }
    json.dump({"speakers": rows, "summary": summ}, open(out, "w"), indent=1)
    print(json.dumps(summ, indent=1))
    print("named nine:")
    for x in groups["named_nine"]:
        print(
            x["speaker"],
            *(f"{k}={x[key[k]] and round(x[key[k]], 1)}" for k in VARIANTS),
            f"praat={x['praat_hz'] and round(x['praat_hz'], 1)}",
            f"hum={x['hum_found_frac']} {x['hum_mains_hz']} {x['hum_level_db']}",
        )


if __name__ == "__main__":
    main()
