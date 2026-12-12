#!/usr/bin/env python3
"""Summarise a cues JSONL: one row per speaker (cues, tokens, quality) and the failure reasons. usage: summarize.py OUT.jsonl [...]"""

import collections, json, sys

rows, fails = [], collections.Counter()
n_utt = n_ok = 0
for p in sys.argv[1:]:
    for l in open(p):
        r = json.loads(l)
        if r["kind"] == "utterance":
            n_utt += 1
            n_ok += r["status"] == "ok"
        if r["status"] != "ok":
            fails[(r["kind"], r["reason"][:70])] += 1
        elif r["kind"] == "speaker":
            rows.append(r)
f = lambda v, n=2: "-" if v is None else f"{v:.{n}f}"
print(f"{n_ok}/{n_utt} utterances ok")
print(
    "speaker sex  utts  vowels  F0med  F0p90st  s      CI95            F2n    disp  hull   s-peak  s-cog  edge  SNR   conf"
)
for r in rows:
    c, q = r["cues"], r["quality"]
    ci = c["scale_ci95"]
    print(
        f"{r['speaker']:>7} {r['meta'].get('sex', '?'):>3} {r['n_utterances_ok']:>5} {q['n_vowel_tokens']:>7} {f(c['f0_median_hz'], 0):>6} {f(c['f0_p90_st_re100']):>7} "
        f"{f(c['scale'], 3)} [{f(ci[0], 3)},{f(ci[1], 3)}] {f(c['f2_norm_median'], 3):>6} {f(c['vowel_dispersion'], 3)} {f(c['vowel_hull_area'], 3)} "
        f"{f(c['s_peak_hz_median'], 0):>6} {f(c['s_cog_hz_median'], 0):>6} {f(c['s_peak_edge_frac']):>5} {f(q['snr_db'], 1):>5} {f(q['phone_conf_mean'])}"
    )
for (k, why), n in fails.most_common():
    print(f"FAILED {k}: {why} x{n}")
