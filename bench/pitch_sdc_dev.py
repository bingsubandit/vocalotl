#!/usr/bin/env python3
"""Dev analysis of docs/research/prereg-pitch-sdc-alerts-DRAFT.md: pitch and resonance cross-session SDC, k-session alert
rules, false-alert rates and sensitivity to sustained shifts, on the dev speakers (folds 0-3) only.

  python3 -I bench/pitch_sdc_dev.py --splits data/splits/m3_speakers_commonvoice.json --out results.md sessions_dev_*.jsonl

Input: the private per-session files (release cv-sessions of vocalotl/vocalotl-data); keep them outside the checkout.
Output: aggregates only (counts, SDC, thresholds, rates with intervals). No speaker id and no per-speaker value is printed.
Refuses any input whose name contains 'locked'."""

import argparse
import math
import sys
from pathlib import Path

import warnings

import numpy as np
from scipy.stats import beta

warnings.filterwarnings("ignore", message="All-NaN slice")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pitch_sdc_load as L  # noqa: E402

K = 6  # looks up to session K
NS = (2, 3)
MIN_ALERT_SPEAKERS = 50
REPS = 200  # padded redraws per speaker
BOOT = 2000
ALPHA_FA = 0.05
PITCH_SHIFTS = (0.5, 1.0, 2.0, 3.0)  # semitones
RES_SHIFTS = (0.02, 0.03, 0.05)  # relative change of the scale


def cp(k, n, a=0.05):
    if n == 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - a / 2, k + 1, n - k)
    return lo, hi


def sessions_of(s, measure):
    """[(index, n_clips_table, value, native_rate_max, hum_flag)] for usable sessions with >= 12 clips in the table."""
    out = []
    for j in s["sessions"]:
        if j["n_clips_table"] < 12:
            continue
        v = L.pitch(j) if measure == "pitch" else L.reson(j)
        if v is None:
            continue
        h = j["dsp"]["hum"]
        hum = bool(h.get("found")) and (j["cues"].get("hum_found_frac") or 0) >= 0.5
        out.append((int(j["session"]), j["n_clips_table"], v, j["native_rate_max"], hum))
    return out


def pair(ss):
    """The two largest sessions (ties to the earlier one), as (earlier, later)."""
    big = sorted(ss, key=lambda t: (-t[1], t[0]))[:2]
    a, b = sorted(big, key=lambda t: t[0])
    return a, b


def boot_sdc(d, rng, scale):
    """SDC = 1.96 sd(d), with a speaker bootstrap interval; scale converts (1 for st, expm1 for log scale)."""
    d = np.asarray(d)
    if len(d) < 3:
        return None
    point = 1.96 * d.std(ddof=1)
    idx = rng.integers(0, len(d), size=(BOOT, len(d)))
    bs = 1.96 * d[idx].std(axis=1, ddof=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    f = (lambda x: x) if scale == "st" else math.expm1
    bm = d[idx].mean(axis=1)
    return dict(n=len(d), sdc=f(point), lo=f(lo), hi=f(hi), mean=d.mean(), mlo=np.percentile(bm, 2.5), mhi=np.percentile(bm, 97.5), sd=d.std(ddof=1))


def fmt_sdc(r, scale):
    if r is None:
        return "n too small"
    if scale == "st":
        return f"{r['sdc']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}] st (n {r['n']})"
    return f"{100*r['sdc']:.2f}% [{100*r['lo']:.2f}, {100*r['hi']:.2f}] (n {r['n']})"


# ---------- alert rule ----------


def look_stats(X, n):
    """X: [M, K] (NaN past the end). For looks t = 1+n..K: stat_t = |mean(last n) - B| if all n on one side of B else 0; NaN if unavailable."""
    B = X[:, 0]
    out = np.full((X.shape[0], K - n), np.nan)  # column c is look t = n + 1 + c
    for c in range(K - n):
        t = n + 1 + c
        W = X[:, t - n : t] - B[:, None]
        same = (W > 0).all(axis=1) | (W < 0).all(axis=1)
        st = np.where(same, np.abs(W.mean(axis=1)), 0.0)
        out[:, c] = np.where(np.isnan(W).any(axis=1), np.nan, st)
    return out


def threshold(T, alpha=ALPHA_FA):
    """Smallest c with mean(T > c) <= alpha."""
    T = np.sort(T[~np.isnan(T)])[::-1]
    m = int(math.floor(alpha * len(T)))
    return float(T[m]) if m < len(T) else 0.0


def real_matrix(seqs):
    X = np.full((len(seqs), K), np.nan)
    for i, v in enumerate(seqs):
        v = v[:K]
        X[i, : len(v)] = v
    return X


def padded(seqs, rng, reps):
    """[reps * len(seqs), K]: real sessions, then redraws of the speaker's own values (no drift: optimistic)."""
    rows, owner = [], []
    for i, v in enumerate(seqs):
        v = np.asarray(v[:K], dtype=float)
        for _ in range(reps):
            x = np.empty(K)
            x[: len(v)] = v
            x[len(v) :] = rng.choice(v, size=K - len(v), replace=True)
            rows.append(x)
            owner.append(i)
    return np.array(rows), np.array(owner)


def fa_rate(T, owner, c, rng, nsp):
    """Share of speakers (mean over their redraws) with an alert at c, plus a speaker-bootstrap interval."""
    a = (np.where(np.isnan(T), 0.0, T) > c).astype(float)
    per = np.bincount(owner, weights=a, minlength=nsp) / np.maximum(np.bincount(owner, minlength=nsp), 1)
    idx = rng.integers(0, nsp, size=(1000, nsp))
    bs = per[idx].mean(axis=1)
    return per.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def shift_sens(X, owner, n, c, y, rng, nsp, relative):
    """Sensitivity: a shift of +-y starts at a random session j in 2..K-n+1; alert counted at looks j..j+n-1 (>= 1+n)."""
    M = X.shape[0]
    j = rng.integers(2, K - n + 2, size=M)  # 1-indexed session where the shift begins
    sign = rng.choice([-1.0, 1.0], size=M)
    add = np.log1p(sign * y) if relative else sign * y
    Xs = X.copy()
    for s in range(K):
        Xs[:, s] = np.where(s + 1 >= j, Xs[:, s] + add, Xs[:, s])
    S = look_stats(Xs, n)
    hit = np.zeros(M, dtype=bool)
    for cidx in range(K - n):
        t = n + 1 + cidx
        win = (t >= j) & (t <= j + n - 1)
        hit |= win & (np.where(np.isnan(S[:, cidx]), 0.0, S[:, cidx]) > c)
    per = np.bincount(owner, weights=hit.astype(float), minlength=nsp) / np.maximum(np.bincount(owner, minlength=nsp), 1)
    idx = rng.integers(0, nsp, size=(1000, nsp))
    bs = per[idx].mean(axis=1)
    return per.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def pct(r):
    return f"{100*r[0]:.1f}% [{100*r[1]:.1f}, {100*r[2]:.1f}]"


def alert_section(measure, spk, rng, w, sdc_point):
    rel = measure == "reson"
    unit = "% of the scale" if rel else "st"
    seqs_all = []  # (fold, sex, values) for speakers with >= 2 usable sessions of >= 12 clips
    for s in spk.values():
        ss = sessions_of(s, measure)
        if len(ss) >= 2:
            seqs_all.append((s["fold"], s["sex"], [t[2] for t in sorted(ss, key=lambda t: t[0])]))
    nsp = len(seqs_all)
    w(f"\n### Alert rules, {'resonance (log scale, fuse)' if rel else 'pitch (semitones)'}\n")
    w(f"Speakers with at least 2 usable sessions: {nsp}. Looks at sessions 1+n..{K}; threshold c_n = smallest value with a dev false-alert rate of at most {int(ALPHA_FA*100)}%.\n")
    w("| n | speakers with 1+n sessions | sequence set used for c_n | c_n | c_n / two-session SDC | false alerts at c_n, padded sequences (in-sample) | leave-one-fold-out false alerts (held-out fold) |")
    w("|---|---|---|---|---|---|---|")
    seqs = [v for _, _, v in seqs_all]
    folds = np.array([f for f, _, _ in seqs_all])
    pad, owner = padded(seqs, rng, REPS)
    Xr = real_matrix(seqs)
    sdc_pair = None
    cs = {}
    for n in NS:
        reach = int(sum(len(v) >= 1 + n for v in seqs))
        Tr = np.nanmax(look_stats(Xr, n), axis=1) if reach else np.array([])
        Tr_valid = Tr[~np.isnan(Tr)] if reach else Tr
        Tp = np.nanmax(look_stats(pad, n), axis=1)
        use_real = reach >= MIN_ALERT_SPEAKERS
        c = threshold(Tr_valid) if use_real else threshold(Tp)
        cpad = threshold(Tp)
        cs[n] = c
        rate_p = fa_rate(Tp, owner, c, rng, nsp)
        # leave one fold out: c from the other folds' padded sequences, false alerts on the held-out fold
        lofo = []
        for f in sorted(set(folds)):
            tr = np.isin(owner, np.where(folds != f)[0])
            te = ~tr
            cf = threshold(Tp[tr])
            lofo.append(f"fold {f}: {100*np.mean(Tp[te] > cf):.1f}% (c {fmt_c(cf, rel)})")
        w(f"| {n} | {reach} | {'real sessions' if use_real else 'padded to 6 by redrawing own values (no drift, optimistic)'} | {fmt_c(c, rel)} (padded-only: {fmt_c(cpad, rel)}) | {c / sdc_point:.2f} | {pct(rate_p)} | {'; '.join(lofo)} |")
        if reach:
            ra = float(np.mean(Tr_valid > c)) if len(Tr_valid) else float("nan")
            lo, hi = cp(int((Tr_valid > c).sum()), len(Tr_valid))
            w(f"|   | real sequences only: {len(Tr_valid)} speakers | real sessions | same c | - | {100*ra:.1f}% [{100*lo:.1f}, {100*hi:.1f}] (Clopper-Pearson) | |")
    w("")
    # sensitivity
    w(f"Known-shift arm (padded sequences, no drift; the shift is added to the values only, so the F0-formant coupling is not modelled). Share alerted within n sessions of the start, speaker-bootstrap 95% interval.\n")
    shifts = RES_SHIFTS if rel else PITCH_SHIFTS
    w("| shift | " + " | ".join(f"n = {n} (c {fmt_c(cs[n], rel)})" for n in NS) + " |")
    w("|---|" + "---|" * len(NS))
    for y in shifts:
        cells = []
        for n in NS:
            r = shift_sens(pad, owner, n, cs[n], y, rng, nsp, rel)
            cells.append(pct(r))
        w(f"| {'+-%d%%' % round(100*y) if rel else '+-%.1f st' % y} | " + " | ".join(cells) + " |")
    return cs, seqs_all


def fmt_c(c, rel):
    return f"{100*math.expm1(c):.2f}%" if rel else f"{c:.2f} st"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    if any("locked" in f for f in a.files):
        sys.exit("locked files are never read by this script")
    spk = L.load(a.splits, a.files)
    dev = {k: s for k, s in spk.items() if s["fold"] in ("0", "1", "2", "3")}
    if len(dev) != len(spk):
        sys.exit("input holds speakers outside folds 0-3")
    rng = np.random.default_rng(a.seed)
    lines = []
    w = lines.append

    # ---------- counts ----------
    nses = sum(len(s["sessions"]) for s in dev.values())
    big = sum(1 for s in dev.values() for j in s["sessions"] if j["n_clips_table"] >= 12)
    comp = sum(1 for s in dev.values() for j in s["sessions"] if j["n_clips_table"] >= 12 and j["complete"] and j["status"] == "ok")
    w("## Counts\n")
    w(f"- Dev speakers with output: {len(dev)} (F {sum(s['sex']=='F' for s in dev.values())}, M {sum(s['sex']=='M' for s in dev.values())}); by fold and sex: "
      + "; ".join(f"fold {f} F {sum(1 for s in dev.values() if s['fold']==f and s['sex']=='F')} / M {sum(1 for s in dev.values() if s['fold']==f and s['sex']=='M')}" for f in '0123'))
    w(f"- Session lines: {nses}; of at least 12 clips in the table: {big}; complete (12 usable clips): {comp}.")
    for m, name in (("pitch", "pitch (2 s rule)"), ("reson", "resonance (fuse)")):
        use = sum(len(sessions_of(s, m)) for s in dev.values())
        ge2 = sum(1 for s in dev.values() if len(sessions_of(s, m)) >= 2)
        c = {n: sum(1 for s in dev.values() if len(sessions_of(s, m)) >= 1 + n) for n in NS}
        w(f"- Usable {name}: {use} sessions; speakers with at least 2: {ge2} (F {sum(1 for s in dev.values() if s['sex']=='F' and len(sessions_of(s,m))>=2)}); with 3: {c[2]}; with 4: {c[3]}.")
    w("")

    res = {}
    for m, scale, unit in (("pitch", "st", "st"), ("reson", "log", "%")):
        w(f"## {'Pitch (F0 median, semitones)' if m=='pitch' else 'Resonance (fuse scale, log)'}: cross-session SDC of the two largest sessions\n")
        pairs = []
        for s in dev.values():
            ss = sessions_of(s, m)
            if len(ss) < 2:
                continue
            a_, b_ = pair(ss)
            pairs.append(dict(fold=s["fold"], sex=s["sex"], d=b_[2] - a_[2], rate_change=a_[3] != b_[3], hum=any(t[4] for t in ss), gap=b_[0] - a_[0]))
        d = np.array([p["d"] for p in pairs])
        w("| group | SDC = 1.96 sd(d) [95% speaker-bootstrap CI] | mean d (later - earlier) [CI] |")
        w("|---|---|---|")

        def row(label, sel):
            dd = [p["d"] for p in pairs if sel(p)]
            r = boot_sdc(dd, rng, scale)
            if r is None:
                w(f"| {label} | n too small ({len(dd)}) | |")
                return None
            ml = f"{r['mean']:+.2f} [{r['mlo']:+.2f}, {r['mhi']:+.2f}] {'st' if m=='pitch' else '(log units)'}"
            w(f"| {label} | {fmt_sdc(r, scale)} | {ml} |")
            return r

        allr = row("all", lambda p: True)
        row("F", lambda p: p["sex"] == "F")
        row("M", lambda p: p["sex"] == "M")
        for f in "0123":
            row(f"fold {f}", lambda p, f=f: p["fold"] == f)
        row("without hum-flagged speakers (proxy: hum found in at least half the blocks of any session)", lambda p: not p["hum"])
        row("pairs with the same native sample rate", lambda p: not p["rate_change"])
        row("pairs with a different native sample rate (device proxy)", lambda p: p["rate_change"])
        res[m] = (allr, pairs)
        if allr:
            if m == "pitch":
                hi = math.ceil(allr["hi"] * 10 - 1e-9) / 10
                w(f"\nFrozen value by the draft's rule (upper CI end rounded up to 0.1 st): **{hi:.1f} st**, `SDC_F0_REL` = 2^({hi:.1f}/12) - 1 = **{100*(2**(hi/12)-1):.2f}%**. Point estimate {allr['sdc']:.2f} st = {100*(2**(allr['sdc']/12)-1):.2f}%.")
            else:
                w(f"\nCompare: dev fuse figure of `bench/RESULTS_v3.md` 4.27% (m3b dev), locked 5.08% (n 29), LibriSpeech 3.54%. Here: {100*allr['sdc']:.2f}% [{100*allr['lo']:.2f}, {100*allr['hi']:.2f}].")
        w(f"\nDays between the two sessions are unknown; the median gap of the pair in session indices is {int(np.median([p['gap'] for p in pairs]))} and the share of pairs that are adjacent sessions is {100*np.mean([p['gap']==1 for p in pairs]):.0f}%.\n")

    # two-session reliable-change rule on dev pairs (the rule of change.ts, without the reading CI term)
    w("## Two-session rule on dev pairs\n")
    allr, pairs = res["pitch"]
    d = np.array([p["d"] for p in pairs])
    hi = math.ceil(allr["hi"] * 10 - 1e-9) / 10
    for label, thr in (("point SDC", allr["sdc"]), (f"frozen {hi:.1f} st", hi)):
        fa = int((np.abs(d) > thr).sum())
        l, h = cp(fa, len(d))
        w(f"- Pitch, threshold {label}: {fa} of {len(d)} dev pairs exceed it ({100*fa/len(d):.1f}% [{100*l:.1f}, {100*h:.1f}] Clopper-Pearson); in-sample, these pairs have no intervention.")
    w("")
    w("Sensitivity of the two-session rule to a sustained pitch shift added to one session of each dev pair (frozen threshold):\n")
    w("| shift | pairs alerted |")
    w("|---|---|")
    for y in PITCH_SHIFTS:
        k = int(((np.abs(d + y) > hi).astype(int) + (np.abs(d - y) > hi).astype(int)).sum())
        n2 = 2 * len(d)
        l, h = cp(k, n2)
        w(f"| +-{y:.1f} st | {100*k/n2:.1f}% [{100*l:.1f}, {100*h:.1f}] (both signs pooled; intervals treat pairs as independent) |")
    w("")
    allr, pairs = res["reson"]
    d = np.array([p["d"] for p in pairs])
    thr = math.log1p(0.0508)
    w("Resonance, the deployed threshold (5.08%, without the reading-uncertainty term):\n")
    w(f"- False reliable changes on dev pairs at 5.08%: {int((np.abs(d)>thr).sum())} of {len(d)} ({100*np.mean(np.abs(d)>thr):.1f}%).")
    for x in RES_SHIFTS:
        k = int(((np.abs(d + math.log1p(x)) > thr).astype(int) + (np.abs(d - math.log1p(x)) > thr).astype(int)).sum())
        w(f"- Sensitivity to a sustained {int(100*x)}% change: {100*k/(2*len(d)):.1f}% of dev pairs alerted (both signs pooled).")
    w("")

    w("## Multi-session alert rules\n")
    w(f"Padding when fewer than {MIN_ALERT_SPEAKERS} speakers reach 1+n sessions: each speaker's sequence is completed to {K} sessions by {REPS} redraws of the speaker's own values.")
    for m in ("pitch", "reson"):
        alert_section(m, dev, rng, w, 1.96 * np.std([p["d"] for p in res[m][1]], ddof=1))

    Path(a.out).write_text("\n".join(lines) + "\n")
    print("wrote", a.out, "(aggregates only)")


if __name__ == "__main__":
    main()
