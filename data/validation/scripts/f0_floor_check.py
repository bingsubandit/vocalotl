#!/usr/bin/env python3
"""Item 8 of the lead's follow-up: dev speakers with a median F0 near the tracker floor (F0_MIN 60 Hz, crates/dsp/src/f0.rs).
Usage: f0_floor_check.py UTT_DIR ART_DIR OUT.json     DEV speakers only (data/splits/m3_speakers.json), cue values of dev speakers.
Per speaker: speaker F0 median (table), share of utterances whose F0 median is within one semitone of the floor, Praat ac and pipeline F0 medians
of the sampled utterances (ART_DIR = validate.yml shard outputs), label sources. Also the share distribution over all dev speakers."""

import collections, glob, json, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcommon as V

FLOOR = 60.0 * 2 ** (1 / 12)


def main():
    utt_dir, art, out = sys.argv[1:4]
    sp = V.load_splits()
    samp = collections.defaultdict(list)
    for f in glob.glob(os.path.join(art, "*", "utt_stats.jsonl")):
        for l in open(f):
            d = json.loads(l)
            if "f0_praat" in d:
                samp[(d["corpus"], d["speaker"])].append(d)
    res = {"floor_hz": FLOOR, "corpora": {}}
    for c in ("librispeech", "vctk"):
        tab = V.speaker_table(c)
        share, n = {}, {}
        um = collections.defaultdict(list)
        for r in V.iter_jsonl(V.utterance_path(c, utt_dir)):
            rec = sp.get((c, r["speaker"]))
            if (
                V.is_dev(rec)
                and r["status"] == "ok"
                and r["cues"]["f0_median_hz"] is not None
            ):
                um[r["speaker"]].append(r["cues"]["f0_median_hz"])
        for s, v in um.items():
            share[s] = float(np.mean(np.array(v) <= FLOOR))
            n[s] = len(v)
        a = np.array(list(share.values()))
        spk = []
        for s, t in sorted(tab.items()):
            rec = sp.get((c, s))
            if (
                not V.is_dev(rec)
                or t["status"] != "ok"
                or t["cues"]["f0_median_hz"] >= 80
            ):
                continue
            ss = samp[(c, s)]
            spk.append(
                {
                    "speaker": s,
                    "label": rec["label"],
                    "libritts_p_majority": t.get("libritts_p_majority"),
                    "f0_median_hz": t["cues"]["f0_median_hz"],
                    "scale": t["cues"]["scale"],
                    "voiced_frac": t["cues"]["f0_voiced_frac"],
                    "utterances": n.get(s),
                    "share_utterances_at_floor": share.get(s),
                    "sampled_utt_median_ours": [
                        round(d["f0_ours"]["median_hz"])
                        for d in ss
                        if d["f0_ours"].get("median_hz")
                    ],
                    "sampled_utt_median_praat": [
                        round(d["f0_praat"]["median_hz"])
                        for d in ss
                        if d["f0_praat"].get("median_hz")
                    ],
                    "octave_jump_rate_ours": float(
                        np.mean([d["f0_ours"]["octave_jump"] or 0 for d in ss])
                    )
                    if ss
                    else None,
                }
            )
        res["corpora"][c] = {
            "dev_speakers": len(a),
            "speakers_with_any_utterance_at_floor": int((a > 0).sum()),
            "speakers_with_share_gt_0.05": int((a > 0.05).sum()),
            "speakers_with_share_gt_0.2": int((a > 0.2).sum()),
            "share_quantiles_50_90_95_99_100": [
                float(x) for x in np.percentile(a, [50, 90, 95, 99, 100])
            ],
            "speakers_below_80_hz": spk,
        }
    json.dump(res, open(out, "w"), indent=1)
    for c, r in res["corpora"].items():
        print(c, {k: v for k, v in r.items() if k != "speakers_below_80_hz"})
        for x in r["speakers_below_80_hz"]:
            print(
                "  ",
                x["speaker"],
                x["label"],
                x["libritts_p_majority"],
                round(x["f0_median_hz"], 1),
                "s",
                round(x["scale"], 3),
                "floor-share",
                round(x["share_utterances_at_floor"], 2),
                "ours",
                x["sampled_utt_median_ours"],
                "praat",
                x["sampled_utt_median_praat"],
            )


if __name__ == "__main__":
    main()
