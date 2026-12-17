#!/usr/bin/env python3
"""Analysis of docs/research/prereg-cue-repeatability.md: ICC, SDC and the registered pass criterion for F0 p90, F0 SD,
normalised F2, /s/ peak and vowel spread on Common Voice dev speakers (folds 0-3) only. Reuses the statistics and split of
bench/voice_quality_compare.py.

  python3 -I bench/cue_repeatability.py --phase explore|confirm --limits LIMITS.json --out OUT.md sessions_dev_*.jsonl

Aggregates only; refuses any input whose name contains 'locked'; `--phase confirm` refuses to overwrite an existing output."""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_quality_compare as V  # noqa: E402

# name: (key in cues, transform, usable-count key, limit name, display unit)
CUES = {
    "F0 p90": ("f0g_p90_st_re100", None, "f0g_uncensored_frames", "min_f0_frames", "st"),
    "F0 SD": ("f0g_sd_st", None, "f0g_uncensored_frames", "min_f0_frames", "st"),
    "Normalised F2": ("f2_norm_median", None, None, None, "f2n"),
    "/s/ peak": ("s_peak_hz_median", "ln", "s_n_tokens", "min_s_tokens", "Hz"),
    "Vowel spread": ("vowel_dispersion", None, "vowel_n_categories", "min_vowel_categories", "dispersion"),
}


def usable(j, cue, limits):
    """Session value (analysis scale) of one cue, or None."""
    if j.get("status") != "ok" or not j.get("complete"):
        return None
    key, tf, ck, lk, _ = CUES[cue]
    c = j.get("cues") or {}
    v = c.get(key)
    if not V.fin(v):
        return None
    if ck is not None and (c.get(ck) is None or c[ck] < limits[lk]):
        return None
    if tf == "ln":
        if v <= 0:
            return None
        v = math.log(v)
    return float(v)


def table(spk, ids, cue, limits):
    """As V.speaker_table, with this module's usable rule."""
    old = V.usable
    V.usable = lambda j, m, lim: usable(j, m, lim)
    try:
        return V.speaker_table(spk, ids, cue, lim_wrap(limits))
    finally:
        V.usable = old


def lim_wrap(limits):
    return limits


def display(cue, res, tab):
    """SDC in display units; for the /s/ peak: ratio and Hz at the median of the session values."""
    if "sdc" not in res:
        return "n/a"
    unit = CUES[cue][4]
    if CUES[cue][1] == "ln":
        vals = [s[0] for r in tab.values() for s in r]
        med = math.exp(float(np.median(vals)))
        return f"x/÷ {math.exp(res['sdc']):.2f} (about {med * (math.exp(res['sdc']) - 1):.0f} Hz at {med:.0f} Hz)"
    return f"{res['sdc']:.3f} {unit}"


def run(args):
    limits = json.load(open(args.limits))
    spk = V.load(args.files)
    spk = {k: v for k, v in spk.items() if v["sex"] in ("F", "M")}
    assign = V.split_speakers(spk)
    ids = {sex: [k for k, v in spk.items() if v["sex"] == sex and assign[k] == args.phase] for sex in ("F", "M")}
    rng = np.random.default_rng(V.SEED)
    missing = {c: sum(1 for v in spk.values() for j in v["sessions"] if (j.get("cues") or {}).get(CUES[c][0], "absent") == "absent") for c in CUES}
    lines = [f"# Cue repeatability, {args.phase} phase", "",
             f"Dev speakers of Common Voice folds 0-3 only. Limits: {json.dumps(limits)}. Seed {V.SEED}. Aggregates only.", "",
             f"Speakers with output: {len(spk)} (F {sum(v['sex']=='F' for v in spk.values())}, M {sum(v['sex']=='M' for v in spk.values())}); "
             f"this phase: F {len(ids['F'])}, M {len(ids['M'])}. Session lines lacking the cue key: {json.dumps(missing)}.", ""]
    verdicts, summary = {}, []
    for m in CUES:
        res, drops, tab = {}, {}, {}
        for sex in ("F", "M"):
            rows, d = table(spk, ids[sex], m, limits)
            tab[sex], drops[sex] = rows, d
            res[sex] = V.analyse_sex(list(rows.values()), rng)
        verd = {sex: V.passes(res[sex]) for sex in res}
        overall = "pass" if all(v[0] == "pass" for v in verd.values()) else "fail"
        verdicts[m] = (overall, verd)
        g = lambda sex, k: res[sex].get(k)
        u = "ln Hz" if CUES[m][1] == "ln" else CUES[m][4]
        lines += [f"## {m} (analysis scale: {u})", "", "| | F | M |", "|---|---|---|",
                  f"| speakers with 2+ usable sessions / complete sessions suppressed | {res['F']['n']} / {drops['F']['suppressed']} of {drops['F']['sessions']} | {res['M']['n']} / {drops['M']['suppressed']} of {drops['M']['sessions']} |",
                  f"| within-sex ICC(1,1) [95% bootstrap] | {V.f(g('F','icc'))} {V.ci(g('F','icc_ci') or (None, None))} | {V.f(g('M','icc'))} {V.ci(g('M','icc_ci') or (None, None))} |",
                  f"| between-speaker SD / within-speaker SD | {V.f(g('F','sd_between'),3)} / {V.f(g('F','sd_within'),3)} | {V.f(g('M','sd_between'),3)} / {V.f(g('M','sd_within'),3)} |",
                  f"| SDC, analysis scale [95% bootstrap] | {V.f(g('F','sdc'),3)} {V.ci(g('F','sdc_ci') or (None, None),3)} | {V.f(g('M','sdc'),3)} {V.ci(g('M','sdc_ci') or (None, None),3)} |",
                  f"| SDC in display units | {display(m, res['F'], tab['F'])} | {display(m, res['M'], tab['M'])} |",
                  f"| mean change, later minus earlier | {V.f(g('F','mean_d'),3)} | {V.f(g('M','mean_d'),3)} |",
                  f"| speaker 10th-90th percentile range; SDC / range | {V.f(g('F','range_p1090'),3)}; {V.f(g('F','sdc_over_range'))} | {V.f(g('M','range_p1090'),3)}; {V.f(g('M','sdc_over_range'))} |"]
        for key, label in (("device_change", "pairs with a device change"), ("same_device", "pairs with the same native rate")):
            lines.append(f"| {label}: n, ICC, SDC | " + " | ".join(
                f"{res[s][key]['n']}, {V.f(res[s][key].get('icc'))}, {V.f(res[s][key].get('sdc'),3)}" if key in res[s] else "n/a" for s in ("F", "M")) + " |")
        lines += [f"| ICC after adjusting for session F0 | {V.f(g('F','icc_f0_adjusted'))} | {V.f(g('M','icc_f0_adjusted'))} |",
                  f"| share of cross-session change explained by change of F0 | {V.f(g('F','share_of_change_explained_by_f0'))} | {V.f(g('M','share_of_change_explained_by_f0'))} |",
                  f"| verdict | {verd['F'][0]}: {'; '.join(verd['F'][1]) or 'criterion met'} | {verd['M'][0]}: {'; '.join(verd['M'][1]) or 'criterion met'} |", "",
                  f"**{m}: {overall.upper()}** (both sexes must meet the criterion)", ""]
    lines += ["## Verdicts", ""]
    for m, (o, v) in verdicts.items():
        lines.append(f"- {m}: **{o}** (F {v['F'][0]}, M {v['M'][0]}); shown as {'a number with its real-change band' if o == 'pass' else 'a number with an Experimental label and its noise band'}")
    Path(args.out).write_text("\n".join(lines) + "\n")
    return verdicts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["explore", "confirm"], required=True)
    ap.add_argument("--limits", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    if a.phase == "confirm" and Path(a.out).exists():
        sys.exit("confirm is scored once: output exists")
    run(a)


if __name__ == "__main__":
    main()
