#!/usr/bin/env python3
"""Agreement of the pipeline's vowel alignment with the Montreal Forced Aligner on random dev utterances (alignment check 1).
Usage: mfa_compare.py MFA_IN_DIR MFA_OUT_DIR OUT.json
MFA_IN_DIR/<corpus>/<speaker>/<utt>.ours.json holds the pipeline's vowel intervals (data/validation audio_shard.py measure);
MFA_OUT_DIR/<corpus>/<speaker>/<utt>.TextGrid is MFA's long-format TextGrid (phones tier, ARPAbet without stress).
Metrics, per corpus (speaker-cluster bootstrap CI): vowels matched after label-sequence alignment (difflib), midpoint of each vowel inside the other
aligner's interval (both directions), start and end differences (median absolute, share within 20 ms and 50 ms).
This is agreement, not accuracy: MFA is not the truth (eval_human/RESULTS.md: against human labels the pipeline aligner is 94.3% and MFA 95.7% on the
vowel-midpoint criterion). Item 4 of the plan (human labels) is that file; it is cited, not repeated."""

import collections, difflib, glob, json, os, re, sys

import numpy as np

VOWELS = {"AA", "AE", "AH", "AO", "EH", "ER", "IH", "IY", "UH", "UW"}


def parse_textgrid(path, tier="phones"):
    """Intervals [(label, xmin, xmax)] of the named tier of a long-format TextGrid."""
    txt = open(path, encoding="utf-8").read()
    parts = re.split(r"\n\s*item \[\d+\]:", txt)
    for p in parts:
        m = re.search(r'name = "([^"]*)"', p)
        if m and m.group(1) == tier:
            return [
                (mm.group(3), float(mm.group(1)), float(mm.group(2)))
                for mm in re.finditer(
                    r'xmin = ([\d.eE+-]+)\s*\n\s*xmax = ([\d.eE+-]+)\s*\n\s*text = "([^"]*)"',
                    p,
                )
            ]
    return []


def strip_stress(l):
    return re.sub(r"\d", "", l).upper()


def match_vowels(ours, theirs):
    """Pair intervals by aligning the two label sequences; unmatched ones are dropped. ours/theirs: [(label, start, end)]."""
    a, b = [x[0] for x in ours], [x[0] for x in theirs]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            pairs += [(ours[i1 + k], theirs[j1 + k]) for k in range(i2 - i1)]
    return pairs


def compare(pairs):
    mid = lambda iv: (iv[1] + iv[2]) / 2
    r = {"mid_ours_in_mfa": [], "mid_mfa_in_ours": [], "d_start": [], "d_end": []}
    for o, m in pairs:
        r["mid_ours_in_mfa"].append(m[1] <= mid(o) <= m[2])
        r["mid_mfa_in_ours"].append(o[1] <= mid(m) <= o[2])
        r["d_start"].append(abs(o[1] - m[1]))
        r["d_end"].append(abs(o[2] - m[2]))
    return r


def main():
    din, dout, out = sys.argv[1:4]
    res = {}
    rng = np.random.default_rng(20261212)
    for cdir in sorted(glob.glob(os.path.join(din, "*"))):
        corpus = os.path.basename(cdir)
        per = collections.defaultdict(lambda: collections.defaultdict(list))
        n_utt = n_missing = n_ours = n_mfa = n_pairs = 0
        for f in sorted(glob.glob(os.path.join(cdir, "*", "*.ours.json"))):
            spk, utt = f.split(os.sep)[-2], os.path.basename(f)[: -len(".ours.json")]
            tg = os.path.join(dout, corpus, spk, utt + ".TextGrid")
            if not os.path.exists(tg):
                n_missing += 1
                continue
            n_utt += 1
            ours = [(v[0], v[1], v[2]) for v in json.load(open(f))["vowels"]]
            mfa = [
                (strip_stress(l), a, b)
                for l, a, b in parse_textgrid(tg)
                if strip_stress(l) in VOWELS
            ]
            n_ours += len(ours)
            n_mfa += len(mfa)
            pr = match_vowels(ours, mfa)
            n_pairs += len(pr)
            for k, v in compare(pr).items():
                per[spk][k] += v
        if not n_utt:
            continue
        spks = sorted(per)

        def stat(k, fn, ix=None):
            ix = spks if ix is None else ix
            return fn(np.concatenate([np.array(per[s][k], float) for s in ix]))

        def ci(k, fn):
            bs = [
                stat(k, fn, [spks[i] for i in rng.integers(0, len(spks), len(spks))])
                for _ in range(500)
            ]
            return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]

        mean, med = np.mean, np.median
        res[corpus] = {
            "utterances": n_utt,
            "missing_textgrids": n_missing,
            "vowels_ours": n_ours,
            "vowels_mfa": n_mfa,
            "vowels_matched": n_pairs,
            "matched_frac_of_ours": n_pairs / max(n_ours, 1),
            "midpoint_ours_inside_mfa": {
                "value": float(stat("mid_ours_in_mfa", mean)),
                "ci95": ci("mid_ours_in_mfa", mean),
            },
            "midpoint_mfa_inside_ours": {
                "value": float(stat("mid_mfa_in_ours", mean)),
                "ci95": ci("mid_mfa_in_ours", mean),
            },
            "start_abs_diff_median_s": float(stat("d_start", med)),
            "end_abs_diff_median_s": float(stat("d_end", med)),
            "start_within_20ms": float(stat("d_start", lambda x: np.mean(x <= 0.02))),
            "end_within_20ms": float(stat("d_end", lambda x: np.mean(x <= 0.02))),
            "start_within_50ms": float(stat("d_start", lambda x: np.mean(x <= 0.05))),
            "end_within_50ms": float(stat("d_end", lambda x: np.mean(x <= 0.05))),
        }
    json.dump(res, open(out, "w"), indent=1, sort_keys=True)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
