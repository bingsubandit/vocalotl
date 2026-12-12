#!/usr/bin/env python3
"""Choose the dev speakers of the F0 refresh (censoring of floor-locked frames, crates/dsp/src/f0.rs): the affected speakers (any utterance F0 median
at or below F0_CENSOR_HZ), 40 LibriSpeech controls without one (seeded hash order) and 10 VCTK speakers (none affected). All utterances of each
(status ok), role `full`; role `praat` on the first 30 by hash. Usage: select_f0_refresh.py UTT_DIR OUT.tsv   DEV speakers only (the current splits)."""

import collections, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcommon as V

CENSOR = 60.0 * 2 ** (1 / 12)
N_CONTROL, N_VCTK, N_PRAAT = 40, 10, 30


def main():
    utt_dir, out = sys.argv[1:3]
    sp = V.load_splits()
    rows = []
    for c in ("librispeech", "vctk"):
        by = collections.defaultdict(list)
        floor = collections.defaultdict(bool)
        for r in V.iter_jsonl(V.utterance_path(c, utt_dir)):
            rec = sp.get((c, r["speaker"]))
            if not V.is_dev(rec) or r["status"] != "ok":
                continue
            by[r["speaker"]].append(r["utt"])
            m = r["cues"]["f0_median_hz"]
            floor[r["speaker"]] |= m is not None and m <= CENSOR
        aff = sorted(s for s in by if floor[s])
        ctl = sorted((s for s in by if not floor[s]), key=lambda s: V.hkey("f0ctl", s))[
            : N_CONTROL if c == "librispeech" else N_VCTK
        ]
        for kind, ids in (("affected", aff), ("control", ctl)):
            for s in ids:
                us = sorted(by[s], key=lambda u: V.hkey("f0praat", u))
                for i, u in enumerate(us):
                    rows.append(
                        (
                            c,
                            s,
                            u,
                            str(sp[(c, s)]["fold"]),
                            "full" + (",praat" if i < N_PRAAT else ""),
                        )
                    )
        print(c, len(aff), "affected,", len(ctl), "controls")
    with open(out, "w") as f:
        f.write("corpus\tspeaker\tutt\tfold\troles\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    print(len(rows), "utterances")


if __name__ == "__main__":
    main()
