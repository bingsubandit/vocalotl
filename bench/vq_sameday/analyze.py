"""Same-day repeat noise bands (docs/research/prereg-vq-sameday.md). Standard library only.

    python3 -I analyze.py --pair NAME:CUES.jsonl:TAKE_A:TAKE_B [--pair ...] [--json OUT.json]

CUES.jsonl: vocalotl-cues output whose speaker lines are named `<speaker>-<take>`. For each corpus (NAME), measure and sex:
d = value(take b) - value(take a) per speaker with both takes usable; SDC = 1.96 * sqrt(2) * SEM with SEM = SD(d) / sqrt(2),
so SDC = 1.96 * SD(d); speaker bootstrap (2,000 draws, percentile 95%). Prints Markdown tables of aggregates only."""

import argparse, json, math, random, statistics

SEED = 20261218
DRAWS = 2000
MIN_PAIRS = 30
F0_GATE_ST = 3.8  # the app compares weight and breathiness only within this pitch distance (VQ_F0_RANGE_ST)
MIN_WEIGHT_FRAMES = 150  # app VOICE_LIMITS
MIN_CPPS_FRAMES = 1000
MIN_F0_FRAMES = 200  # app MIN_F0_VOICED_S (2 s of uncensored voiced frames)


def fin(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def f0_st(line):
    c = line.get("cues") or {}
    v = c.get("f0g_median_st_re100")
    n = c.get("f0g_uncensored_frames") or 0
    return v if fin(v) and n >= MIN_F0_FRAMES else None


def value(line, measure):
    """The app's reading of one take, or None when the app would suppress it."""
    if line.get("status") != "ok":
        return None
    w = (line.get("dsp") or {}).get("weight") or {}
    c = line.get("cues") or {}
    if measure == "weight":
        v, n = w.get("h1h2_star_db"), w.get("n_frames_corrected") or 0
        f0 = c.get("f0g_median_hz")
        return v if fin(v) and n >= MIN_WEIGHT_FRAMES and fin(f0) and f0 > 0 else None
    if measure == "breath":
        v, n = w.get("cpps_praat_vowels_db"), w.get("cpps_praat_vowels_frames") or 0
        return v if fin(v) and n >= MIN_CPPS_FRAMES else None
    if measure == "pitch":
        return f0_st(line)
    if measure == "resonance":
        s = c.get("scale")
        return 100 * math.log(s) if fin(s) and s > 0 else None
    raise ValueError(measure)


MEASURES = [("weight", "H1*-H2*", "dB"), ("breath", "CPPS (vowels)", "dB"), ("pitch", "pitch (median F0)", "st"),
            ("resonance", "resonance (ln scale x 100)", "%")]


def load(path, take_a, take_b):
    """{speaker: {'sex', 'a': line, 'b': line}} from the speaker lines."""
    out = {}
    for l in open(path, encoding="utf-8"):
        d = json.loads(l)
        if d.get("kind") != "speaker":
            continue
        spk, take = d["speaker"].rsplit("-", 1)
        if take not in (take_a, take_b):
            continue
        r = out.setdefault(spk, {"sex": (d.get("meta") or {}).get("sex")})
        r["a" if take == take_a else "b"] = d
    return out


def sdc(ds):
    return 1.96 * statistics.stdev(ds) if len(ds) >= 2 else float("nan")


def robust_sdc(ds):
    m = statistics.median(ds)
    return 1.96 * 1.4826 * statistics.median([abs(x - m) for x in ds])


def pct(xs, q):
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def boot(ds, fn, rng):
    vals = [fn([ds[rng.randrange(len(ds))] for _ in ds]) for _ in range(DRAWS)]
    return pct(vals, 0.025), pct(vals, 0.975)


def cell(rows, measure, sex, rng):
    """Aggregates of one corpus x measure x sex."""
    both = [r for r in rows.values() if r.get("sex") == sex and "a" in r and "b" in r]
    out = {"speakers": len(both)}
    va = [(value(r["a"], measure), value(r["b"], measure), r) for r in both]
    usable = [(a, b, r) for a, b, r in va if a is not None and b is not None]
    out["suppressed_takes"] = sum((a is None) + (b is None) for a, b, _ in va)
    if measure in ("weight", "breath"):
        kept = []
        for a, b, r in usable:
            fa, fb = f0_st(r["a"]), f0_st(r["b"])
            if fa is not None and fb is not None and abs(fb - fa) > F0_GATE_ST:
                continue
            kept.append((a, b, r))
        out["f0_gated"] = len(usable) - len(kept)
        usable = kept
    ds = [b - a for a, b, _ in usable]
    out["pairs"] = len(ds)
    out["scorable"] = len(ds) >= MIN_PAIRS
    if len(ds) >= 2:
        out["sdc"] = sdc(ds)
        out["sdc_ci"] = boot(ds, sdc, rng)
        out["mean_d"] = statistics.fmean(ds)
        out["mean_d_ci"] = boot(ds, statistics.fmean, rng)
        out["sd_d"] = statistics.stdev(ds)
        out["robust_sdc"] = robust_sdc(ds)
        out["abs_d_p95"] = pct([abs(x) for x in ds], 0.95)
    return out


def analyse(pairs):
    rng = random.Random(SEED)
    res = {}
    for name, path, ta, tb in pairs:
        rows = load(path, ta, tb)
        res[name] = {m: {s: cell(rows, m, s, rng) for s in ("F", "M")} for m, _, _ in MEASURES}
    return res


def f(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def markdown(res):
    out = []
    for m, label, unit in MEASURES:
        out.append(f"#### {label} ({unit})\n")
        out.append("| corpus | sex | speakers with both takes | takes suppressed | pitch-gated | pairs | SDC [95% CI] | robust SDC | mean d [95% CI] | 95th pct of abs d |")
        out.append("|---|---|---|---|---|---|---|---|---|---|")
        for name, r in res.items():
            for s in ("F", "M"):
                c = r[m][s]
                ci = c.get("sdc_ci", (None, None))
                mci = c.get("mean_d_ci", (None, None))
                out.append(
                    f"| {name} | {s} | {c['speakers']} | {c['suppressed_takes']} | {c.get('f0_gated', '-')} | {c['pairs']}"
                    f"{'' if c['scorable'] else ' (not scorable)'} | {f(c.get('sdc'))} [{f(ci[0])}, {f(ci[1])}] | {f(c.get('robust_sdc'))}"
                    f" | {f(c.get('mean_d'))} [{f(mci[0])}, {f(mci[1])}] | {f(c.get('abs_d_p95'))} |")
        out.append("")
    return "\n".join(out)


def band(res, measure):
    """Registered rule: the largest upper 95% end over scorable corpus x sex cells, rounded up to 0.1; None if a sex has no
    scorable cell."""
    for s in ("F", "M"):
        if not any(r[measure][s]["scorable"] for r in res.values()):
            return None
    ups = [r[measure][s]["sdc_ci"][1] for r in res.values() for s in ("F", "M") if r[measure][s]["scorable"]]
    return math.ceil(max(ups) * 10 - 1e-9) / 10


def agree(res, measure, ratio=1.5):
    """Provisional label may go: every corpus x sex cell scorable and, per sex, the larger corpus SDC at most `ratio` times
    the smaller."""
    for s in ("F", "M"):
        cells = [r[measure][s] for r in res.values()]
        if len(cells) < 2 or not all(c["scorable"] for c in cells):
            return False
        v = [c["sdc"] for c in cells]
        if max(v) > ratio * min(v):
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", action="append", required=True, help="NAME:CUES.jsonl:TAKE_A:TAKE_B")
    ap.add_argument("--json")
    a = ap.parse_args()
    pairs = [p.split(":") for p in a.pair]
    res = analyse(pairs)
    print(markdown(res))
    dec = {m: {"band": band(res, m), "corpora_agree": agree(res, m)} for m in ("weight", "breath")}
    print("Rule inputs:", json.dumps(dec))
    if a.json:
        json.dump({"results": res, "rule": dec}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
