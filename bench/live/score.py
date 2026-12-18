"""Score the live resonance candidates (docs/research/prereg-live-resonance.md). Standard library only.
   python3 -I bench/live/score.py bench/live/speakers.json explore|confirm live-0.jsonl[.gz] ...
explore: the calibration constants (median over explore speakers of mean live reading minus saved-take fuse) and the same table on explore.
confirm: the registered table with the constants from explore; scored once."""

import gzip, json, math, random, statistics as st, sys

LOA = math.log(1.076)  # the 7.6 % resonance change threshold of the app
CANDS = [("L1", 3.0), ("L1", 6.0), ("L2", 3.0), ("L2", 6.0), ("L3_iy", 1.0), ("L3_uw", 1.0)]
WARPS = {"warp0.90": 0.90, "warp0.95": 0.95, "warp1.05": 1.05, "warp1.10": 1.10}
F0X = ["f0x0.70", "f0x1.40"]
CHUNK_MS, LOOKAHEAD_MS = 150.0, 45.0


def load(paths):
    units = []
    for p in paths:
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt") as f:
            units += [json.loads(l) for l in f if l.strip()]
    return units


def run_of(u, stream, kind, w):
    s = u.get(f"stream_{stream}")
    if not s:
        return None
    for r in s["runs"]:
        if r["kind"] == kind and abs(r["window_s"] - w) < 1e-9:
            return r
    return None


def vals(r):
    return [v for v in r["value"] if v is not None] if r else []


def nonoverlap(r, w):
    """Readings at least one window apart (first reading, then the next one >= w s later)."""
    out, last = [], -1e9
    for i, v in enumerate(r["value"]):
        t = 0.1 * (i + 1)
        if v is not None and t - last >= w - 1e-9:
            out.append(v)
            last = t
    return out


def pearson(a, b):
    ma, mb = st.fmean(a), st.fmean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa > 0 and sb > 0 else float("nan")


def metrics(spk, base, var, kind, w, K):
    """spk: {id: sex}; base: {id: unit}; var: {(id, variant): unit}. Returns the registered quantities."""
    rows = []  # (id, sex, R, m, errors, nonoverlap sd)
    elig = got = 0
    costs = []
    for s, sex in spk.items():
        u = base.get(s)
        if not u or u.get("crit_b") != "fuse" or u.get("saved_b") is None:
            continue
        r = run_of(u, "b", kind, w)
        if r is None:
            continue
        costs += [c for c in r["cost_ms"] if c is not None]
        for v, e in zip(r["value"], r["eligible"]):
            if e:
                elig += 1
                got += v is not None
        x = [v - K for v in vals(r)]
        if not x:
            continue
        R = u["saved_b"]
        no = [v - K for v in nonoverlap(r, w)]
        rows.append((s, sex, R, st.fmean(x), [v - R for v in x], st.stdev(no) if len(no) >= 3 else None, u.get("saved_a")))
    out = {"n_speakers": len(rows), "coverage": got / elig if elig else float("nan")}
    if len(rows) < 6:
        return out
    d = [m - R for _, _, R, m, _, _, _ in rows]
    out["bias"] = st.fmean(d)
    bf = [m - R for _, sx, R, m, _, _, _ in rows if sx == "F"]
    bm = [m - R for _, sx, R, m, _, _, _ in rows if sx == "M"]
    out["bias_F"], out["bias_M"] = (st.fmean(bf) if bf else float("nan")), (st.fmean(bm) if bm else float("nan"))
    out["sex_bias_diff"] = out["bias_F"] - out["bias_M"]
    # within-sex correlation: deviations from each sex's mean, pooled
    a, b = [], []
    for sx in ("F", "M"):
        g = [(R, m) for _, s2, R, m, _, _, _ in rows if s2 == sx]
        if len(g) >= 3:
            mr, mm = st.fmean(x[0] for x in g), st.fmean(x[1] for x in g)
            a += [x[1] - mm for x in g]
            b += [x[0] - mr for x in g]
    out["r_within_sex"] = pearson(a, b)
    # Bland-Altman over single readings with speakers weighted equally
    means = [st.fmean(e) for *_, e, _, _ in [(r[0], r[1], r[2], r[3], r[4], r[5], r[6]) for r in rows]]
    within = [st.pvariance(r[4]) for r in rows]
    sd = math.sqrt(st.pvariance(means) + st.fmean(within))
    out["loa_lo"], out["loa_hi"] = st.fmean(means) - 1.96 * sd, st.fmean(means) + 1.96 * sd
    sds = [r[5] for r in rows if r[5] is not None]
    out["repeat_sd_median"] = st.median(sds) if sds else float("nan")
    out["n_repeat"] = len(sds)
    # secondary (not decisional): mean reading against the other take's saved-take scale
    da = [r[3] - r[6] for r in rows if r[6] is not None]
    out["vs_take_a_sd"] = st.stdev(da) if len(da) > 2 else float("nan")
    # cost and latency
    costs.sort()
    p95 = costs[int(0.95 * (len(costs) - 1))] if costs else float("nan")
    out["cost_p95_ms"] = p95
    out["latency_ms"] = CHUNK_MS + LOOKAHEAD_MS + 3 * p95
    # warps and F0 copies: live response on the copies' stream against the base speaker's stream of the same utterances
    num = den = numf = 0.0
    f0d = {v: [] for v in F0X}
    for s in spk:
        u = base.get(s)
        if not u:
            continue
        lb = vals(run_of(u, "w", kind, w))
        fb = u.get("saved_w")
        if not lb or fb is None:
            continue
        mb = st.fmean(lb)
        for v, alpha in list(WARPS.items()) + [(f, None) for f in F0X]:
            c = var.get((s, v))
            if not c:
                continue
            lv = vals(run_of(c, "w", kind, w))
            fv = c.get("saved_w")
            if not lv or fv is None:
                continue
            dl, df = st.fmean(lv) - mb, fv - fb
            if alpha is None:
                f0d[v].append(dl - df)
            else:
                la = math.log(alpha)
                num += dl * la
                numf += df * la
                den += la * la
    out["warp_slope"] = num / den if den else float("nan")
    out["warp_slope_fuse"] = numf / den if den else float("nan")
    for v in F0X:
        out[f"{v}_minus_fuse"] = st.fmean(f0d[v]) if f0d[v] else float("nan")
    out["_rows"] = rows
    return out


def verdict(m):
    c = {
        "bias": abs(m.get("bias", 9)) <= 0.02,
        "sex_bias_diff": abs(m.get("sex_bias_diff", 9)) <= 0.03,
        "r_within_sex": m.get("r_within_sex", -9) >= 0.80,
        "loa": m.get("loa_lo", -9) >= -LOA and m.get("loa_hi", 9) <= LOA,
        "repeat": m.get("repeat_sd_median", 9) <= 0.03,
        "coverage": m.get("coverage", 0) >= 0.90,
        "warp": 0.80 <= m.get("warp_slope", 0) <= 1.20 and m.get("warp_slope", 0) >= m.get("warp_slope_fuse", 9) - 0.10,
        "f0": all(abs(m.get(f"{v}_minus_fuse", 9)) <= 0.03 for v in F0X),
        "latency": m.get("cost_p95_ms", 99) <= 15 and m.get("latency_ms", 999) <= 250,
    }
    for k in c:  # NaN compares false: a quantity that could not be computed fails
        v = {"bias": m.get("bias"), "r_within_sex": m.get("r_within_sex"), "warp": m.get("warp_slope")}.get(k)
        if isinstance(v, float) and math.isnan(v):
            c[k] = False
    return c


def boot_ci(rows, f, n=2000, seed=1):
    rng = random.Random(seed)
    xs = []
    for _ in range(n):
        smp = [rows[rng.randrange(len(rows))] for _ in rows]
        try:
            xs.append(f(smp))
        except Exception:
            pass
    xs.sort()
    return xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]


def main():
    lst = json.load(open(sys.argv[1]))
    which = sys.argv[2]
    units = load(sys.argv[3:])
    base = {u["id"]: u for u in units if not u["variant"]}
    var = {(u["id"], u["variant"]): u for u in units if u["variant"]}
    spk_e = {s: sx for sx, ss in lst["explore"].items() for s in ss}
    spk_c = {s: sx for sx, ss in lst["confirm"].items() for s in ss}
    print(f"units {len(units)}; base speakers {len(base)}; fuse on B: {sum(1 for u in base.values() if u.get('crit_b') == 'fuse')}")
    # calibration constants on explore
    K = {}
    for kind, w in CANDS:
        d = []
        for s in spk_e:
            u = base.get(s)
            if u and u.get("crit_b") == "fuse":
                x = vals(run_of(u, "b", kind, w))
                if x:
                    d.append(st.fmean(x) - u["saved_b"])
        K[(kind, w)] = st.median(d) if d else 0.0
    print("calibration constants (explore):", {f"{k}@{w:g}": round(v, 4) for (k, w), v in K.items()})
    spk = spk_e if which == "explore" else spk_c
    res = {}
    print(f"\n{which}: {len(spk)} listed speakers")
    hdr = "cand n cover bias biasF biasM r_ws LoA repSD warp(fuse) f0x0.7 f0x1.4 p95ms latency | pass"
    print(hdr)
    for kind, w in CANDS:
        m = metrics(spk, base, var, kind, w, K[(kind, w)])
        res[(kind, w)] = m
        c = verdict(m)
        g = lambda k, f="{:+.3f}": f.format(m[k]) if k in m and m[k] == m[k] else "-"
        print(
            f"{kind}@{w:g} {m['n_speakers']} {m['coverage']:.2f} {g('bias')} {g('bias_F')} {g('bias_M')} {g('r_within_sex', '{:.2f}')} "
            f"[{g('loa_lo')},{g('loa_hi')}] {g('repeat_sd_median', '{:.3f}')} {g('warp_slope', '{:.2f}')}({g('warp_slope_fuse', '{:.2f}')}) "
            f"{g('f0x0.70_minus_fuse')} {g('f0x1.40_minus_fuse')} {g('cost_p95_ms', '{:.1f}')} {g('latency_ms', '{:.0f}')} | "
            + ("ALL" if all(c.values()) else "fail: " + ",".join(k for k, v in c.items() if not v))
        )
        rows = m.get("_rows")
        if rows and len(rows) >= 6:
            lo, hi = boot_ci(rows, lambda r: st.fmean(x[3] - x[2] for x in r))
            print(f"   bias 95% CI over speakers [{lo:+.3f}, {hi:+.3f}]; mean vs take A: sd {m['vs_take_a_sd']:.3f}; n repeat {m['n_repeat']}")
    # decision
    speech = [(k, w) for k, w in CANDS[:4] if all(verdict(res[(k, w)]).values())]
    held = all(all(verdict(res[(k, 1.0)]).values()) for k in ("L3_iy", "L3_uw"))
    if speech:
        best = min(speech, key=lambda kw: (kw[1], res[kw]["loa_hi"] - res[kw]["loa_lo"]))
        print(f"\nDecision ({which}): SHIP for running speech: {best[0]} with a {best[1]:g} s window")
    elif held:
        print(f"\nDecision ({which}): SHIP FOR HELD VOWELS ONLY (L3), pending a held-vowel check on pilot recordings")
    else:
        print(f"\nDecision ({which}): DON'T SHIP")


if __name__ == "__main__":
    main()
