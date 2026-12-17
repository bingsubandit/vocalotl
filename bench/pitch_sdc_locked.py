#!/usr/bin/env python3
"""Locked-set scoring of docs/research/prereg-pitch-sdc-alerts-DRAFT.md (Amendment 1 and the lead decisions, 2026-12-17).

  locked:    python3 -I bench/pitch_sdc_locked.py --splits data/splits/m3_speakers_commonvoice.json \\
                 --listed 75 --out docs/research/pitch-sdc-locked-results.md  sessions_*_*.locked.jsonl
  rehearsal: the same with --rehearse and dev files (folds 0-3, no 'locked' in the names), --out outside the checkout.

Thresholds, definitions and predictions are the registered ones; nothing is tuned here. The locked set is scored once:
the script refuses to overwrite its output. Aggregates only; no id and no per-speaker value is printed or written.
Definitions are those of bench/pitch_sdc_dev.py (usable session, pair, SDC = 1.96 sd(d), looks 1+n..6)."""

import argparse
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pitch_sdc_dev as D  # noqa: E402
import pitch_sdc_load as L  # noqa: E402

# registered values (Amendment 1 sections 3, 4, 6; lead decisions 3 and 4)
PITCH_SDC_ST = 3.8
RES_SDC_REL = 0.076
RES_SDC_DEPLOYED = 0.0508
C = {("pitch", 2): 3.1, ("pitch", 3): 2.7, ("reson", 2): math.log1p(0.070), ("reson", 3): math.log1p(0.061)}
MIN_SCORABLE = 30
SEED = 20261218
PRED_PITCH_SDC = (2.4, 4.2)
PRED_RES_SDC = (5.6, 8.2)  # percent


def mark(ok):
    return "met" if ok else "**missed**"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--listed", type=int, required=True, help="locked speakers on the list (75), for the coverage count")
    ap.add_argument("--rehearse", action="store_true", help="dev files, for testing the code; never for the report")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} exists: the locked set is scored once; this script never overwrites")
    if a.rehearse:
        if any("locked" in f for f in a.files):
            sys.exit("--rehearse takes dev files only")
        folds_ok = ("0", "1", "2", "3")
    else:
        if not all(f.endswith(".locked.jsonl") for f in a.files):
            sys.exit("locked mode takes *.locked.jsonl files only")
        folds_ok = ("4",)
    spk = L.load(a.splits, a.files)
    if any(s["fold"] not in folds_ok for s in spk.values()):
        sys.exit("input holds speakers outside the expected folds")
    rng = np.random.default_rng(SEED)
    lines = []
    w = lines.append

    w("# Pitch SDC and multi-session alerts: " + ("REHEARSAL on dev data (not a result)" if a.rehearse else "locked-set results"))
    w("")
    w(f"Registered: `docs/research/prereg-pitch-sdc-alerts-DRAFT.md` (Amendment 1 and the lead decisions of 2026-12-17). Code: `bench/pitch_sdc_locked.py` with `bench/pitch_sdc_dev.py` helpers, seed {SEED}. "
      "Scored once. Aggregates only.")
    w("")
    nF = sum(s["sex"] == "F" for s in spk.values())
    nM = sum(s["sex"] == "M" for s in spk.values())
    nses = sum(len(s["sessions"]) for s in spk.values())
    comp = sum(1 for s in spk.values() for j in s["sessions"] if j["n_clips_table"] >= 12 and j["complete"] and j["status"] == "ok")
    w("## Counts\n")
    w(f"- Speakers listed: {a.listed}; with session lines: {len(spk)} (F {nF}, M {nM}); without: {a.listed - len(spk)}.")
    w(f"- Session lines: {nses}; complete sessions of at least 12 clips: {comp}.")
    use = {}
    for m, name in (("pitch", "pitch"), ("reson", "resonance")):
        ss = {k: D.sessions_of(s, m) for k, s in spk.items()}
        use[m] = ss
        w(f"- Usable {name} sessions: {sum(len(v) for v in ss.values())}; speakers with a pair (at least 2): {sum(len(v) >= 2 for v in ss.values())}; "
          f"with 3: {sum(len(v) >= 3 for v in ss.values())}; with 4: {sum(len(v) >= 4 for v in ss.values())}.")
    w("")

    res = {}
    verdict = {}
    pred_rows = []
    for m, scale in (("pitch", "st"), ("reson", "log")):
        ttl = "Pitch (F0 median, semitones)" if m == "pitch" else "Resonance (fuse scale)"
        w(f"## {ttl}: two-session SDC and rule\n")
        pairs = []
        for k, s in spk.items():
            ss = use[m][k]
            if len(ss) < 2:
                continue
            a_, b_ = D.pair(ss)
            pairs.append(dict(sex=s["sex"], d=b_[2] - a_[2], rate=a_[3] != b_[3], hum=any(t[4] for t in ss)))
        d = np.array([p["d"] for p in pairs])
        res[m] = (pairs, d)
        w("| group | SDC = 1.96 sd(d) [95% speaker-bootstrap CI] | mean d [CI] |")
        w("|---|---|---|")

        def row(label, sel):
            dd = [p["d"] for p in pairs if sel(p)]
            r = D.boot_sdc(dd, rng, scale)
            if r is None:
                w(f"| {label} | n too small ({len(dd)}) | |")
                return None
            w(f"| {label} | {D.fmt_sdc(r, scale)} | {r['mean']:+.2f} [{r['mlo']:+.2f}, {r['mhi']:+.2f}] {'st' if m == 'pitch' else '(log units)'} |")
            return r

        allr = row("all", lambda p: True)
        row("F (descriptive)", lambda p: p["sex"] == "F")
        row("M", lambda p: p["sex"] == "M")
        row("without hum-flagged speakers (proxy)", lambda p: not p["hum"])
        row("same native sample rate", lambda p: not p["rate"])
        row("different native sample rate (device proxy)", lambda p: p["rate"])
        w("")
        n = len(d)
        if m == "pitch":
            thr = PITCH_SDC_ST
            k = int((np.abs(d) > thr).sum())
            lo, hi = D.cp(k, n)
            ok_rule = k / n <= 0.05
            w(f"Two-session rule, frozen {thr} st: {k} of {n} locked pairs exceed it = **{100*k/n:.1f}%** [{100*lo:.1f}, {100*hi:.1f}] (Clopper-Pearson). Target at most 5%.")
            w("")
            for y in D.PITCH_SHIFTS:
                kk = int((np.abs(d + y) > thr).sum() + (np.abs(d - y) > thr).sum())
                w(f"- A sustained {y:.1f} st change in one session of each pair alerts {100*kk/(2*n):.1f}% of pairs (both signs).")
            verdict["pitch pair"] = (ok_rule, f"false reliable-change rate {100*k/n:.1f}% at {thr} st")
            if allr:
                pred_rows.append(("Pitch SDC inside 2.4-4.2 st", f"{allr['sdc']:.2f} st [{allr['lo']:.2f}, {allr['hi']:.2f}]", PRED_PITCH_SDC[0] <= allr["sdc"] <= PRED_PITCH_SDC[1]))
                pred_rows.append(("Mean d within ±0.5 st", f"{allr['mean']:+.2f} st", abs(allr["mean"]) <= 0.5))
            pred_rows.append(("Two-session false reliable-change rate at most 5%", f"{100*k/n:.1f}% [{100*lo:.1f}, {100*hi:.1f}]", ok_rule))
        else:
            thr = math.log1p(RES_SDC_REL)
            k = int((np.abs(d) > thr).sum())
            lo, hi = D.cp(k, n)
            ok_rule = k / n <= 0.05
            w(f"Two-session rule, frozen 7.6%: {k} of {n} locked pairs exceed it = **{100*k/n:.1f}%** [{100*lo:.1f}, {100*hi:.1f}] (Clopper-Pearson). Target at most 5%.")
            k0 = int((np.abs(d) > math.log1p(RES_SDC_DEPLOYED)).sum())
            l0, h0 = D.cp(k0, n)
            w(f"For comparison, the previous 5.08%: {k0} of {n} = {100*k0/n:.1f}% [{100*l0:.1f}, {100*h0:.1f}].")
            w("")
            for x in D.RES_SHIFTS:
                kk = int((np.abs(d + math.log1p(x)) > thr).sum() + (np.abs(d - math.log1p(x)) > thr).sum())
                w(f"- A sustained {int(100*x)}% change in one session of each pair alerts {100*kk/(2*n):.1f}% of pairs (both signs).")
            verdict["resonance pair"] = (ok_rule, f"false reliable-change rate {100*k/n:.1f}% at 7.6%")
            if allr:
                s_pct = 100 * allr["sdc"]
                pred_rows.append(("Resonance SDC inside 5.6-8.2%", f"{s_pct:.2f}% [{100*allr['lo']:.2f}, {100*allr['hi']:.2f}]", PRED_RES_SDC[0] <= s_pct <= PRED_RES_SDC[1]))
            pred_rows.append(("Resonance two-session false reliable-change rate at 7.6% at most 5%", f"{100*k/n:.1f}% [{100*lo:.1f}, {100*hi:.1f}]", ok_rule))
        w("")

    # ---------- alert rules ----------
    w("## Multi-session alert rules (frozen thresholds)\n")
    w(f"A rule is scored only if at least {MIN_SCORABLE} locked speakers have 1+n usable sessions; otherwise it is \"not scorable\" and decides nothing. "
      "False alert = an alert at any look 1+n..6 of a speaker's real sessions (no intervention). The padded rate (sequences completed to 6 by redrawing each speaker's own values, no drift) is secondary and optimistic.\n")
    w("| rule | frozen c_n | speakers with 1+n sessions | scorable | false alerts, real sequences (CP 95%) | secondary: padded (speaker bootstrap) |")
    w("|---|---|---|---|---|---|")
    scorable = {}
    pad_cache = {}
    for m in ("pitch", "reson"):
        seqs = [[t[2] for t in sorted(ss, key=lambda t: t[0])] for ss in use[m].values() if len(ss) >= 2]
        pad, owner = D.padded(seqs, rng, D.REPS)
        pad_cache[m] = (pad, owner, len(seqs))
        Xr = D.real_matrix(seqs)
        for n in D.NS:
            c = C[(m, n)]
            reach = sum(len(v) >= 1 + n for v in seqs)
            ok_sc = reach >= MIN_SCORABLE
            Tr = np.nanmax(D.look_stats(Xr, n), axis=1) if reach else np.array([])
            Tr = Tr[~np.isnan(Tr)]
            Tp = np.nanmax(D.look_stats(pad, n), axis=1)
            pr = D.fa_rate(Tp, owner, c, rng, len(seqs))
            if ok_sc:
                kk = int((Tr > c).sum())
                lo, hi = D.cp(kk, len(Tr))
                cell = f"{kk} of {len(Tr)} = **{100*kk/len(Tr):.1f}%** [{100*lo:.1f}, {100*hi:.1f}]"
                passed = kk / len(Tr) <= 0.05
            else:
                cell, passed = "not scorable", None
            scorable[(m, n)] = (ok_sc, passed)
            w(f"| {'pitch' if m == 'pitch' else 'resonance'}, n = {n} | {D.fmt_c(c, m == 'reson')} | {reach} | {'yes' if ok_sc else 'no'} | {cell} | {D.pct(pr)} |")
            name = f"{'pitch' if m == 'pitch' else 'resonance'} n = {n}"
            verdict[name] = (passed, "not scorable (fewer than 30)" if not ok_sc else cell)
            if ok_sc:
                pred_rows.append((f"Alert false rate at most 5%, {name}", cell, passed))
    w("")
    w("Known-shift arm on locked sequences (padded, no drift; secondary, descriptive; share alerted within n sessions of the start):\n")
    w("| shift | pitch n = 2 | pitch n = 3 | resonance n = 2 | resonance n = 3 |")
    w("|---|---|---|---|---|")
    sens = {}
    for i, (yp, yr) in enumerate(zip(D.PITCH_SHIFTS, (0.02, 0.03, 0.05, None))):
        cells = []
        for m, y in (("pitch", yp), ("reson", yr)):
            for n in D.NS:
                if y is None:
                    cells.append("-")
                    continue
                pad, owner, nsp = pad_cache[m]
                r = D.shift_sens(pad, owner, n, C[(m, n)], y, rng, nsp, m == "reson")
                sens[(m, n, y)] = r
                cells.append(D.pct(r))
        lab = f"pitch ±{yp:.1f} st" + (f" / resonance ±{int(100*yr)}%" if yr else "")
        w(f"| {lab} | " + " | ".join(cells) + " |")
    w("")
    for (name, key, test) in (
        ("Pitch sensitivity at n = 3 for 3 st at least 60% (padded)", ("pitch", 3, 3.0), lambda v: v >= 0.60),
        ("Pitch sensitivity at n = 3 for 2 st at most 35% (padded)", ("pitch", 3, 2.0), lambda v: v <= 0.35),
        ("Resonance sensitivity at n = 3 for a 2% change at most 50% (padded)", ("reson", 3, 0.02), lambda v: v <= 0.50),
    ):
        if key in sens:
            pred_rows.append((name, D.pct(sens[key]), test(sens[key][0])))

    w("## Predictions next to outcomes\n")
    w("| registered prediction | outcome | |")
    w("|---|---|---|")
    for t, o, ok in pred_rows:
        w(f"| {t} | {o} | {mark(bool(ok))} |")
    w("")

    w("## What ships (lead decision 4, fixed before scoring)\n")
    w("| item | rule | verdict |")
    w("|---|---|---|")
    for key, text in (
        ("pitch pair", "pitch reliable change = max(reading range, 3.8 st), ships if the locked false reliable-change rate is at most 5%; otherwise no pitch reliable-change claim"),
        ("resonance pair", "resonance reliable change = max(reading range, 7.6%), same condition; otherwise no resonance claim (SDC_SCALE_REL stays a lead decision)"),
        ("pitch n = 2", "multi-session alert ships only if scorable and the locked false-alert rate is at most 5%"),
        ("pitch n = 3", "same"),
        ("resonance n = 2", "same"),
        ("resonance n = 3", "same"),
    ):
        passed, note = verdict[key]
        v = "does not ship (not scorable)" if passed is None else ("SHIPS" if passed else "does NOT ship")
        w(f"| {key} | {text} | {v}: {note} |")
    w("")
    w("Limits: as in `docs/research/pitch-sdc-dev-results.md` (sessions are not days, devices are mixed, hum and device flags are proxies; 8 F speakers on the locked list, so sex results are descriptive; the padded arm has no drift and no F0-formant coupling).")

    out.write_text("\n".join(lines) + "\n")
    print("wrote", out, "(aggregates only)")


if __name__ == "__main__":
    main()
