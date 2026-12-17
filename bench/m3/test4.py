"""Test 4: perception re-runs (bench/PREREGISTRATION_M3_DRAFT.md section 6 test 4, decision 7, Amendment 2 items 9 and 11). Qualitative, direction only.

Scores the cue lines of the resynthesised variants (bench/m3/resynth, workflow resynth-locked) with the FROZEN core and the adopted voice-quality package
(the frozen scoring code is imported, never copied; every use passes the FROZEN.json guard of score_locked.Frozen). Pooled per variant per speaker; the
corpus is LibriSpeech (the base voices are LibriSpeech), so its corpus offsets apply. The challenger head is not scored: it needs embeddings of the
resynthesised audio, which this tool does not compute (stated in the report).

  python3 -m m3.test4 --base base.jsonl --variants variants.jsonl --list bench/m3/test4_base_voices.json --locked
      score once: writes bench/m3/results/locked/test4_perception.txt (exclusive; refuses if it exists), needs M3_LOCKED_OK=1 and tests 1, 2, 3, 6 reported
  python3 -m m3.test4 --base ... --variants ... --dry-out FILE
      rehearsal on DEV speakers: the report goes to FILE outside the checkout; refuses the locked report path and any speaker of the registered list
Run with PYTHONPATH=bench. Aggregates only: no per-speaker row is printed or written."""
import argparse
import hashlib
import json
import os
import sys

import numpy as np

from . import data, external, freeze, score_locked
from .run import load_cfg

REPORT = "test4_perception.txt"
GB = [116, 145, 155, 165, 207]
LEVELS = [0, 50, 100]
MIN_N = 5  # a group under 5 voices is not reported
MODELS = (("core", "core"), ("core + voice quality", "vq"))


def read_speakers(path):
    out = []
    with open(path) as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r.get("kind") == "speaker" and r.get("status") == "ok":
                    out.append(r)
    return out


def listed(list_path):
    spec = json.load(open(list_path))["speakers"]
    return {s["speaker"]: x for x in "FM" for s in spec[x]}


def build_rows(base, variants, sex_of):
    """Rows for features.build_features: (speaker, variant, sex, row). The base voice is variant 'base'; the corpus stays librispeech."""
    rows = []
    for r in base + variants:
        spk, _, var = str(r["speaker"]).partition("~")
        sex = (r.get("meta") or {}).get("sex") or sex_of.get(spk)
        if sex not in ("F", "M"):
            raise ValueError("no sex for a base voice")
        r = external._prep(dict(r))
        r["meta"] = dict(r["meta"], sex=sex)
        rows.append((spk, var or "base", sex, r))
    return rows


def predict(fz, rows):
    df = external.build_frame([r for _, _, _, r in rows], fz.cfg)
    prs = fz.predict(df)
    return {k: v["p_label"].to_numpy() for k, v in prs.items()}


def table(rows, p):
    """{(speaker, variant): (sex, P(F))}"""
    return {(s, v): (x, float(pp)) for (s, v, x, _), pp in zip(rows, p)}


def f(x, nd=3):
    return "n/a" if x is None or not np.isfinite(x) else ("%." + str(nd) + "f") % x


def groups(T, sexes=("F", "M", "all")):
    spk = sorted({s for s, _ in T})
    for g in sexes:
        yield g, [s for s in spk if g == "all" or T[(s, "base")][0] == g]


def have(T, ss, *vs):
    return [s for s in ss if all((s, v) in T for v in vs)]


def hc_lines(T):
    L = ["Hillenbrand & Clark 2009 analogue: shift toward the other sex by the dev female-male mean differences (direction only)",
         "  'flip' = predicted class (P(F) >= 0.5) differs from the base voice's; 'toward other sex' = the flip goes to the sex the voice does not have (labelled sex).",
         "  shift = change of P(F) in the direction of the other sex (base minus variant for F voices, variant minus base for M voices)."]
    for g, ss in groups(T):
        ss = have(T, ss, "base", "control", "hc_f0", "hc_ff", "hc_both")
        if len(ss) < MIN_N:
            L.append("  %-4s n=%d: not reported (fewer than 5)" % (g, len(ss)))
            continue
        b = np.array([T[(s, "base")][1] for s in ss])
        sx = np.array([T[(s, "base")][0] for s in ss])
        L.append("  %-4s n=%d base voices; base P(F) >= 0.5 share %.2f; correct class at base %.2f" % (g, len(ss), np.mean(b >= 0.5), np.mean((b >= 0.5) == (sx == "F"))))
        for v in ("control", "hc_f0", "hc_ff", "hc_both"):
            pv = np.array([T[(s, v)][1] for s in ss])
            sign = np.where(sx == "F", -1.0, 1.0)
            d = sign * (pv - b)
            flip = (pv >= 0.5) != (b >= 0.5)
            toward = flip & ((pv >= 0.5) == (sx == "M"))
            ok = (b >= 0.5) == (sx == "F")
            L.append("    %-8s flips %2d/%d (toward other sex %2d/%d); among correctly classified bases: toward other sex %2d/%d; shift mean %+.3f median %+.3f; mean P(F) %.3f" % (
                v, flip.sum(), len(ss), toward.sum(), len(ss), (toward & ok).sum(), ok.sum(), d.mean(), np.median(d), pv.mean()))
    return L


def crossing(ps):
    """Where a speaker's P(F) first reaches 0.5 along GB (linear in Hz): ('below', None), ('within', Hz) or ('above', None)."""
    if ps[0] >= 0.5:
        return "below", None
    for i in range(1, len(ps)):
        if ps[i] >= 0.5:
            return "within", GB[i - 1] + (0.5 - ps[i - 1]) / (ps[i] - ps[i - 1]) * (GB[i] - GB[i - 1])
    return "above", None


def gb_lines(T):
    names = ["gb_%d" % t for t in GB]
    L = ["Gelfer & Bennett 2013 analogue: median F0 set to 116, 145, 155, 165, 207 Hz, formants unchanged (direction only; the paper's listeners called 116-155 male-leaning and 207 female)"]
    for g, ss in groups(T):
        ss = have(T, ss, *names)
        if len(ss) < MIN_N:
            L.append("  %-4s n=%d: not reported (fewer than 5)" % (g, len(ss)))
            continue
        M = np.array([[T[(s, v)][1] for v in names] for s in ss])
        mean, med = M.mean(0), np.median(M, 0)
        mono = np.mean(np.all(np.diff(M, axis=1) >= -1e-12, axis=1))
        up = np.mean(M[:, -1] > M[:, 0])
        cr = [crossing(m) for m in M]
        within = [c[1] for c in cr if c[0] == "within"]
        cm, _ = crossing(mean)
        _, chz = crossing(mean)
        L.append("  %-4s n=%d  mean P(F) at %s Hz: %s" % (g, len(ss), "/".join(map(str, GB)), " ".join(f(x) for x in mean)))
        L.append("       median P(F): %s; share of voices with P(F) rising 116 -> 207: %.2f; non-decreasing at every step: %.2f" % (" ".join(f(x) for x in med), up, mono))
        L.append("       P(F) = 0.5 first reached: group-mean curve %s; voices: %d below 116 Hz, %d within 116-207 Hz (median %s Hz), %d never by 207 Hz" % (
            ("at %s Hz" % f(chz, 0)) if cm == "within" else ("below 116 Hz" if cm == "below" else "not by 207 Hz"),
            sum(c[0] == "below" for c in cr), len(within), f(np.median(within), 0) if within else "n/a", sum(c[0] == "above" for c in cr)))
    return L


def ss_lines(T):
    L = ["Skuk & Schweinberger 2014 analogue: three morph levels (0, 50, 100%) built from one base voice; F0 only, formants only, both (direction only)"]
    for g, ss in groups(T):
        ss = have(T, ss, *["ss_%s_%d" % (k, l) for k in ("f0", "ff", "full") for l in LEVELS])
        if len(ss) < MIN_N:
            L.append("  %-4s n=%d: not reported (fewer than 5)" % (g, len(ss)))
            continue
        L.append("  %-4s n=%d" % (g, len(ss)))
        eff = {}
        for k, lab in (("f0", "F0 only"), ("ff", "formants only"), ("full", "both")):
            M = np.array([[T[(s, "ss_%s_%d" % (k, l))][1] for l in LEVELS] for s in ss])
            eff[k] = M
            L.append("    %-14s mean P(F) at 0/50/100%%: %s; rising at both steps %.2f; step 0->50 %+.3f, step 50->100 %+.3f, total %+.3f" % (
                lab, " ".join(f(x) for x in M.mean(0)), np.mean(np.all(np.diff(M, axis=1) > 0, axis=1)),
                (M[:, 1] - M[:, 0]).mean(), (M[:, 2] - M[:, 1]).mean(), (M[:, 2] - M[:, 0]).mean()))
        a, b = eff["f0"][:, 2] - eff["f0"][:, 0], eff["ff"][:, 2] - eff["ff"][:, 0]
        L.append("    total 0->100 effect F0 only %+.3f vs formants only %+.3f (larger in F0 for %.2f of voices); per step F0 %+.3f vs formants %+.3f" % (
            a.mean(), b.mean(), np.mean(a > b), a.mean() / 2, b.mean() / 2))
    return L


def build_report(fz, base_path, var_path, list_path, mode):
    base, var = read_speakers(base_path), read_speakers(var_path)
    lst = listed(list_path)
    rows = build_rows(base, var, lst)
    P = predict(fz, rows)
    inputs = external.sha256_files([base_path, var_path, list_path])
    L = fz.header("M3 test 4: perception re-runs (%s; core and voice-quality package; qualitative, direction only; aggregates only)" % mode, inputs)
    n_base = len({s for s, v, _, _ in rows if v == "base"})
    L += ["Base voices: %d (bench/m3/test4_base_voices.json, seed 20261216, fixed before resynthesis); variants by Praat Change gender (bench/m3/resynth/README.md);" % n_base,
          "cues by vocalotl-cues --scale-method 2; speakers pooled per variant; corpus LibriSpeech. The challenger head is not scored (no embeddings of resynthesised audio).",
          "Class = P(F) >= 0.5. Registered as direction-only checks: no test, no threshold, no pass/fail.", ""]
    for name, key in MODELS:
        if key not in P:
            continue
        T = table(rows, P[key])
        L += [name, "-" * len(name)] + hc_lines(T) + [""] + gb_lines(T) + [""] + ss_lines(T) + [""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--variants", required=True)
    ap.add_argument("--list", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "test4_base_voices.json"))
    ap.add_argument("--locked", action="store_true")
    ap.add_argument("--dry-out")
    a = ap.parse_args(argv)
    paths = data.Paths()
    cfg = load_cfg(paths)
    if a.locked == bool(a.dry_out):
        ap.error("exactly one of --locked and --dry-out")
    if a.locked:
        out = os.path.join(paths.locked_results, REPORT)
        if os.path.exists(out):
            raise score_locked.ScoreOnceError("%s exists: test 4 is scored once" % out)
        for t in score_locked.ORDER:
            if not os.path.exists(score_locked.report_path(paths, t)):
                raise score_locked.OrderError("test 4 follows tests 1, 2, 3 and 6; test %s has no report" % t)
        mode = "locked list, scored once"
    else:
        out = a.dry_out
        if os.path.commonpath([os.path.realpath(os.path.dirname(os.path.abspath(out))), os.path.realpath(paths.repo)]) == os.path.realpath(paths.repo):
            raise ValueError("--dry-out must be outside the checkout")
        reg = listed(a.list)
        if any(str(r["speaker"]).partition("~")[0] in reg for r in read_speakers(a.base)):
            raise ValueError("a registered locked speaker is in a dry run: refused")
        mode = "DRY RUN on development speakers; not a result"
    fz = score_locked.Frozen(paths, cfg)  # the guard: M3_LOCKED_OK=1 and FROZEN.json matching config, code and parameters
    text = build_report(fz, a.base, a.variants, a.list, mode)
    score_locked.write_once(out, text + "\n")
    print("test 4 report written to %s (sha256 %s)" % (out, hashlib.sha256((text + "\n").encode()).hexdigest()[:16]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
