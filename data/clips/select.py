#!/usr/bin/env python3
"""Choose the one reference clip of every speaker of the app's reference table (rules in data/clips/README.md).

usage: select.py LIBRISPEECH.utterances.jsonl.gz VCTK.utterances.jsonl.gz OUT.json
The speaker set is the one app/scripts/prepare-data.mjs builds (dev folds, exclusions applied, status ok in the speaker tables).
"""

import gzip, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
# Tier 1: 4 to 6 s; tier 2 (only for speakers with no tier 1 utterance): 3 to 8 s.
TIERS = ((4.0, 6.0), (3.0, 8.0))
# p310 and p340: the corpus text reads "strikes the raindrops", so they get no clip (one sentence for everyone).
VCTK_WORDING = {"p310", "p340"}
VCTK_UTT = (
    6
)  # p2xx_006: "When the sunlight strikes raindrops in the air, they act as a prism and form a rainbow."
VCTK_TEXT = "When the sunlight strikes raindrops in the air, they act as a prism and form a rainbow."


def reference_speakers():
    split = json.load(open(f"{ROOT}/data/splits/m3_speakers.json"))
    excl = set(json.load(open(f"{ROOT}/data/validation/exclusions.json"))["speakers"])
    dev = {
        f"{s['corpus']}/{s['speaker']}"
        for s in split["speakers"]
        if s["fold"] not in ("test", "excluded")
        and f"{s['corpus']}/{s['speaker']}" not in excl
    }
    out = []
    for corpus in ("librispeech", "vctk"):
        for line in open(f"{ROOT}/data/cues/{corpus}.speakers.v1.jsonl"):
            r = json.loads(line)
            c = r.get("cues") or {}
            key = f"{r['corpus']}/{r['speaker']}"
            if r["status"] != "ok" or key not in dev:
                continue
            if not (
                isinstance(c.get("f0_median_hz"), (int, float))
                and isinstance(c.get("scale"), (int, float))
            ):
                continue
            out.append(key)
    return out


def main(ls_path, vctk_path, out_path):
    want = set(reference_speakers())
    best = {}  # key -> (-snr, utt)
    for path in (ls_path,):
        for line in gzip.open(path, "rt"):
            r = json.loads(line)
            key = f"librispeech/{r['speaker']}"
            if key not in want or r["status"] != "ok":
                continue
            q = r["quality"]
            snr = q.get("snr_db")
            if snr is None or q.get("clip_frac", 1) != 0:
                continue
            for tier, (lo, hi) in enumerate(TIERS):
                if lo <= q["duration_s"] <= hi:
                    cand = (tier, -snr, r["utt"], q["duration_s"])
                    if key not in best or cand < best[key]:
                        best[key] = cand
                    break
    sel = {
        k: {
            "utt": v[2],
            "snr_db": round(-v[1], 2),
            "dur_s": round(v[3], 2),
            "tier": v[0] + 1,
        }
        for k, v in best.items()
    }
    for line in gzip.open(vctk_path, "rt"):
        r = json.loads(line)
        key = f"vctk/{r['speaker']}"
        if (
            key in want
            and r["speaker"] not in VCTK_WORDING
            and r["utt"] == f"{r['speaker']}_{VCTK_UTT:03d}"
        ):
            sel[key] = {"utt": r["utt"]}
    missing = sorted(want - set(sel))
    result = {
        "schema": "vocalotl-clips-selection/1",
        "n_reference": len(want),
        "n_selected": len(sel),
        "missing": missing,
        "vctk_text": VCTK_TEXT,
        "clips": dict(sorted(sel.items())),
    }
    json.dump(result, open(out_path, "w"), indent=0, sort_keys=False)
    print(
        f"{len(sel)} of {len(want)} reference speakers have a clip; {len(missing)} without"
    )


if __name__ == "__main__":
    main(*sys.argv[1:4])
