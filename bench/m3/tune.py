#!/usr/bin/env python3
"""Dev tuning round 2 (bench/PREREGISTRATION_M3_DRAFT.md section 4; bench/m3/DECISIONS.md "Round 2"). DEV FOLDS 0-4 ONLY.

  python3 bench/m3/tune.py --version v3 [--cues DIR] [--emb-dir DIR] [--workers 4] --out bench/m3/results/dev_v3_round2.txt

Rows come only from data.load_rows (dev folds, locked=False; this file has no locked option). Each option is scored by 5-fold CV over the
dev folds and by leave-one-corpus-out, without the bootstrap intervals (they are not part of any criterion here). Criterion: class-balanced
log loss of CV predictions; an option beats a simpler one only if it is better by more than TOL (0.002), otherwise the simpler option is kept.
The decisions are taken in order (density, spread cue, corpus effects, epsilon), each starting from the earlier choices.
Output: aggregates only; no speaker ids, no per-speaker rows, no per-speaker hum flags.
"""
import argparse
import copy
import hashlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from m3 import compare, data, evaluate, features, freeze  # noqa: E402
from m3 import metrics as mt  # noqa: E402
from m3.model import fit_model, vq_config  # noqa: E402

TOL = 0.002
EPS_GRID = (0.002, 0.005, 0.01, 0.02, 0.05)
EPS_DEFAULT = 0.01
BOOT = 500


def pre_round_cfg(cfg):
    """The design before this round (single Gaussian, vowel_dispersion, offsets on f0_sd / ln_speak / vdisp, epsilon 1% for VCTK and CV)."""
    c = copy.deepcopy(cfg)
    c["components"] = 1
    c["cues"] = ["f0_med", "f0_p90", "f0_sd", "ln_s", "f2n", "ln_speak", "vdisp"]
    c["corpus_effect_cues"] = ["f0_sd", "ln_speak", "vdisp"]
    c["eps_prior_mean"] = {"librispeech": cfg["eps_prior_mean"]["librispeech"], "vctk": EPS_DEFAULT, "commonvoice": EPS_DEFAULT}
    return c


def with_(cfg, **kw):
    c = copy.deepcopy(cfg)
    c.update(kw)
    return c


def swap(lst, old, new):
    return [new if x == old else x for x in lst]


# ---------- running ----------
def _fit_predict(a):
    tr, te, cfg = a
    return fit_model(tr, cfg, intervals=False).predict(te, intervals=False)


def run(df, cfg, pool, loco=True):
    """Out-of-fold (5 dev folds) and leave-one-corpus-out predictions of cfg, indexed like df."""
    jobs = [(df[df.fold != f], df[df.fold == f], cfg) for f in sorted(df.fold.unique())]
    cv = pd.concat(pool.map(_fit_predict, jobs)).loc[df.index]
    lo = None
    if loco:
        jobs = [(df[df.corpus != c], df[df.corpus == c], cfg) for c in sorted(df.corpus.unique())]
        lo = pd.concat(pool.map(_fit_predict, jobs)).loc[df.index]
    return cv, lo


def metrics_of(df, pr, w=None):
    y, p = df.label.to_numpy(), pr.p_label.to_numpy()
    bw = mt.balance_weights(df.corpus.to_numpy(), y)
    d = dict(n=len(df), ll=mt.log_loss_cb(y, p, w), auc=mt.auc(y, p) if w is None else float("nan"), ece=mt.ece(y, p, 10, w),
             ecew=mt.ece(y, p, 10, bw if w is None else bw * w), brier=mt.brier(y, p))
    for c, g in df.groupby("corpus"):
        i = df.index.get_indexer(g.index)
        d["ll_" + c] = mt.log_loss_cb(y[i], p[i], None if w is None else w[i])
    d["less"] = float(pr["less_certain"].mean())
    return d


class Opt:
    def __init__(self, name, rank, cfg, df, cv, lo, w=None):
        self.name, self.rank, self.cfg = name, rank, cfg
        self.cv, self.lo = cv, lo
        self.m = metrics_of(df, cv, w)
        self.ml = metrics_of(df, lo, w) if lo is not None else None


def evaluate_opt(df, name, rank, cfg, pool, w=None):
    cv, lo = run(df, cfg, pool)
    return Opt(name, rank, cfg, df, cv, lo, w)


def choose(opts, key=lambda o: o.m["ll"], tol=TOL):
    """The simplest option (lowest rank) whose criterion is within tol of the best; ties in rank go to the better criterion."""
    best = min(key(o) for o in opts)
    return min((o for o in opts if key(o) <= best + tol), key=lambda o: (o.rank, key(o)))


# ---------- text ----------
def f3(x, nd=4):
    return "   nan" if x is None or not np.isfinite(x) else "%.*f" % (nd, x)


def table(df, opts, ref, chosen=None, title="", corp_cols=True):
    """One decision table. Delta and its paired speaker-bootstrap CI are against `ref` (CV class-balanced log loss)."""
    y = df.label.to_numpy()
    L = ["", title, "-" * 110,
         "  %-30s %7s %8s %-20s %6s %7s %7s | %7s %7s %7s | %s" % ("option", "CV ll_cb", "d vs ref", "[95% CI]", "AUC", "ECE", "ECEw", "LOCO ll", "ECE", "ECEw", "")]
    for o in opts:
        if o is ref:
            dtxt, cit = "       -", ""
        else:
            r = compare.paired_bootstrap(df, ref.cv.p_label, o.cv.p_label, B=BOOT, seed=7, groups=False)
            dtxt, cit = "%+.4f" % r["d_ll"], "[%+.4f, %+.4f]" % r["d_ll_ci"]
        L.append("  %-30s %7s %8s %-20s %6s %7s %7s | %7s %7s %7s | %s" % (
            o.name, f3(o.m["ll"]), dtxt, cit, f3(o.m["auc"], 3), f3(o.m["ece"], 3), f3(o.m["ecew"], 3),
            f3(o.ml["ll"]), f3(o.ml["ece"], 3), f3(o.ml["ecew"], 3), "<- selected" if o is chosen else ""))
    if corp_cols:
        L.append("  class-balanced log loss by corpus, CV (LOCO in brackets):")
        for o in opts:
            L.append("    %-30s " % o.name + "  ".join("%s %s (%s)" % (c[:6], f3(o.m["ll_" + c]), f3(o.ml["ll_" + c])) for c in sorted(df.corpus.unique())))
    return L


# ---------- main ----------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", required=True)
    ap.add_argument("--cues", help="folder of <corpus>.speakers.<version>.jsonl (default data/cues)")
    ap.add_argument("--emb-dir", help="folder of <corpus>.embeddings.<version>.jsonl; if given, the paired challenger test is run")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out")
    ap.add_argument("--write-config", action="store_true", help="write the selected options to bench/m3/config.json")
    a = ap.parse_args(argv)
    paths = data.Paths()
    if a.cues:
        paths.cues = a.cues
    with open(os.path.join(paths.m3, freeze.CONFIG_NAME)) as f:
        file_cfg = json.load(f)
    rows = data.load_rows(a.version, locked=False, paths=paths)
    df = features.build_features(rows, file_cfg)
    del rows
    log = lambda m: print(m, file=sys.stderr, flush=True)
    base = pre_round_cfg(file_cfg)
    hashes = {}
    for c in ("librispeech", "vctk", "commonvoice"):
        hashes["cues/%s.%s" % (c, a.version)] = freeze.sha256_file(os.path.join(paths.cues, "%s.speakers.%s.jsonl" % (c, a.version)))
    if a.emb_dir:
        for c in ("librispeech", "vctk", "commonvoice"):
            hashes["embeddings/%s.%s" % (c, a.version)] = freeze.sha256_file(os.path.join(a.emb_dir, "%s.embeddings.%s.jsonl" % (c, a.version)))
    for fn in sorted(set(data.SPLIT_FILES.values())):
        hashes["splits/" + fn] = freeze.sha256_file(os.path.join(paths.splits, fn))
    L = ["M3 core model: dev tuning round 2 (cue tables %s)" % a.version, "=" * 78,
         "Dev folds 0-4 only. Locked folds, EARS, SAA and PTMV were not read. Aggregates only; no per-speaker rows, ids or hum flags.", "",
         "inputs: " + json.dumps(hashes, sort_keys=True), "",
         "Criterion: class-balanced log loss (ll_cb) of 5-fold CV predictions over the dev folds. An option replaces a simpler one only if it is",
         "better by more than %.3f; otherwise the simpler option is kept. ECE: 10 equal-width bins; ECEw: after reweighting each corpus to 50/50 classes." % TOL,
         "LOCO: leave-one-corpus-out, corpus terms marginalised. 'd vs ref': difference in CV ll_cb with a paired speaker-bootstrap 95%% CI (%d resamples)." % BOOT, "",
         "Speakers used:"]
    for (c, lab), g in df.groupby(["corpus", "label_name"]):
        L.append("  %-12s %s %5d" % (c, lab, len(g)))
    L.append("  total %d (folds %s)" % (len(df), ",".join("%s:%d" % (k, v) for k, v in sorted(df.fold.value_counts().items()))))
    L.append("config sha256 of the pre-round design %s" % hashlib.sha256(json.dumps(base, sort_keys=True).encode()).hexdigest())
    sel = {}

    with ProcessPoolExecutor(a.workers) as pool:
        # 1. density family -------------------------------------------------
        log("1 density")
        o1 = evaluate_opt(df, "single Gaussian per class", 0, base, pool)
        o2 = evaluate_opt(df, "2-component mixture per class", 1, with_(base, components=2), pool)
        ch = choose([o1, o2])
        extra = [evaluate_opt(df, "[info] 2-comp mixture, seed %d" % s, 1, with_(base, components=2, seed=s), pool) for s in (1, 2)]
        extra.append(evaluate_opt(df, "[info] 3-comp mixture (not in the decision set)", 2, with_(base, components=3), pool))
        L += table(df, [o1, o2] + extra, o1, ch, "1. Density family (same EM, corpus terms, missing-cue marginalisation, measurement error; fixed seed %d)" % base["seed"])
        L.append("  The [info] rows are not candidates: they show seed stability of the 2-component fit and what a third component would do.")
        sel["components"] = ch.cfg["components"]
        cur = ch.cfg

        # 2. spread cue -----------------------------------------------------
        log("2 spread cue")
        s0 = Opt("vowel_dispersion (vdisp)", 0, cur, df, ch.cv, ch.lo)
        hull = with_(cur, cues=swap(cur["cues"], "vdisp", "vhull"), corpus_effect_cues=swap(cur["corpus_effect_cues"], "vdisp", "vhull"))
        s1 = evaluate_opt(df, "vowel-space hull area (vhull)", 1, hull, pool)
        lnh = with_(cur, cues=swap(cur["cues"], "vdisp", "ln_hull"), corpus_effect_cues=swap(cur["corpus_effect_cues"], "vdisp", "ln_hull"))
        s2 = evaluate_opt(df, "[info] ln hull area (ln_hull)", 1, lnh, pool)
        ch = choose([s0, s1])
        L += table(df, [s0, s1, s2], s0, ch, "2. Spread cue (field vowel_hull_area is present in all three v3 tables; missing: CV %.3f, LS 0, VCTK 0)" % df[df.corpus == "commonvoice"].vhull.isna().mean())
        sel["spread"] = "vhull" if ch is s1 else "vdisp"
        cur = ch.cfg
        spread = "vhull" if ch is s1 else "vdisp"

        # 3. corpus-effect structure ----------------------------------------
        log("3 corpus effects")
        cur_eff = list(cur["corpus_effect_cues"])
        c0 = evaluate_opt(df, "no corpus offsets", 0, with_(cur, corpus_effect_cues=[]), pool)
        c1 = Opt("current (f0_sd, ln_speak, %s)" % spread, 1, cur, df, ch.cv, ch.lo)
        c2 = evaluate_opt(df, "current + f2n", 2, with_(cur, corpus_effect_cues=cur_eff + ["f2n"]), pool)
        rule_pick = choose([c0, c1, c2])
        ch = c1  # lead decision A (2026-12-16): the current structure is kept; the CV tie is overridden by LOCO and plan 388
        L += table(df, [c0, c1, c2], c1, ch, "3. Corpus-effect structure (no offset on ln s in any option; plan 388). Reference: the current structure.")
        L.append("  The CV rule alone would pick '%s' (a tie within %.3f). Lead decision A keeps the current structure: LOCO favours offsets and tests 2 and 3 are new corpora." % (rule_pick.name, TOL))
        sel["corpus_effect_cues"] = ch.cfg["corpus_effect_cues"]
        cur = ch.cfg

        # 4. epsilon --------------------------------------------------------
        log("4 epsilon")
        grid = []
        for g in EPS_GRID:
            e = dict(cur["eps_prior_mean"], vctk=g, commonvoice=g)
            grid.append(evaluate_opt(df, "eps = %g (VCTK and CV)" % g, abs(np.log(g / EPS_DEFAULT)), with_(cur, eps_prior_mean=e), pool))
        L += table(df, grid, [o for o in grid if o.name.startswith("eps = 0.01 ")][0], None,
                   "4. Flip rate epsilon for VCTK and Common Voice (LibriSpeech stays at its Beta prior mean %.7f). Both corpora move together in each run." % cur["eps_prior_mean"]["librispeech"])
        L.append("  the corpus's own CV class-balanced log loss decides its epsilon (ties within %.3f go to the value nearest 1%%, the prior of plan 386); a joint run confirms." % TOL)
        epsc = {}
        for corp in ("vctk", "commonvoice"):
            ch_e = choose(grid, key=lambda o, c=corp: o.m["ll_" + c])
            epsc[corp] = float(ch_e.name.split()[2])
            L.append("  %-12s ll_cb by epsilon: %s -> %g" % (corp, "  ".join("%g:%s" % (float(o.name.split()[2]), f3(o.m["ll_" + corp])) for o in grid), epsc[corp]))
        e_sel = dict(cur["eps_prior_mean"], **epsc)
        final = evaluate_opt(df, "selected epsilon (joint run)", 0, with_(cur, eps_prior_mean=e_sel), pool)
        keep = [o for o in grid if abs(float(o.name.split()[2]) - EPS_DEFAULT) < 1e-12][0]
        L += table(df, [keep, final], keep, final, "4b. Joint run with the chosen epsilons (vctk %g, commonvoice %g) against epsilon 1%% everywhere (VCTK, CV)" % (epsc["vctk"], epsc["commonvoice"]), corp_cols=True)
        sel["eps_prior_mean"] = e_sel
        cur = final.cfg
        sel_cfg = cur
        sel_opt = final

        # Summary of the round: pre-round design against the selection
        L += table(df, [o1, sel_opt], o1, sel_opt, "Summary: pre-round design against the selected options")

        # 5. voice quality --------------------------------------------------
        log("5 voice quality")
        vA = evaluate_opt(df, "core + H1*-H2*, CPPS (offsets on both)", 1, vq_config(with_(sel_cfg, voice_quality={"extra_cues": ["h1h2", "cpps"], "effect_cues": ["h1h2", "cpps"]})), pool)
        vB = evaluate_opt(df, "core + H1*-H2*, CPPS (no offsets)", 1, vq_config(with_(sel_cfg, voice_quality={"extra_cues": ["h1h2", "cpps"], "effect_cues": []})), pool)
        vC = evaluate_opt(df, "[info] core + H1*-H2* only (offset)", 1, vq_config(with_(sel_cfg, voice_quality={"extra_cues": ["h1h2"], "effect_cues": ["h1h2"]})), pool)
        vD = evaluate_opt(df, "[info] core + CPPS only (offset)", 1, vq_config(with_(sel_cfg, voice_quality={"extra_cues": ["cpps"], "effect_cues": ["cpps"]})), pool)
        L += table(df, [sel_opt, vA, vB, vC, vD], sel_opt, None,
                   "5. Voice-quality ablation (plan 106; NOT adopted on dev: decided on EARS). Fields: dsp.weight.h1h2_star_db (Iseli-Alwan corrected H1*-H2*, dB) and dsp.weight.cpps_praat_vowels_db (Praat-method CPPS over vowel frames, dB).")
        L.append("  Missing share: H1*-H2* %s, CPPS %s (all speakers have both). Device-shift term deferred (no multi-device recordings); corpus offsets are the only channel term." % (
            f3(df.h1h2.isna().mean(), 3), f3(df.cpps.isna().mean(), 3)))
        L.append("  Prediction of the draft: delta log loss < 0.01 nats (and no worse calibration). Observed (offsets): delta ll %+.4f, delta ECE %+.4f, delta ECEw %+.4f." % (
            vA.m["ll"] - sel_opt.m["ll"], vA.m["ece"] - sel_opt.m["ece"], vA.m["ecew"] - sel_opt.m["ecew"]))
        L.append("  Observed (no offsets): delta ll %+.4f, delta ECE %+.4f, delta ECEw %+.4f." % (vB.m["ll"] - sel_opt.m["ll"], vB.m["ece"] - sel_opt.m["ece"], vB.m["ecew"] - sel_opt.m["ecew"]))
        vq_pick = choose([vB, vA])  # the package's default variant: no offsets unless they help by more than the tolerance
        L.append("  Package default for the ablation model (frozen_params_vq.json): %s." % vq_pick.name)
        sel["voice_quality"] = {"extra_cues": ["h1h2", "cpps"], "effect_cues": [] if vq_pick is vB else ["h1h2", "cpps"], "adopted": False}

        # 6. typicality -----------------------------------------------------
        log("6 typicality")
        cvs = sel_opt.cv
        L += ["", "6. Typicality threshold: 2.5th percentile of own-class typicality (kept, not tuned). Share flagged 'less certain' (CV, selected design)", "-" * 110,
              "  all speakers %.4f; label F %.4f, label M %.4f" % (cvs.less_certain.mean(), cvs.less_certain[df.label == 1].mean(), cvs.less_certain[df.label == 0].mean())]
        for c, g in df.groupby("corpus"):
            L.append("  %-12s %.4f" % (c, cvs.loc[g.index, "less_certain"].mean()))
        L.append("  typicality under the all-speaker density, quantiles 1/5/25/50%%: %s" % " ".join("%.3f" % np.quantile(cvs.typ_all, q) for q in (0.01, 0.05, 0.25, 0.5)))
        yb = df.label.to_numpy()
        lc = cvs.less_certain.to_numpy()
        pb = cvs.p_label.to_numpy()
        L.append("  P(F) of the flagged speakers: median %.3f; share of flagged speakers whose label disagrees with P(F) > 0.5: %.3f; same share among the others: %.3f" % (
            np.median(pb[lc]), np.mean((pb[lc] > 0.5) != (yb[lc] == 1)), np.mean((pb[~lc] > 0.5) != (yb[~lc] == 1))))

        # 7. sensitivity fits ----------------------------------------------
        log("7 sensitivity")
        L += ["", "7. Sensitivity fits (draft section 9). Reference: the selected design. Same metrics; CV and LOCO refits.", "-" * 110]
        sens = []
        e1 = {k: 0.01 for k in sel_cfg["eps_prior_mean"]}
        sens.append(("eps = 1% everywhere (LibriSpeech too)", df, evaluate_opt(df, "eps 1% everywhere", 0, with_(sel_cfg, eps_prior_mean=e1), pool), None, sel_opt))
        nos = with_(sel_cfg, cues=[c for c in sel_cfg["cues"] if c != "ln_speak"], corpus_effect_cues=[c for c in sel_cfg["corpus_effect_cues"] if c != "ln_speak"])
        sens.append(("no /s/ cues (ln_speak removed)", df, evaluate_opt(df, "no /s/ cues", 0, nos, pool), None, sel_opt))
        flagged = (df.hum_r4 == True).to_numpy()  # noqa: E712
        dh = df[~flagged]
        cnt = df.assign(flag=flagged).groupby("corpus").flag.agg(["sum", "size"])
        hum_opt = evaluate_opt(dh, "hum-flagged dropped", 0, sel_cfg, pool)
        sens.append(("hum-flagged speakers dropped", dh, hum_opt, None,
                     Opt("reference on the same retained speakers", 0, sel_cfg, dh, sel_opt.cv.loc[dh.index], sel_opt.lo.loc[dh.index])))
        w, winfo = features.age_weights(df)
        dw = df.assign(w=w)
        cvw, low = run(dw, sel_cfg, pool)
        age_opt = Opt("age post-stratified fit", 0, sel_cfg, dw, cvw, low, w)
        sens.append(("age post-stratification (weighted fit and weighted scores)", dw, age_opt, w, Opt("reference, same weights", 0, sel_cfg, dw, sel_opt.cv, sel_opt.lo, w)))
        for name, d_, o, wt, ref in sens:
            L.append("")
            L.append("  %s: n=%d" % (name, len(d_)))
            L.append("    %-34s CV: ll_cb %s ECE %s ECEw %s AUC %s | LOCO: ll_cb %s ECE %s ECEw %s" % (
                ref.name, f3(ref.m["ll"]), f3(ref.m["ece"], 3), f3(ref.m["ecew"], 3), f3(ref.m["auc"], 3), f3(ref.ml["ll"]), f3(ref.ml["ece"], 3), f3(ref.ml["ecew"], 3)))
            L.append("    %-34s CV: ll_cb %s ECE %s ECEw %s AUC %s | LOCO: ll_cb %s ECE %s ECEw %s" % (
                o.name, f3(o.m["ll"]), f3(o.m["ece"], 3), f3(o.m["ecew"], 3), f3(o.m["auc"], 3), f3(o.ml["ll"]), f3(o.ml["ece"], 3), f3(o.ml["ecew"], 3)))
            L.append("    by corpus, CV ll_cb (reference -> sensitivity): " + "  ".join("%s %s -> %s" % (c[:6], f3(ref.m["ll_" + c]), f3(o.m["ll_" + c])) for c in sorted(d_.corpus.unique())))
            if name.startswith("eps"):
                L.append("    ll_cb of p(true class) (no label-flip cap): reference %s, sensitivity %s" % (
                    f3(mt.log_loss_cb(d_.label.to_numpy(), ref.cv.p_true.to_numpy())), f3(mt.log_loss_cb(d_.label.to_numpy(), o.cv.p_true.to_numpy()))))
        L.append("")
        L.append("  hum-flagged (R4 detection flag, data/validation/results/hum_flags.json; LibriSpeech and VCTK only): dropped / dev speakers: " +
                 ", ".join("%s %d / %d" % (c, cnt.loc[c, "sum"], cnt.loc[c, "size"]) for c in cnt.index) +
                 ". Common Voice has no R4 flags in this checkout (private release), so no Common Voice speaker is dropped; LibriSpeech speakers with too little pause stay.")
        L.append("  age weights: within each corpus x label cell with at least 3 age strata of 20 or more speakers, every stratum (teens, twenties, thirties, forties, fifties, sixty-plus)")
        L.append("  gets the same total weight (cell weight in those strata kept); everything else keeps weight 1. Applied to the fit (weighted EM) and to the scores (weighted ll_cb, ECE).")
        L.append("  strata used: %s; speakers with weight != 1: %d of %d; Kish effective n %.0f; weight range %.2f-%.2f; AUC not reported (unweighted only)." % (
            json.dumps(winfo["strata"], sort_keys=True), winfo["n_weighted"], len(df), winfo["kish_n"], w.min(), w.max()))

        # 8a. LibriTTS-P graded check (dev speakers) -----------------------------
        L += ["", "8a. LibriTTS-P graded check on dev speakers (CV predictions of the selected design): Spearman of P(F) with the listener femininity sum", "-" * 110]
        n_ann = df.groupby("corpus").ltp_sum.apply(lambda s: int(s.notna().sum()))
        L.append("  dev speakers with a LibriTTS-P annotation: " + ", ".join("%s %d of %d" % (c, n_ann[c], (df.corpus == c).sum()) for c in n_ann.index))
        L += evaluate.graded_lines(evaluate.graded_check(df, sel_opt.cv, B=1000, seed=base["seed"]))
        L.append("  The sum is about +7 for every female-labelled and -7 for every male-labelled speaker (7 listeners), so within a label there is almost no variation.")

        # 8b. paired bootstrap against the challenger ---------------------------------
        if a.emb_dir:
            log("8b challenger")
            from m3 import challenger

            paths.embeddings = a.emb_dir
            dfe, X, missing = challenger.load_frame(a.version, paths, file_cfg)
            cvp, lams = challenger.cv_predictions(dfe, X, log=log)
            key = lambda d: list(zip(d.corpus, d.speaker))
            core_p = pd.Series(sel_opt.cv.p_label.to_numpy(), index=pd.MultiIndex.from_tuples(key(df)))
            pc = core_p.loc[pd.MultiIndex.from_tuples(key(dfe))].to_numpy()
            L += ["", "8b. Paired speaker-bootstrap, challenger minus core (section 8 rule), on DEV CV predictions of both models. A code test, not a decision.", "-" * 110,
                  "  speakers %d (embedding missing for %d); challenger = frozen embeddings + logistic head, penalty chosen per fold (%s)" % (
                      len(dfe), len(missing), ", ".join("%g" % v for _, v in sorted(lams.items())))]
            res = compare.paired_bootstrap(dfe, pc, cvp, B=1000, seed=base["seed"])
            L += compare.format_result(res)
        else:
            L += ["", "8b. Paired bootstrap: not run (no --emb-dir)."]

    text = "\n".join(L) + "\n\nSelected options:\n" + json.dumps(sel, indent=1, sort_keys=True) + "\n"
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    print(text)
    if a.write_config:
        write_selection(paths, sel)
    return 0


def write_selection(paths, sel):
    """Write the selected options into config.json (keys: components, cues, corpus_effect_cues, eps_prior_mean, voice_quality)."""
    p = os.path.join(paths.m3, freeze.CONFIG_NAME)
    with open(p) as f:
        cfg = json.load(f)
    base = pre_round_cfg(cfg)
    cfg["components"] = sel["components"]
    cfg["cues"] = swap(base["cues"], "vdisp", sel["spread"])
    cfg["corpus_effect_cues"] = sel["corpus_effect_cues"]
    cfg["eps_prior_mean"] = sel["eps_prior_mean"]
    cfg["voice_quality"] = sel["voice_quality"]
    with open(p, "w") as f:  # one line per key, as the file has always been laid out
        f.write("{\n" + ",\n".join("  %s: %s" % (json.dumps(k), json.dumps(v)) for k, v in cfg.items()) + "\n}\n")
    return cfg


if __name__ == "__main__":
    sys.exit(main())
