#!/usr/bin/env python3
"""Analysis of docs/research/prereg-voice-quality-comparison.md: between-speaker spread against cross-session spread of
H1*-H2*, H2*-H4*, H1*-A3* and CPPS (vowel frames), on Common Voice dev speakers (folds 0-3) only.

  python3 -I bench/voice_quality_compare.py --phase explore|confirm --splits data/splits/m3_speakers_commonvoice.json \
      --limits LIMITS.json --ref-splits data/splits/m3_speakers.json --ref data/cues/librispeech.speakers.v3.jsonl \
      --ref data/cues/vctk.speakers.v3.jsonl --out OUT.md sessions_dev_*.jsonl

Input: the private per-session files (release cv-sessions of vocalotl/vocalotl-data); keep them outside the checkout.
Output: aggregates only (counts, ICC, SDC, shifts with intervals). No speaker id and no per-speaker value is printed or written.
Refuses any input whose name contains 'locked'. `--phase confirm` refuses to overwrite an existing output (scored once)."""

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

SEED = 20261217
SPLIT_SALT = "20261217:voicequality:"
EXPLORE_FRAC = 0.20
BOOT = 2000
MAX_SESSIONS = 3
MEASURES = {
    # name: (weight key, frame-count key)
    "H1*-H2*": ("h1h2_star_db", "n_frames_corrected"),
    "H2*-H4*": ("h2h4_star_db", "n_frames_h2h4_star"),
    "H1*-A3*": ("h1a3_star_db", "n_frames_h1a3_star"),
    "CPPS (vowels)": ("cpps_praat_vowels_db", "cpps_praat_vowels_frames"),
}
# pass criterion of the registration
ICC_MIN, ICC_LOW_MIN, SDC_RANGE_MAX, DEVICE_ICC_MIN, MIN_SPEAKERS = 0.70, 0.60, 0.70, 0.50, 60
SHIFT_POINT_MAX, SHIFT_CI_MAX = 0.5, 1.0


def fin(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


# ---------------------------------------------------------------- data

def load(paths):
    """{speaker: {'sex', 'sessions': [session line, ...]}}, sessions in file order of the session index."""
    spk = {}
    for p in paths:
        if "locked" in Path(p).name:
            sys.exit(f"refusing a locked file: {Path(p).name}")
        for line in open(p):
            j = json.loads(line)
            s = spk.setdefault(j["speaker"], {"sex": (j.get("meta") or {}).get("sex"), "sessions": {}})
            s["sessions"][int(j["session"])] = j
    for s in spk.values():
        s["sessions"] = [s["sessions"][k] for k in sorted(s["sessions"])]
    return spk


def usable(j, measure, limits):
    """The value of one measure of a session line under the app's rule (app/src/lib/voice.ts), or None."""
    if j.get("status") != "ok" or not j.get("complete"):
        return None
    w = (j.get("dsp") or {}).get("weight") or {}
    vk, ck = MEASURES[measure]
    v, n = w.get(vk), w.get(ck)
    if not fin(v) or n is None:
        return None
    minimum = limits["min_cpps_frames"] if vk.startswith("cpps") else limits["min_weight_frames"]
    if n < minimum:
        return None
    if not vk.startswith("cpps") and not fin(((j.get("dsp") or {}).get("f0") or {}).get("median_hz")):
        return None  # harmonics need a tracked pitch
    return float(v)


def f0_st(j):
    v = ((j.get("cues") or {}).get("f0g_median_st_re100"))
    return float(v) if fin(v) else None


def rate_key(j):
    return (j.get("native_rate_min"), j.get("native_rate_max"))


def split_speakers(spk):
    """Within each sex, order by sha256(salt + speaker); the first 20% are explore, the rest confirm."""
    out = {}
    for sex in ("F", "M"):
        ids = sorted((k for k, v in spk.items() if v["sex"] == sex), key=lambda k: hashlib.sha256((SPLIT_SALT + k).encode()).hexdigest())
        n = round(EXPLORE_FRAC * len(ids))
        for i, k in enumerate(ids):
            out[k] = "explore" if i < n else "confirm"
    return out


def speaker_table(spk, ids, measure, limits):
    """Per speaker: the up to MAX_SESSIONS largest usable sessions (table size, ties to the earlier session):
    list of (value, f0_st, rate_key, session index, size rank). Speakers with fewer than 2 are left out."""
    rows = {}
    drops = {"sessions": 0, "suppressed": 0}
    for k in ids:
        cand = []
        for idx, j in enumerate(spk[k]["sessions"]):
            if j.get("status") == "ok" and j.get("complete"):
                drops["sessions"] += 1
                v = usable(j, measure, limits)
                if v is None:
                    drops["suppressed"] += 1
                    continue
                cand.append((-(j.get("n_clips_table") or 0), idx, v, f0_st(j), rate_key(j)))
        cand.sort(key=lambda c: (c[0], c[1]))
        top = [(c, rank) for rank, c in enumerate(cand[:MAX_SESSIONS])]
        top.sort(key=lambda t: t[0][1])  # in session order
        if len(top) >= 2:
            rows[k] = [(c[2], c[3], c[4], c[1], rank) for c, rank in top]
    return rows, drops


# ---------------------------------------------------------------- statistics

def anova(groups):
    """(ICC(1,1) for unbalanced groups, between SD, within SD) of a list of arrays of session values."""
    a = len(groups)
    n = np.array([len(g) for g in groups], float)
    N = n.sum()
    means = np.array([np.mean(g) for g in groups])
    grand = sum(np.sum(g) for g in groups) / N
    msb = float(np.sum(n * (means - grand) ** 2) / (a - 1))
    msw = float(sum(np.sum((np.asarray(g) - m) ** 2) for g, m in zip(groups, means)) / (N - a))
    k0 = (N - np.sum(n ** 2) / N) / (a - 1)
    icc = (msb - msw) / (msb + (k0 - 1) * msw)
    return icc, math.sqrt(max(0.0, (msb - msw) / k0)), math.sqrt(msw)


def boot_ci(stat, items, rng, reps=BOOT):
    """Percentile 95% interval of stat(items resampled with replacement)."""
    n = len(items)
    vals = []
    for _ in range(reps):
        idx = rng.integers(0, n, n)
        v = stat([items[i] for i in idx])
        if v is not None and math.isfinite(v):
            vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if len(vals) > 0.9 * reps else (float("nan"), float("nan"))


def sdc(pairs):
    d = np.array([b - a for a, b in pairs])
    return 1.96 * float(np.std(d, ddof=1))  # = 1.96 sqrt(2) SEM with SEM = sd(d)/sqrt(2)


def p1090(means):
    return float(np.percentile(means, 90) - np.percentile(means, 10))


def residualise(rows):
    """Replace each session value by its residual from the within-sex regression on the session F0 (semitones)."""
    x = np.array([s[1] for r in rows for s in r if s[1] is not None])
    y = np.array([s[0] for r in rows for s in r if s[1] is not None])
    if len(x) < 10:
        return None
    b = np.polyfit(x, y, 1)
    return [[(s[0] - np.polyval(b, s[1]), s[1], s[2], s[3], s[4]) for s in r if s[1] is not None] for r in rows]


def analyse_sex(rows, rng):
    """All statistics of one measure in one sex. rows: list of per-speaker session lists."""
    groups = [[s[0] for s in r] for r in rows]
    out = {"n": len(rows), "sessions": sum(len(g) for g in groups)}
    if len(rows) < 5:
        return out
    icc, sb, sw = anova([np.array(g) for g in groups])
    out.update(icc=icc, sd_between=sb, sd_within=sw)
    out["icc_ci"] = boot_ci(lambda items: anova([np.array(g) for g in items])[0], groups, rng)
    pairs_all = []
    for r in rows:
        top2 = sorted((x for x in r if x[4] < 2), key=lambda x: x[3])  # the two largest sessions, in time order
        pairs_all.append(((top2[0][0], top2[1][0]), top2[0][2] != top2[1][2], (top2[0][1], top2[1][1])))
    pairs = [p[0] for p in pairs_all]
    out["sdc"] = sdc(pairs)
    out["sdc_ci"] = boot_ci(sdc, pairs, rng)
    out["mean_d"] = float(np.mean([b - a for a, b in pairs]))
    means = [np.mean(g) for g in groups]
    out["range_p1090"] = p1090(means)
    out["sdc_over_range"] = out["sdc"] / out["range_p1090"] if out["range_p1090"] > 0 else float("nan")
    # device-change proxy: a different native sample rate between the two sessions
    for name, flag in (("device_change", True), ("same_device", False)):
        sub = [p for p in pairs_all if p[1] == flag]
        out[name] = {"n": len(sub)}
        if len(sub) >= 5:
            g = [np.array(p[0]) for p in sub]
            out[name]["icc"] = anova(g)[0]
            out[name]["sdc"] = sdc([p[0] for p in sub])
    # F0-adjusted ICC and the share of cross-session change explained by the change of F0
    res = residualise(rows)
    if res:
        res = [r for r in res if len(r) >= 2]
        if len(res) >= 5:
            out["icc_f0_adjusted"] = anova([np.array([s[0] for s in r]) for r in res])[0]
    dd = [(p[0][1] - p[0][0], p[2][1] - p[2][0]) for p in pairs_all if p[2][0] is not None and p[2][1] is not None]
    if len(dd) >= 10:
        a = np.array(dd)
        out["share_of_change_explained_by_f0"] = float(np.corrcoef(a[:, 0], a[:, 1])[0, 1] ** 2)
    return out


def passes(res):
    """Pass criterion of the registration for one sex: (verdict, reasons)."""
    if res["n"] < MIN_SPEAKERS or "icc" not in res:
        return "not scorable", [f"fewer than {MIN_SPEAKERS} speakers with 2 usable sessions"]
    why = []
    if not res["icc"] >= ICC_MIN:
        why.append(f"ICC {res['icc']:.2f} < {ICC_MIN}")
    if not res["icc_ci"][0] >= ICC_LOW_MIN:
        why.append(f"ICC lower bound {res['icc_ci'][0]:.2f} < {ICC_LOW_MIN}")
    if not res["sdc_over_range"] <= SDC_RANGE_MAX:
        why.append(f"SDC/range {res['sdc_over_range']:.2f} > {SDC_RANGE_MAX}")
    dc = res.get("device_change", {})
    if dc.get("n", 0) >= MIN_SPEAKERS and not dc.get("icc", 0) >= DEVICE_ICC_MIN:
        why.append(f"device-change ICC {dc.get('icc', float('nan')):.2f} < {DEVICE_ICC_MIN}")
    return ("pass" if not why else "fail"), why


# ---------------------------------------------------------------- corpus shift

def ref_speakers(ref_paths, ref_splits, measure):
    """{corpus: [(sex, f0_st, value)]} for the dev-fold speakers of the reference corpora (v3 cue tables)."""
    split = json.load(open(ref_splits))
    dev = {(s["corpus"], s["speaker"]): s["label"] for s in split["speakers"] if s["fold"] not in ("test", "excluded")}
    vk = MEASURES[measure][0]
    out = {}
    for p in ref_paths:
        for line in open(p):
            j = json.loads(line)
            key = (j["corpus"], str(j["speaker"]))
            if key not in dev or j.get("status") != "ok":
                continue
            v = ((j.get("dsp") or {}).get("weight") or {}).get(vk)
            f = (j.get("cues") or {}).get("f0g_median_st_re100")
            if fin(v) and fin(f) and dev[key] in ("F", "M"):
                out.setdefault(j["corpus"], []).append((dev[key], float(f), float(v)))
    return out


def shift(cv, ref, sex, rng, sd_between):
    """Pooled shift (CV - reference) of the stratum medians, strata = F0 tercile within sex; interval by bootstrap of both groups."""
    c = [(f, v) for s, f, v in cv if s == sex]
    r = [(f, v) for s, f, v in ref if s == sex]
    if len(c) < 15 or len(r) < 15 or not sd_between > 0:
        return None
    edges = np.percentile([f for f, _ in c + r], [100 / 3, 200 / 3])

    def pooled(cc, rr):
        tot, w = 0.0, 0
        for lo, hi in ((-1e9, edges[0]), (edges[0], edges[1]), (edges[1], 1e9)):
            a = [v for f, v in cc if lo <= f < hi]
            b = [v for f, v in rr if lo <= f < hi]
            if len(a) >= 5 and len(b) >= 5:
                tot += len(a) * (np.median(a) - np.median(b))
                w += len(a)
        return tot / w if w else float("nan")

    point = pooled(c, r)
    vals = []
    for _ in range(BOOT):
        cc = [c[i] for i in rng.integers(0, len(c), len(c))]
        rr = [r[i] for i in rng.integers(0, len(r), len(r))]
        v = pooled(cc, rr)
        if math.isfinite(v):
            vals.append(v)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {"n_cv": len(c), "n_ref": len(r), "shift": point / sd_between, "ci": (lo / sd_between, hi / sd_between)}


def shift_ok(s):
    return s is not None and abs(s["shift"]) <= SHIFT_POINT_MAX and max(abs(s["ci"][0]), abs(s["ci"][1])) <= SHIFT_CI_MAX


# ---------------------------------------------------------------- report

def f(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{d}f}"


def ci(c, d=2):
    return f"[{f(c[0], d)}, {f(c[1], d)}]"


def run(args):
    limits = json.load(open(args.limits))
    spk = load(args.files)
    spk = {k: v for k, v in spk.items() if v["sex"] in ("F", "M")}
    assign = split_speakers(spk)
    ids = {sex: [k for k, v in spk.items() if v["sex"] == sex and assign[k] == args.phase] for sex in ("F", "M")}
    rng = np.random.default_rng(SEED)
    refs = [p for p in (args.ref or [])]
    lines = [
        f"# Voice-quality comparison, {args.phase} phase",
        "",
        f"Dev speakers of Common Voice folds 0-3 only. Limits: {json.dumps(limits)}. Seed {SEED}. Aggregates only.",
        "",
        f"Speakers with output: {len(spk)} (F {sum(v['sex']=='F' for v in spk.values())}, M {sum(v['sex']=='M' for v in spk.values())}); "
        f"this phase: F {len(ids['F'])}, M {len(ids['M'])}.",
        "",
    ]
    verdicts = {}
    for m in MEASURES:
        res, drops = {}, {}
        tab = {}
        for sex in ("F", "M"):
            rows, d = speaker_table(spk, ids[sex], m, limits)
            tab[sex] = rows
            drops[sex] = d
            res[sex] = analyse_sex(list(rows.values()), rng)
        verd = {sex: passes(res[sex]) for sex in res}
        overall = "pass" if all(v[0] == "pass" for v in verd.values()) else "fail"
        verdicts[m] = (overall, verd)
        lines += [f"## {m}", ""]
        lines.append("| | F | M |")
        lines.append("|---|---|---|")
        g = lambda sex, k: res[sex].get(k)
        lines.append(f"| speakers with 2+ usable sessions / complete sessions suppressed | {res['F']['n']} / {drops['F']['suppressed']} of {drops['F']['sessions']} | {res['M']['n']} / {drops['M']['suppressed']} of {drops['M']['sessions']} |")
        lines.append(f"| within-sex ICC(1,1) [95% bootstrap] | {f(g('F','icc'))} {ci(g('F','icc_ci') or (None, None))} | {f(g('M','icc'))} {ci(g('M','icc_ci') or (None, None))} |")
        lines.append(f"| between-speaker SD / within-speaker SD (dB) | {f(g('F','sd_between'))} / {f(g('F','sd_within'))} | {f(g('M','sd_between'))} / {f(g('M','sd_within'))} |")
        lines.append(f"| SDC (dB) [95% bootstrap] | {f(g('F','sdc'))} {ci(g('F','sdc_ci') or (None, None))} | {f(g('M','sdc'))} {ci(g('M','sdc_ci') or (None, None))} |")
        lines.append(f"| mean change, later minus earlier (dB) | {f(g('F','mean_d'))} | {f(g('M','mean_d'))} |")
        lines.append(f"| speaker 10th-90th percentile range (dB); SDC / range | {f(g('F','range_p1090'))}; {f(g('F','sdc_over_range'))} | {f(g('M','range_p1090'))}; {f(g('M','sdc_over_range'))} |")
        for key, label in (("device_change", "pairs with a device change"), ("same_device", "pairs with the same native rate")):
            lines.append(f"| {label}: n, ICC, SDC | " + " | ".join(
                f"{res[s][key]['n']}, {f(res[s][key].get('icc'))}, {f(res[s][key].get('sdc'))}" if key in res[s] else "n/a" for s in ("F", "M")) + " |")
        lines.append(f"| ICC after adjusting for session F0 | {f(g('F','icc_f0_adjusted'))} | {f(g('M','icc_f0_adjusted'))} |")
        lines.append(f"| share of cross-session change explained by change of F0 | {f(g('F','share_of_change_explained_by_f0'))} | {f(g('M','share_of_change_explained_by_f0'))} |")
        lines.append(f"| verdict | {verd['F'][0]}: {'; '.join(verd['F'][1]) or 'criterion met'} | {verd['M'][0]}: {'; '.join(verd['M'][1]) or 'criterion met'} |")
        lines += ["", f"**{m}: {overall.upper()}** (both sexes must meet the criterion)", ""]
        # corpus shift
        if refs and args.ref_splits:
            r = ref_speakers(refs, args.ref_splits, m)
            cv = []
            for sex in ("F", "M"):
                for row in tab[sex].values():
                    fs = [s[1] for s in row if s[1] is not None]
                    if fs:
                        cv.append((sex, float(np.mean(fs)), float(np.mean([s[0] for s in row]))))
            lines.append("Corpus shift, Common Voice minus reference, in Common Voice between-speaker SDs (strata: F0 tercile within sex):")
            lines.append("")
            lines.append("| reference | sex | n CV / n ref | shift | 95% interval | rule (|shift| <= 0.5, interval within 1.0) |")
            lines.append("|---|---|---|---|---|---|")
            for corp in sorted(r):
                oks = []
                for sex in ("F", "M"):
                    s = shift(cv, r[corp], sex, rng, g(sex, "sd_between"))
                    oks.append(shift_ok(s))
                    if s is None:
                        lines.append(f"| {corp} | {sex} | n/a | n/a | n/a | not computable |")
                    else:
                        lines.append(f"| {corp} | {sex} | {s['n_cv']} / {s['n_ref']} | {f(s['shift'])} | {ci(s['ci'])} | {'met' if shift_ok(s) else 'not met'} |")
                lines.append(f"| {corp} | both | | | | {'may enter comparisons' if all(oks) else 'not for comparisons'} |")
            lines.append("")
    lines += ["## Verdicts", ""]
    for m, (o, v) in verdicts.items():
        lines.append(f"- {m}: **{o}** (F {v['F'][0]}, M {v['M'][0]})")
    Path(args.out).write_text("\n".join(lines) + "\n")
    return verdicts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["explore", "confirm"], required=True)
    ap.add_argument("--splits", help="provenance only: the speaker lists in the input are the dev lists (folds 0-3) by construction")
    ap.add_argument("--limits", required=True, help='JSON {"min_weight_frames": 150, "min_cpps_frames": 1000}')
    ap.add_argument("--ref", action="append")
    ap.add_argument("--ref-splits")
    ap.add_argument("--out", required=True)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    if a.phase == "confirm" and Path(a.out).exists():
        sys.exit("confirm is scored once: output exists")
    run(a)


if __name__ == "__main__":
    main()
