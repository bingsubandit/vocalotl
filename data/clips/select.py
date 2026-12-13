#!/usr/bin/env python3
"""Choose the reference clip of every speaker of the app's reference table (rules in data/clips/README.md, "clips v2").

usage: select.py LIBRISPEECH.utterances.jsonl.gz VCTK.utterances.jsonl.gz OUT.json
The speaker set is the one app/scripts/prepare-data.mjs builds (dev folds, exclusions applied, status ok in the speaker tables).
A clip is one utterance or several consecutive clean utterances of one speaker joined in order with a 0.3 s gap.
"""

import gzip, json, math, os, re, statistics, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
TARGET_S = 15.0  # longest clip
GAP_S = 0.3  # silence between joined utterances
BAND_DB = 10 * math.log10(
    2
)  # about 3.0 dB: at most twice the noise power of the speaker's median utterance
RAINBOW = range(
    6, 25
)  # VCTK utterances 006 to 024: the Rainbow Passage (001 to 005: "Please call Stella")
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


def clean(r):
    """(snr, duration) of a clean utterance (status ok, no clipped samples, SNR known), else None."""
    q = r.get("quality") or {}
    snr = q.get("snr_db")
    if (
        r.get("status") != "ok"
        or snr is None
        or q.get("clip_frac", 1) != 0
        or not q.get("duration_s")
    ):
        return None
    return snr, q["duration_s"]


def total_s(items):
    return sum(i["dur"] for i in items) + GAP_S * (len(items) - 1)


def best_window(items, prefer_early=False):
    """items: eligible utterances of one group, each {utt, idx, dur, snr}. The best run of consecutive indices
    (idx step 1, in order) whose length, gaps included, is at most TARGET_S: the longest (lengths within 1 s count as equal),
    then (prefer_early) the earliest start, else the highest mean SNR, then the first id. None when no utterance fits."""
    items = sorted(items, key=lambda i: i["idx"])
    best = None
    for a in range(len(items)):
        for b in range(a, len(items)):
            w = items[a : b + 1]
            if w[-1]["idx"] - w[0]["idx"] != len(w) - 1:
                break
            t = total_s(w)
            if t > TARGET_S:
                break
            snr = sum(i["snr"] for i in w) / len(w)
            key = (-math.floor(t), w[0]["idx"] if prefer_early else -snr, w[0]["utt"])
            if best is None or key < best[0]:
                best = (key, w)
    return best[1] if best else None


def acceptable(pool):
    """Utterances whose noise power is at most twice that of the pool's median utterance (SNR >= median - BAND_DB).
    The median, not the best: the SNR estimate has outliers up to 100 dB at the top, which would leave few utterances."""
    med = statistics.median(u["snr"] for u in pool)
    return [u for u in pool if u["snr"] >= med - BAND_DB]


def choose(utts, rainbow=False):
    """utts: all of one speaker's clean utterances as {utt, group, idx, dur, snr}. Returns (window, how) or None.
    Eligible: see acceptable(). The pool is all the speaker's utterances; for VCTK (rainbow=True)
    first the Rainbow Passage utterances (group "a", band against the median of the passage), the others only when the passage
    gives nothing. Within a pool the best window of one group (LibriSpeech: one chapter) wins."""
    pools = [("rainbow", [u for u in utts if u["group"] == "a"])] if rainbow else []
    pools.append(
        (
            "other" if rainbow else "chapter",
            [u for u in utts if not rainbow or u["group"] != "a"],
        )
    )
    for how, pool in pools:
        if not pool:
            continue
        ok = acceptable(pool)
        groups = {}
        for u in ok:
            groups.setdefault(u["group"], []).append(u)
        best = None
        for g in sorted(groups):
            w = best_window(groups[g], prefer_early=how == "rainbow")
            if w:
                key = (
                    -math.floor(total_s(w)),
                    -sum(i["snr"] for i in w) / len(w),
                    w[0]["utt"],
                )
                if best is None or key < best[0]:
                    best = (key, w)
        if best:
            return best[1], how
        # every in-band utterance is longer than TARGET_S: the shortest one
        return [min(ok, key=lambda u: (u["dur"], u["utt"]))], "long"
    return None


def load(path, corpus, want):
    by = {}
    for line in gzip.open(path, "rt"):
        r = json.loads(line)
        key = f"{corpus}/{r['speaker']}"
        c = clean(r) if key in want else None
        if not c:
            continue
        utt = r["utt"]
        if corpus == "librispeech":
            spk, chap, idx = utt.split("-")
            group, idx = chap, int(idx)
        else:
            idx = int(utt.split("_")[1])
            group = "a" if idx in RAINBOW else "b" if idx < 6 else "c"
        by.setdefault(key, []).append(
            {"utt": utt, "group": group, "idx": idx, "snr": c[0], "dur": c[1]}
        )
    return by


def entry(win, how):
    return {
        "parts": [i["utt"] for i in win],
        "snr_db": [round(i["snr"], 2) for i in win],
        "dur_s": round(total_s(win), 2),
        "how": how,
    }


def main(ls_path, vctk_path, out_path):
    want = set(reference_speakers())
    sel = {}
    for path, corpus in ((ls_path, "librispeech"), (vctk_path, "vctk")):
        for key, utts in load(path, corpus, want).items():
            res = choose(utts, rainbow=corpus == "vctk")
            if res:
                sel[key] = entry(*res)
    missing = sorted(want - set(sel))
    result = {
        "schema": "vocalotl-clips-selection/2",
        "n_reference": len(want),
        "n_selected": len(sel),
        "target_s": TARGET_S,
        "gap_s": GAP_S,
        "band_db": round(BAND_DB, 3),
        "missing": missing,
        "clips": dict(sorted(sel.items())),
    }
    json.dump(result, open(out_path, "w"), indent=0, sort_keys=False)
    print(
        f"{len(sel)} of {len(want)} reference speakers have a clip; {len(missing)} without"
    )


if __name__ == "__main__":
    main(*sys.argv[1:4])
