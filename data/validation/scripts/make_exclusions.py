#!/usr/bin/env python3
"""Build the grouping and exclusion files that the splits and the app's reference builder read (lead decisions of 2026-12-12, docs/plan.md).
Usage: make_exclusions.py results/audio.json ART_DIR groups.json exclusions.json
  groups.json      duplicate-speaker groups: connected components of the speaker pairs at ECAPA cosine >= the equal-prior Bayes threshold
                   (audio.json embeddings.duplicate_pairs_bayes; derivation in README.md).
  exclusions.json  speakers  the speakers flagged as holding more than one voice (utterance vs leave-one-out centroid, binomial rule), excluded everywhere;
                   cue_blanks  per-speaker cue-level blanks: the /s/ cues of dev speakers whose sampled files are mostly low-passed below 7 kHz
                   (the /s/ band is 3 to 7 kHz). ART_DIR holds the shard outputs of the validate.yml run (val-*/utt_stats.jsonl), dev speakers only.
Only ids and label-free audio statistics are used; no test-fold cue."""

import collections, glob, json, os, sys

SIBLING_CUES = ["s_peak_hz_median", "s_cog_hz_median", "s_peak_edge_frac"]
CUTOFF_HZ = 7000.0  # upper edge of the /s/ band (crates/dsp/src/cues.rs)
MIN_FILES = 3  # sampled files needed to judge a speaker
MAJORITY = 0.5


def components(pairs):
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in pairs:
        parent[find(a)] = find(b)
    g = collections.defaultdict(list)
    for x in list(parent):
        g[find(x)].append(x)
    return sorted(sorted(v) for v in g.values())


def band_limited_speakers(art):
    per = collections.defaultdict(
        lambda: [0, 0]
    )  # speaker -> [files below cutoff, files]
    for f in glob.glob(os.path.join(art, "*", "utt_stats.jsonl")):
        for l in open(f):
            d = json.loads(l)
            k = f"{d['corpus']}/{d['speaker']}"
            per[k][1] += 1
            b = d["band"]
            per[k][0] += int(b["band_limited"] and b["cutoff_hz"] < CUTOFF_HZ)
    return {
        k: v
        for k, v in sorted(per.items())
        if v[1] >= MIN_FILES and v[0] / v[1] > MAJORITY
    }


def main():
    audio, art, gout, eout = sys.argv[1:5]
    a = json.load(open(audio))["embeddings"]
    d = a["duplicate_pairs_bayes"]
    assert d["count"] == len(d["pairs"]), "pair list truncated"
    groups = components([(p["a"], p["b"]) for p in d["pairs"]])
    json.dump(
        {
            "schema": "vocalotl-groups/1",
            "rule": "connected components of speaker pairs with ECAPA cosine >= threshold (equal-prior Bayes point of the genuine and impostor score densities)",
            "threshold": d["threshold"],
            "source": "data/validation/results/audio.json embeddings.duplicate_pairs_bayes (workflow run 48992569409)",
            "groups": groups,
        },
        open(gout, "w"),
        indent=1,
    )
    u = a["utterance_vs_loo_centroid"]
    assert u["speakers_flagged"] == len(u["flagged"])
    spk = {
        x["id"]: {
            "reason": "more than one voice under one id: utterance-vs-leave-one-out-centroid cosine below %.3f in %d of %d sampled utterances, above the binomial 99.9%% bound"
            % (u["threshold"], x["below"], x["n"]),
            "evidence": x,
        }
        for x in u["flagged"]
    }
    bl = band_limited_speakers(art)
    cues = {
        k: {
            "cues": SIBLING_CUES,
            "reason": f"{v[0]} of {v[1]} sampled files low-passed below {CUTOFF_HZ:.0f} Hz (more than {MAJORITY:.0%}): the /s/ band (3 to 7 kHz) is not fully recorded",
        }
        for k, v in bl.items()
        if k not in spk
    }
    json.dump(
        {"schema": "vocalotl-exclusions/1", "speakers": spk, "cue_blanks": cues},
        open(eout, "w"),
        indent=1,
    )
    print(
        f"{len(groups)} groups ({sum(map(len, groups))} speakers), {len(spk)} excluded, {len(cues)} speakers with blanked /s/ cues"
    )


if __name__ == "__main__":
    main()
