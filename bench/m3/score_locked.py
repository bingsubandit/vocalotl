"""score-locked: the locked in-distribution fold and the external sets, scored once each, in the pre-registered order
(bench/PREREGISTRATION_M3_DRAFT.md section 6 and Amendment 2, item 11): 1 locked fold, 2 EARS, 3 SAA, 6 PTMV (descriptive).

Rules built in:
  * G2: the whole run needs --locked, M3_LOCKED_OK=1 and a FROZEN.json matching config, every code file and every parameter file. Each
    loader and `challenger.score_frozen` repeat the check, so no label of a locked or external set is read on another path.
  * Score once: a test whose report exists is refused (no overwrite); reports are created exclusively. A test may run only when every earlier
    test of the order has a report or runs in the same call.
  * Each report is aggregates only (no per-speaker row) and logs the sha256 of FROZEN.json and of the input files. Test 6 (PTMV) writes
    its report only to --ptmv-out (a folder outside the checkout, never printed) and leaves a marker without numbers in results/locked.
  * Test 4 (perception re-runs) is not scored here: `score_test4` refuses.
Decision rules applied: section 8 (challenger ships) on test 1 and EARS; the voice-quality ablation rule (plan 106) on EARS; the EARS
ECE bar of 0.10 (flag only); section 9 sensitivity fits on test 1.
"""
import json
import os

import numpy as np
import pandas as pd

from . import challenger, compare, data, evaluate, external, features, freeze
from . import metrics as mt
from .model import Model, fit_model, to_label_prob, vq_config

ORDER = ("1", "2", "3", "6")
REPORT_NAMES = {"1": "test1_locked_fold.txt", "2": "test2_ears.txt", "3": "test3_saa.txt", "6": "test6_ptmv.done.json"}
M3C_EDGES = (0.10, 0.35, 0.65, 0.90)  # Amendment 2, item 7
ECE_BAR_EARS = 0.10  # section 8: above this M3c keeps "still being tested"
VQ_ECE_MARGIN = compare.ECE_MARGIN  # the voice-quality rule reads "without hurting calibration" with the section 8 margin
BOOT = 1000


class ScoreOnceError(RuntimeError):
    pass


class OrderError(RuntimeError):
    pass


class Test4Refused(RuntimeError):
    pass


def score_test4(*args, **kwargs):
    """Test 4 (perception re-runs: Hillenbrand & Clark 2009, Gelfer & Bennett 2013, Skuk & Schweinberger 2014) has its own resynthesis tool
    (bench/m3/resynth) and is scored later, outside this package. This stub refuses to run."""
    raise Test4Refused("test 4 (perception re-runs) is not scored by score-locked; it is run with its own tool after tests 1, 2, 3 and 6")


# ---------- report files ----------
def report_path(paths, test):
    return os.path.join(paths.locked_results, REPORT_NAMES[test])


def write_once(path, text):
    """Create `path` exclusively; an existing file is never replaced."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "x") as f:
            f.write(text)
    except FileExistsError:
        raise ScoreOnceError("%s exists: this test was already scored; reports are never overwritten" % path)


def check_once_and_order(paths, tests):
    """Refuse before any data is read: an already reported test, or a test whose predecessors in ORDER are neither reported nor in `tests`."""
    for t in tests:
        if os.path.exists(report_path(paths, t)):
            raise ScoreOnceError("test %s already has a report (%s); it is scored once" % (t, report_path(paths, t)))
    for t in tests:
        for e in ORDER[:ORDER.index(t)]:
            if e not in tests and not os.path.exists(report_path(paths, e)):
                raise OrderError("test %s needs test %s first (order %s)" % (t, e, ", ".join(ORDER)))


def parse_tests(spec):
    """'1,2' -> ('1','2') in pre-registered order. '4' refuses (stub); unknown names are an error."""
    want = {s.strip() for s in str(spec).split(",") if s.strip()}
    if "4" in want:
        score_test4()
    bad = want - set(ORDER)
    if bad:
        raise ValueError("unknown test(s) %s; tests are %s (4 is a stub)" % (sorted(bad), ", ".join(ORDER)))
    return tuple(t for t in ORDER if t in want)


def read_summary(paths, test):
    """The `summary:` JSON line of an earlier report (aggregates), or None."""
    p = report_path(paths, test)
    if not os.path.exists(p) or p.endswith(".json"):
        return None
    for line in open(p):
        if line.startswith("summary: "):
            return json.loads(line[len("summary: "):])
    return None


# ---------- frozen package ----------
class Frozen:
    """The frozen models, loaded after the guard."""

    def __init__(self, paths, cfg):
        data.check_locked_allowed(paths, True)
        self.paths, self.cfg = paths, cfg
        self.sha = freeze.frozen_sha256(paths)
        with open(paths.frozen) as f:
            self.record = json.load(f)
        with open(os.path.join(paths.m3, freeze.PARAMS_NAME)) as f:
            self.core = Model.from_dict(cfg, json.load(f))
        self.vq_cfg = vq_config(cfg)
        pv = os.path.join(paths.m3, freeze.PARAMS_VQ_NAME)
        self.vq = None
        if os.path.exists(pv):
            with open(pv) as f:
                self.vq = Model.from_dict(self.vq_cfg, json.load(f))
        self.has_head = os.path.exists(os.path.join(paths.m3, freeze.PARAMS_CHALLENGER_NAME))

    def predict(self, df):
        out = {"core": self.core.predict(df, intervals=False)}
        if self.vq is not None:
            out["vq"] = self.vq.predict(df, intervals=False)
        return out

    def header(self, title, inputs=None):
        r = self.record
        L = [title, "=" * 78, "FROZEN.json sha256 %s" % self.sha,
             "config sha256 %s; cue table version %s" % (r["config_sha256"][:16], r.get("cue_table_version")),
             "Aggregates only; no per-speaker rows. Scored once. Core model reported as it comes out; nothing here is re-tuned."]
        for k, v in sorted((inputs or {}).items()):
            L.append("input %s sha256 %s" % (k, v))
        return L + [""]


# ---------- shared blocks ----------
def _f(x, nd=3):
    return evaluate._fmt(x, nd)


def blk(name, y, p, less=None):
    return evaluate.block(name, mt.summary(y, p, less=less))


def corpus_blocks(df, p_by_corpus_fn, min_n=5):
    """One block per corpus; a corpus with fewer than `min_n` speakers is a count only (VCTK test has 4 speakers)."""
    L = []
    for c, g in df.groupby("corpus"):
        if len(g) < min_n:
            L.append("  %-26s n=%d (nF=%d nM=%d): count only, fewer than %d speakers" % (c, len(g), (g.label == 1).sum(), (g.label == 0).sum(), min_n))
        else:
            L.append(p_by_corpus_fn(c, g))
    return L


def reweighted_lines(df, p, cfg, name):
    return [evaluate.weighted_block(df, pd.DataFrame({"p_label": p}, index=df.index), cfg, name)]


def band_lines(df, p, w=None):
    """M3c cut-points (Amendment 2, item 7): observed F rate in each P(F) band, unweighted and 50/50 reweighted per corpus."""
    y = df["label"].to_numpy()
    wb = mt.balance_weights(df["corpus"].to_numpy(), y)
    e = (0.0,) + M3C_EDGES + (1.0,)
    b = np.minimum(np.searchsorted(e, p, side="right") - 1, len(e) - 2)
    L = ["    %-14s %6s %9s %9s %9s" % ("P(F) band", "n", "mean P(F)", "obs F", "obs F (50/50)")]
    for k in range(len(e) - 1):
        m = b == k
        if not m.any():
            L.append("    [%.2f, %.2f%s %6d" % (e[k], e[k + 1], "]" if k == len(e) - 2 else ")", 0))
            continue
        L.append("    [%.2f, %.2f%s %6d %9.3f %9.3f %9.3f" % (e[k], e[k + 1], "]" if k == len(e) - 2 else ")", m.sum(), p[m].mean(), y[m].mean(),
                                                               np.average(y[m], weights=wb[m])))
    return L


def reliability_lines(df, p, cfg):
    y = df["label"].to_numpy()
    L = ["    %3s %6s %8s %8s" % ("bin", "n", "mean_p", "observed")]
    for r in mt.reliability(y, p, cfg["reliability_bins"]):
        L.append("    %3d %6d %8.3f %8.3f" % (r["bin"], r["n"], r["mean_p"], r["obs"]))
    return L


def ece_pair(df, p, cfg):
    y = df["label"].to_numpy()
    w = mt.balance_weights(df["corpus"].to_numpy(), y)
    return mt.ece(y, p, cfg["reliability_bins"]), mt.ece(y, p, cfg["reliability_bins"], w)


def missing_cue_lines(df, cfg):
    L = ["Missing cues (share of speakers; marginalised by the model):"]
    for c, g in df.groupby("corpus"):
        L.append("  %-12s " % c + "  ".join("%s=%.3f" % (k, g[k].isna().mean()) for k in cfg["cues"]))
    return L


def groups_lines(df, p_label, cfg, cols, rng):
    pr = pd.DataFrame({"p_label": p_label}, index=df.index)
    L = []
    for col, title in evaluate.GROUPS:
        if col in cols:
            L += evaluate.group_table(df, pr, cfg, col, title, rng)
    return L


def paired(df, p_a, p_b, name_a, name_b, cfg, groups=True):
    res = compare.paired_bootstrap(df, p_a, p_b, B=BOOT, seed=cfg["seed"], groups=groups)
    return res, compare.format_result(res, name_a, name_b)


def vq_rule(res):
    """Plan 106 / section 8 'Voice-quality ablation: adopted only by the rule of plan 106, on EARS': the package is adopted only if it lowers
    held-out class-balanced log loss (95% paired-bootstrap CI of the difference VQ - core entirely below 0) without hurting calibration
    (upper bound of the ECE difference at most the section 8 margin). Everything else: not adopted."""
    lo_ok = bool(res["d_ll_ci"][1] < 0)
    ece_ok = bool(res["d_ece_ci"][1] <= VQ_ECE_MARGIN)
    return dict(ll_below_zero=lo_ok, ece_ok=ece_ok, adopted=bool(lo_ok and ece_ok))


def vq_lines(res, rule):
    f = lambda x: "%+.4f" % x
    return ["  voice-quality package minus core (paired speaker bootstrap, %d resamples): delta class-balanced log loss %s [%s, %s]; delta ECE %s [%s, %s]" % (
        res["B"], f(res["d_ll"]), f(res["d_ll_ci"][0]), f(res["d_ll_ci"][1]), f(res["d_ece"]), f(res["d_ece_ci"][0]), f(res["d_ece_ci"][1])),
        "  plan 106 rule: delta log loss CI below 0: %s; delta ECE upper bound <= %.2f: %s -> voice quality adopted: %s" % (
            rule["ll_below_zero"], VQ_ECE_MARGIN, rule["ece_ok"], rule["adopted"]),
        "  prediction (Amendment 2, item 8): delta log loss < 0.01 nats and not adopted -> %s; %s" % (
            "met" if res["d_ll"] < 0.01 else "NOT met", "met" if not rule["adopted"] else "NOT met (adopted)")]


def native_rate_lines(rows):
    from collections import Counter

    c = Counter(str(r.get("quality", {}).get("native_rate")) for r in rows)
    return ["Native sample rate of the pooled speaker recordings (Hz: speakers): " + ", ".join("%s: %d" % (k, v) for k, v in sorted(c.items()))]


# ---------- sensitivity fits (section 9) ----------
def _dev_frame(paths, version, cfg):
    return features.build_features(data.load_rows(version, locked=False, paths=paths), cfg)


def _sens_line(name, d, ref_p, p, w=None):
    y = d["label"].to_numpy()
    bw = mt.balance_weights(d["corpus"].to_numpy(), y)
    f = lambda q: (mt.log_loss_cb(y, q, w), mt.ece(y, q, 10, w), mt.ece(y, q, 10, bw if w is None else bw * w), mt.auc(y, q) if w is None else float("nan"))
    a, b = f(ref_p), f(p)
    return ["  %s: n=%d" % (name, len(d)),
            "    reference core        ll_cb %s ECE %s ECEw %s AUC %s" % (_f(a[0], 4), _f(a[1], 4), _f(a[2], 4), _f(a[3], 4)),
            "    sensitivity fit       ll_cb %s ECE %s ECEw %s AUC %s" % (_f(b[0], 4), _f(b[1], 4), _f(b[2], 4), _f(b[3], 4))]


def sensitivity_lines(paths, cfg, version, df, core_p, which):
    """Section 9: refit on all dev speakers (dev folds only, same code and config as the frozen fit, no bootstrap) and score the locked or external
    frame `df` (core_p = the frozen core's P(F) on it). Reported, never selected on. `which` is a subset of eps, nos, hum, age."""
    dev = _dev_frame(paths, version, cfg)
    L = ["Sensitivity fits (section 9; refitted on dev only, scored here; reported, never selected on)", "-" * 78]
    if "eps" in which:
        c = dict(cfg, eps_prior_mean={k: 0.01 for k in cfg["eps_prior_mean"]})
        c["eps_default"] = 0.01
        p = fit_model(dev, c, intervals=False).predict(df, intervals=False)["p_label"].to_numpy()
        L += _sens_line("eps = 1% everywhere (cue-supported rate; LibriSpeech too)", df, core_p, p)
    if "nos" in which:
        c = dict(cfg, cues=[k for k in cfg["cues"] if k != "ln_speak"], corpus_effect_cues=[k for k in cfg["corpus_effect_cues"] if k != "ln_speak"])
        p = fit_model(dev, c, intervals=False).predict(df, intervals=False)["p_label"].to_numpy()
        L += _sens_line("no /s/ cues (ln_speak removed)", df, core_p, p)
    if "hum" in which:
        keep = ~(df["hum_r4"] == True).to_numpy()  # noqa: E712
        dk = ~(dev["hum_r4"] == True).to_numpy()  # noqa: E712
        d2 = df[keep]
        p = fit_model(dev[dk], cfg, intervals=False).predict(d2, intervals=False)["p_label"].to_numpy()
        L += _sens_line("hum-flagged speakers dropped from fit and score", d2, core_p[keep], p)
        L.append("    (R4 detection flag; dropped %d of %d scored and %d of %d dev speakers; flags exist for LibriSpeech and VCTK only, so none are dropped in other corpora)" % (
            (~keep).sum(), len(df), (~dk).sum(), len(dev)))
    if "age" in which:
        w_dev, _ = features.age_weights(dev)
        w, info = features.age_weights(df)
        p = fit_model(dev.assign(w=w_dev), cfg, intervals=False).predict(df, intervals=False)["p_label"].to_numpy()
        L += _sens_line("age post-stratification (weighted fit on dev, weighted scores; Kish n %.0f, %d speakers with weight != 1)" % (info["kish_n"], info["n_weighted"]),
                        df, core_p, p, w)
    return L + [""]


# ---------- test 1 ----------
def predictions_test1(df, p, graded_core, cfg):
    L = ["Predictions (Amendment 2, item 8) next to outcomes", "-" * 78]
    y = df["label"].to_numpy()

    def one(name, ok, val):
        L.append("  %-62s %-8s %s" % (name, "met" if ok else "NOT met", val))

    for c, g in df.groupby("corpus"):
        if len(g) < 5:
            continue
        i = df.index.get_indexer(g.index)
        auc, ll = mt.auc(y[i], p[i]), mt.log_loss_cb(y[i], p[i])
        if c == "librispeech":
            one("LibriSpeech AUC >= 0.99", auc >= 0.99, "AUC %s" % _f(auc))
            one("LibriSpeech class-balanced log loss 0.015-0.06", 0.015 <= ll <= 0.06, "ll_cb %s" % _f(ll, 4))
        if c == "commonvoice":
            one("Common Voice AUC >= 0.96", auc >= 0.96, "AUC %s" % _f(auc))
            one("Common Voice class-balanced log loss 0.12-0.22", 0.12 <= ll <= 0.22, "ll_cb %s" % _f(ll, 4))
    ew = ece_pair(df, p, cfg)[1]
    one("50/50-reweighted ECE <= 0.03 overall", ew <= 0.03, "ECEw %s" % _f(ew, 4))
    for r in graded_core:
        if r["group"].startswith("label "):
            one("LibriTTS-P Spearman > 0 within %s" % r["group"], bool(r["rho"] > 0), "rho %s" % _f(r["rho"]))
    return L + [""]


def test1(fz, args, rng_seed=None):
    paths, cfg = fz.paths, fz.cfg
    rows = data.load_rows(args.version, locked=True, paths=paths)
    df = features.build_features(rows, cfg)
    prs = fz.predict(df)
    y = df["label"].to_numpy()
    pc = prs["core"]["p_label"].to_numpy()
    rng = np.random.default_rng(cfg["seed"])
    inputs = {"cues/%s.%s" % (c, args.version): freeze.sha256_file(os.path.join(paths.cues, "%s.speakers.%s.jsonl" % (c, args.version)))
              for c in ("librispeech", "vctk", "commonvoice")}
    for fn in sorted(set(data.SPLIT_FILES.values())):
        inputs["splits/" + fn] = freeze.sha256_file(os.path.join(paths.splits, fn))
    L = fz.header("M3 test 1: locked in-distribution fold (core, voice-quality package, challenger)", inputs)
    L += ["Speakers scored (locked fold, after exclusions):"]
    for (c, lab), g in df.groupby(["corpus", "label_name"]):
        L.append("  %-12s %s %5d" % (c, lab, len(g)))
    L += missing_cue_lines(df, cfg) + [""]
    L += ["Core model", "-" * 78, evaluate.block("all", evaluate._sum(df, prs["core"])), evaluate.block("all, P(true class) not label", evaluate._sum(df, prs["core"].assign(p_label=prs["core"]["p_true"])))]
    L += corpus_blocks(df, lambda c, g: evaluate.block(c, evaluate._sum(g, prs["core"].loc[g.index])))
    L += ["", "Calibration after reweighting each corpus to 50/50 classes (prior stays 0.5), beside the unweighted values"] + reweighted_lines(df, pc, cfg, "all")
    L += [evaluate.weighted_block(g, prs["core"].loc[g.index], cfg, c) for c, g in df.groupby("corpus") if len(g) >= 5]
    L += ["", "Reliability (all speakers, %d bins of P(F))" % cfg["reliability_bins"]] + reliability_lines(df, pc, cfg)
    L += ["", "Observed F rate in the M3c P(F) bands (cut-points 0.10, 0.35, 0.65, 0.90)"] + band_lines(df, pc)
    L += ["", "Typicality: share flagged less certain %.4f (F %.4f, M %.4f)" % (prs["core"]["less_certain"].mean(), prs["core"]["less_certain"][df.label == 1].mean(),
                                                                         prs["core"]["less_certain"][df.label == 0].mean())]
    L += ["", "LibriTTS-P graded check, core (Spearman of P(F) log odds with the listener femininity sum)"]
    gcore = evaluate.graded_check(df, prs["core"], seed=cfg["seed"])
    L += evaluate.graded_lines(gcore)
    if "vq" in prs:
        L += ["", "Core + voice quality (frozen package)", "-" * 78, evaluate.block("all", evaluate._sum(df, prs["vq"]))]
        L += corpus_blocks(df, lambda c, g: evaluate.block(c, evaluate._sum(g, prs["vq"].loc[g.index])))
        L += ["  LibriTTS-P graded check, core + voice quality:"] + evaluate.graded_lines(evaluate.graded_check(df, prs["vq"], seed=cfg["seed"]))
        res, lines = paired(df, pc, prs["vq"]["p_label"].to_numpy(), "core", "core+vq", cfg, groups=False)
        L += ["  paired comparison (descriptive here; the voice-quality rule is applied on EARS):"] + lines[:3]
    summary = dict(test=1, n=int(len(df)), ll_cb=mt.log_loss_cb(y, pc), auc=mt.auc(y, pc), ece=ece_pair(df, pc, cfg)[0], ecew=ece_pair(df, pc, cfg)[1])
    # challenger and section 8
    L += ["", "Challenger (frozen ECAPA-TDNN embedding head) and the section 8 rule", "-" * 78]
    if not fz.has_head:
        L.append("  no frozen_params_challenger.json: the challenger is not scored")
        summary["ships_test1"] = None
    else:
        if not args.emb_dir:
            raise ValueError("--emb-dir (merged <corpus>.embeddings.<version>.jsonl) is required: the frozen package has a challenger head")
        paths.embeddings = args.emb_dir
        rows_e, missing = data.load_embeddings(args.version, locked=True, paths=paths)  # same guard and filters
        key = lambda r: (r["corpus"], str(r["speaker"]))
        have = {key(r): r["_embedding"] for r in rows_e}
        sel = [i for i, r in enumerate(rows) if key(r) in have]
        dfe = df.iloc[sel].reset_index(drop=True)
        X = np.array([have[key(rows[i])] for i in sel], float)
        pch = challenger.score_frozen(paths, X, True)
        pce = prs["core"]["p_label"].to_numpy()[sel]
        ye = dfe["label"].to_numpy()
        L.append("  speakers with an embedding %d of %d (without: %d)" % (len(dfe), len(df), len(df) - len(dfe)))
        L += [blk("challenger, all", ye, pch), blk("core, same speakers", ye, pce)]
        L += corpus_blocks(dfe, lambda c, g: blk("challenger " + c, ye[dfe.index.get_indexer(g.index)], pch[dfe.index.get_indexer(g.index)]))
        L += reweighted_lines(dfe, pch, cfg, "challenger all")
        res, lines = paired(dfe, pce, pch, "core", "challenger", cfg)
        L += lines
        summary["ships_test1"] = bool(compare.ship_rule(res)["ships"])
        summary["d_ll_test1"] = res["d_ll"]
    L += ["", "Group reports, core (95%% speaker-bootstrap CIs, %d resamples; groups under %d speakers are counts only)" % (cfg["group_bootstrap"], cfg["min_group_n"])]
    L += groups_lines(df, pc, cfg, {c for c, _ in evaluate.GROUPS}, rng)
    L += [""] + predictions_test1(df, pc, gcore, cfg)
    L += sensitivity_lines(paths, cfg, args.version, df, pc, ("eps", "nos", "hum", "age"))
    L += ["summary: " + json.dumps(summary, sort_keys=True), ""]
    return "\n".join(L)


# ---------- test 2: EARS ----------
def _style_delta_lines(dfs, prs, styles):
    """Within-speaker change of P(F) with style (core): per-speaker P(F) of the style's pooled speaker line minus that of the regular pooled
    line, same speakers only. `styles` = {style: (frame, predictions)}. Secondary, descriptive. Returns (lines, {style: median delta})."""
    rng = np.random.default_rng(0)
    reg = prs["core"]
    pos = {s: i for i, s in enumerate(dfs["speaker"])}
    lab = dfs["label_name"].to_numpy()
    L = ["Within-speaker change of P(F) with style (core; per-speaker P(F) of the style's pooled speaker lines minus P(F) of the regular pooled lines; secondary, descriptive)", "-" * 78]
    out = {}
    for s, pred in (("highpitch", "> 0"), ("lowpitch", "< 0")):
        dfx, prx = styles[s][:2]
        px = prx["core"]
        j = [(pos[sp], k) for k, sp in enumerate(dfx["speaker"]) if sp in pos]
        i_r, i_s = [a for a, _ in j], [b for _, b in j]
        d = px["p_label"].to_numpy()[i_s] - reg["p_label"].to_numpy()[i_r]
        zr = (reg["ll_F"] - reg["ll_M"]).to_numpy()[i_r]
        zs = (px["ll_F"] - px["ll_M"]).to_numpy()[i_s]
        dz = zs - zr
        n = len(d)
        if n == 0:
            L.append("  %s minus regular: no common speakers" % s)
            continue
        boots = [np.median(d[rng.integers(0, n, n)]) for _ in range(1000)] if n >= 5 else []
        ci = (np.percentile(boots, 2.5), np.percentile(boots, 97.5)) if boots else (float("nan"),) * 2
        L.append("  %s minus regular: n=%d speakers; delta P(F): median %+.4f [95%% CI %+.4f, %+.4f], IQR [%+.4f, %+.4f], share > 0 %.3f; delta log odds median %+.3f" % (
            s, n, np.median(d), ci[0], ci[1], np.percentile(d, 25), np.percentile(d, 75), np.mean(d > 0), np.median(dz)))
        lb = lab[i_r]
        for g in ("F", "M"):
            m = lb == g
            if m.sum() >= 5:
                L.append("    label %s: n=%d median delta P(F) %+.4f, share > 0 %.3f" % (g, m.sum(), np.median(d[m]), np.mean(d[m] > 0)))
            else:
                L.append("    label %s: n=%d (fewer than 5: count only)" % (g, m.sum()))
        ok = (np.median(d) > 0) if s == "highpitch" else (np.median(d) < 0)
        L.append("    prediction (section 7): median delta P(F) %s -> %s" % (pred, "met" if ok else "NOT met"))
        out[s] = float(np.median(d))
    return L + [""], out


def test2(fz, args):
    paths, cfg = fz.paths, fz.cfg
    for flag in ("ears_cues", "ears_cues_highpitch", "ears_cues_lowpitch"):
        if not getattr(args, flag, None):
            raise ValueError("test 2 needs --%s (regular, high-pitch and low-pitch EARS extractions, one style each)" % flag.replace("_", "-"))
    E = external.load_ears(args.ears_cues, paths, True, style="regular")
    c = E["counts"]
    dfs = external.build_frame(E["speakers"], cfg)
    prs = fz.predict(dfs)
    styles = {}
    style_inputs = {}
    for s, spec in (("highpitch", args.ears_cues_highpitch), ("lowpitch", args.ears_cues_lowpitch)):
        S = external.load_ears(spec, paths, True, style=s, age_map=E["age_map"])
        style_inputs.update({"cues-%s/%s" % (s, k): v for k, v in external.sha256_files(S["files"]).items()})
        dfx = external.build_frame(S["speakers"], cfg)
        styles[s] = (dfx, fz.predict(dfx), S["counts"])
    rng = np.random.default_rng(cfg["seed"])
    inputs = {"cues-regular/" + k: v for k, v in external.sha256_files(E["files"]).items()}
    inputs.update(style_inputs)
    A = None
    if getattr(args, "ears_cues_all", None):
        A = external.load_ears(args.ears_cues_all, paths, True, style=None, age_map=E["age_map"])
        inputs.update({"cues-allstyles/" + k: v for k, v in external.sha256_files(A["files"]).items()})
    X = idx = None
    if fz.has_head:
        if not args.ears_emb:
            raise ValueError("--ears-emb is required: the frozen package has a challenger head")
        X, idx = external.load_embeddings(args.ears_emb, E["speakers"], "ears", paths, True)
        inputs.update({"emb-regular/" + k: v for k, v in external.sha256_files(external.jsonl_files(args.ears_emb)).items()})
    L = fz.header("M3 test 2: EARS (Rainbow Passage, regular style pooled per speaker; core, voice-quality package, challenger)", inputs)
    L += ["Speakers scored: %d (F %d, M %d); expected %d. Speakers not F or M, not reported (fewer than 5): %d. Speaker lines failed: %d; failed files: %d." % (
        c["scored"], (dfs.label == 1).sum(), (dfs.label == 0).sum(), external.EARS_EXPECTED_SCORED, c["not_scored"], c["speaker_failed"], c["utt_failed"]),
        "Style of the primary extraction (checked on its per-file lines): %s" % ", ".join(c["styles_present"]),
        "Age bands (decision 7: men's bands with fewer than 5 men merged, same map for all): " + ", ".join("%s->%s" % kv for kv in sorted(E["age_map"].items()) if kv[0] != kv[1]) + " (others unchanged)"]
    L += native_rate_lines(E["speakers"]) + [""]
    L += ["VIEW (L7). Primary: the regular-style Rainbow files (8 per speaker) pooled into one speaker line, the same way the model's training speaker lines are pooled;",
          "the challenger's embedding is made from the regular files only. Secondary: within-speaker change of P(F) from the high-pitch and low-pitch pooled lines.",
          "The all-styles pooled lines, if given, are a labelled sensitivity line only.", ""]
    d, y, pc = dfs, dfs["label"].to_numpy(), prs["core"]["p_label"].to_numpy()
    summary = dict(test=2, view="regular_pooled")
    L += ["View: regular style pooled per speaker [primary] (n=%d)" % len(d), "=" * 78]
    L += [blk("core", y, pc, prs["core"]["less_certain"].to_numpy())]
    if "vq" in prs:
        L.append(blk("core + voice quality", y, prs["vq"]["p_label"].to_numpy()))
    L += ["  calibration, 50/50 reweighted beside unweighted:"] + reweighted_lines(d, pc, cfg, "core")
    L += ["  reliability (core):"] + reliability_lines(d, pc, cfg)
    L += ["  observed F rate in the M3c bands (core):"] + band_lines(d, pc)
    e_u, e_w = ece_pair(d, pc, cfg)
    L += ["  EARS ECE bar %.2f (section 8; above it M3c keeps 'still being tested'): 50/50-reweighted ECE %s -> %s; unweighted ECE %s -> %s" % (
        ECE_BAR_EARS, _f(e_w, 4), "FLAG (above)" if e_w > ECE_BAR_EARS else "below", _f(e_u, 4), "above" if e_u > ECE_BAR_EARS else "below")]
    sv = dict(n=int(len(d)), ll_cb=mt.log_loss_cb(y, pc), auc=mt.auc(y, pc), ece=e_u, ecew=e_w, ece_flag=bool(e_w > ECE_BAR_EARS))
    if "vq" in prs:
        pv_ = prs["vq"]["p_label"].to_numpy()
        res, _ = paired(d, pc, pv_, "core", "core+vq", cfg, groups=False)
        rule = vq_rule(res)
        L += ["  Voice-quality ablation (plan 106, on EARS):"] + vq_lines(res, rule)
        sv["vq_adopted"] = rule["adopted"]
        sv["d_ll_vq"] = res["d_ll"]
    if fz.has_head:
        de = d.iloc[idx].reset_index(drop=True)
        pch = challenger.score_frozen(paths, X, True)
        pce = np.asarray(pc)[idx]
        ye = de["label"].to_numpy()
        L += ["  Challenger (frozen head, regular-only embeddings), speakers with an embedding %d of %d:" % (len(de), len(d)), "  " + blk("challenger", ye, pch), "  " + blk("core, same speakers", ye, pce)]
        L += reweighted_lines(de, pch, cfg, "challenger")
        res, lines = paired(de, pce, pch, "core", "challenger", cfg)
        L += lines
        sv["ships_ears"] = bool(compare.ship_rule(res)["ships"])
        sv["d_ll_ears"] = res["d_ll"]
        test1 = read_summary(paths, "1")
        if test1 and test1.get("ships_test1") is not None:
            both = bool(sv["ships_ears"] and test1["ships_test1"])
            L += ["  Section 8 on test 1 AND EARS: test 1 would ship: %s; EARS would ship: %s -> challenger ships: %s" % (test1["ships_test1"], sv["ships_ears"], both)]
            sv["challenger_ships"] = both
    L += ["  Group reports, core (95%% speaker-bootstrap CIs, %d resamples):" % cfg["group_bootstrap"]]
    L += groups_lines(d, pc, cfg, {"label_name", "age_band", "f0_band", "snr_band"}, rng)
    L += [""]
    summary["primary"] = sv
    test1 = read_summary(paths, "1")
    L += ["Predictions (Amendment 2, item 8) next to outcomes", "-" * 78]
    if test1:
        L.append("  EARS log loss above test 1's: %s (EARS %s, test 1 %s)" % ("met" if sv["ll_cb"] > test1["ll_cb"] else "NOT met", _f(sv["ll_cb"], 4), _f(test1["ll_cb"], 4)))
    else:
        L.append("  EARS log loss above test 1's: test 1 summary not found")
    L.append("  EARS ECE <= 0.05: %s (reweighted %s, unweighted %s)" % ("met" if sv["ecew"] <= 0.05 else "NOT met", _f(sv["ecew"], 4), _f(sv["ece"], 4)))
    L.append("  challenger: no clear win on EARS: %s" % ("met" if not sv.get("ships_ears") else "NOT met (ships on EARS alone)"))
    L += [""]
    sl, deltas = _style_delta_lines(dfs, prs, styles)
    L += sl
    summary["style_delta_median"] = deltas
    if A is not None:
        da = external.build_frame(A["speakers"], cfg)
        pa = fz.predict(da)["core"]["p_label"].to_numpy()
        ya = da["label"].to_numpy()
        L += ["SENSITIVITY (not the primary view): all seven styles pooled per speaker (whisper, loud, fast, slow, high and low pitch included), n=%d" % len(da), "-" * 78,
              blk("core, all-styles pooled", ya, pa)]
        ea_u, ea_w = ece_pair(da, pa, cfg)
        L += ["  ECE: 50/50-reweighted %s, unweighted %s" % (_f(ea_w, 4), _f(ea_u, 4)), ""]
        summary["sensitivity_all_styles"] = dict(n=int(len(da)), ll_cb=mt.log_loss_cb(ya, pa), auc=mt.auc(ya, pa), ece=ea_u, ecew=ea_w)
    L += ["Sensitivity (section 9), on the regular pooled speaker lines"]
    L += sensitivity_lines(paths, cfg, args.version, dfs, prs["core"]["p_label"].to_numpy(), ("nos",))
    L += ["summary: " + json.dumps(summary, sort_keys=True), ""]
    return "\n".join(L)


# ---------- test 3: SAA ----------
def test3(fz, args):
    paths, cfg = fz.paths, fz.cfg
    S = external.load_saa(args.saa_cues, paths, True)
    c = S["counts"]
    df = external.build_frame(S["speakers"], cfg)
    prs = fz.predict(df)
    rng = np.random.default_rng(cfg["seed"])
    inputs = {"cues/" + k: v for k, v in external.sha256_files(S["files"]).items()}
    inputs["saa_frozen_list.json (file)"] = S["list_sha256"]
    X = idx = None
    if fz.has_head:
        if not args.saa_emb:
            raise ValueError("--saa-emb is required: the frozen package has a challenger head")
        X, idx = external.load_embeddings(args.saa_emb, S["speakers"], "saa", paths, True)
        inputs.update({"emb/" + k: v for k, v in external.sha256_files(external.jsonl_files(args.saa_emb)).items()})
    L = fz.header("M3 test 3: Speech Accent Archive (core, voice-quality package, challenger)", inputs)
    L += ["Frozen list %d speakers; speaker lines read %d (failed %d, not in the list %d); scored %d; list entries without a cue line %d" % (
        c["list"], c["speaker_lines"], c["speaker_failed"], c["not_in_list"], c["scored"], c["list_without_cue_line"])]
    L += native_rate_lines(S["speakers"])
    L += ["Labels: the archive's binary `gender` column (collection method unknown). /s/ cues are not blanked for band limits (no band check was run on SAA); see the no-/s/ sensitivity below.", ""]
    pc = prs["core"]["p_label"].to_numpy()
    eng = df["english_l1"].to_numpy()
    summary = dict(test=3)
    pch = None
    if fz.has_head:
        sp_all = df["speaker"].tolist()
        pch = np.full(len(df), np.nan)
        pch[idx] = challenger.score_frozen(paths, X, True)

    def section(name, m, primary=False):
        d = df[m].reset_index(drop=True)
        y = d["label"].to_numpy()
        out = ["%s (n=%d, F %d, M %d)%s" % (name, len(d), (y == 1).sum(), (y == 0).sum(), " [primary]" if primary else ""), "-" * 78]
        if len(d) < 5 or len(set(y)) < 2:
            return out + ["  count only"], None
        out += ["  " + blk("core", y, pc[m]), "  calibration 50/50 reweighted: " + reweighted_lines(d, pc[m], cfg, "core")[0].strip()]
        if "vq" in prs:
            out.append("  " + blk("core + voice quality", y, prs["vq"]["p_label"].to_numpy()[m]))
        res = None
        if pch is not None:
            ok = m & ~np.isnan(pch)
            de = df[ok].reset_index(drop=True)
            out.append("  " + blk("challenger (%d with embedding)" % ok.sum(), de["label"].to_numpy(), pch[ok]))
            out.append("  " + blk("core, same speakers", de["label"].to_numpy(), pc[ok]))
            res, lines = paired(de, pc[ok], pch[ok], "core", "challenger", cfg, groups=False)
            out += ["  paired comparison (descriptive; the section 8 rule is applied on test 1 and EARS):"] + lines[:3]
        return out, res

    allm = np.ones(len(df), bool)
    s_en, res_en = section("English-L1 speakers", eng, primary=True)
    L += s_en + [""]
    L += section("All frozen-list speakers", allm)[0] + [""]
    L += section("Non-English-L1 speakers", ~eng)[0] + [""]
    y = df["label"].to_numpy()
    summary.update(n=int(len(df)), n_english=int(eng.sum()), ll_cb_english=mt.log_loss_cb(y[eng], pc[eng]) if eng.sum() >= 5 else None,
                   auc_english=mt.auc(y[eng], pc[eng]) if eng.sum() >= 5 else None)
    L += ["L1 family (secondary; mapping `external.SAA_FAMILIES` committed before scoring; families under 5 speakers are counts only), core"]
    L += ["  %-44s %5s %5s %5s  %-22s %-22s" % ("family", "n", "nF", "nM", "AUC", "logloss_cb")]
    for fam, g in df.groupby("l1_family"):
        yy, pp = g["label"].to_numpy(), pc[g.index]
        if len(g) < cfg["min_group_n"]:
            L.append("  %-44s %5d  (fewer than %d speakers: count only)" % (fam[:44], len(g), cfg["min_group_n"]))
        else:
            L.append("  %-44s %5d %5d %5d  %-22s %-22s" % (fam[:44], len(g), (yy == 1).sum(), (yy == 0).sum(), _f(mt.auc(yy, pp)), _f(mt.log_loss_cb(yy, pp))))
    L += ["", "Group reports, core, all speakers (95%% speaker-bootstrap CIs, %d resamples; accent = first language, strings under 50 speakers pooled)" % cfg["group_bootstrap"]]
    L += groups_lines(df, pc, cfg, {"label_name", "age_band", "accent", "f0_band", "snr_band"}, rng)
    L += [""] + sensitivity_lines(paths, cfg, args.version, df, pc, ("nos",))
    L += ["summary: " + json.dumps(summary, sort_keys=True), ""]
    return "\n".join(L)


# ---------- test 6: PTMV (descriptive; aggregates only) ----------
def _agg_line(name, p, less, typ):
    n = len(p)
    if n < 5:
        return "  %-34s n=%d: not reported (fewer than 5)" % (name, n)
    q = np.percentile(p, [25, 50, 75])
    return "  %-34s n=%2d  P(F): mean %.3f, median %.3f, IQR [%.3f, %.3f]; share P(F) >= 0.5: %.2f; share less certain: %.2f; median typicality under the all-speaker density: %.3f" % (
        name, n, p.mean(), q[1], q[0], q[2], np.mean(p >= 0.5), np.mean(less), np.median(typ))


def test6(fz, args):
    """Descriptive only. Aggregates of the model's P(F) for groups of 5 or more; no per-speaker number is built into a string or printed."""
    paths, cfg = fz.paths, fz.cfg
    P = external.load_ptmv(args.ptmv_cues, paths, True)
    df = external.build_frame(P["speakers"], cfg)
    grp = np.array([r["meta"]["group"] for r in P["speakers"]])
    prs = fz.predict(df)
    inputs = {"cues/" + k: v for k, v in external.sha256_files(P["files"]).items()}
    c = P["counts"]
    L = fz.header("M3 test 6: PTMV, descriptive (core and voice-quality package; aggregates only)", inputs)
    L += ["These numbers describe how the model responds to these recordings. They say nothing about the people recorded: the authors ask users to",
          "draw no conclusions about them, there is no F/M ground truth (sex at birth was not asked), and no per-speaker value is produced or printed.",
          "Groups by the committed literal text rule (adapters/ptmv.py identity_group): non-binary versus other. Groups under 5 are not reported.",
          "Talkers scored %d (expected %d; non-binary %d, expected %d); failed %d" % (c["scored"], external.PTMV_EXPECTED[0], c["nonbinary"], external.PTMV_EXPECTED[1], c["speaker_failed"]), ""]
    for model_name, key in (("core", "core"), ("core + voice quality", "vq")):
        if key not in prs:
            continue
        pr = prs[key]
        p, less, typ = pr["p_label"].to_numpy(), pr["less_certain"].to_numpy(), pr["typ_all"].to_numpy()
        L.append(model_name)
        for name, m in (("all", np.ones(len(p), bool)), ("non-binary (literal rule)", grp == "nonbinary"), ("other", grp == "other")):
            L.append(_agg_line(name, p[m], less[m], typ[m]))
        L.append("")
    return "\n".join(L)


# ---------- orchestration ----------
TESTS = {"1": test1, "2": test2, "3": test3, "6": test6}


def _outside_repo(paths, out_dir):
    out, repo = os.path.realpath(out_dir), os.path.realpath(paths.repo)
    return os.path.commonpath([out, repo]) != repo


def run_tests(paths, cfg, args, log=print):
    """Entry of `run.py score-locked`. Raises LockedDataError, ScoreOnceError, OrderError or Test4Refused before any label is read."""
    if not args.locked:
        raise data.LockedDataError("score-locked needs --locked")
    tests = parse_tests(args.tests)
    data.check_locked_allowed(paths, True)  # full G2 check first: nothing else is touched without it
    check_once_and_order(paths, tests)
    if "6" in tests:
        if not args.ptmv_out:
            raise ValueError("test 6 needs --ptmv-out: a folder outside the checkout (the PTMV report is never written into the repository)")
        if not _outside_repo(paths, args.ptmv_out):
            raise ValueError("--ptmv-out must be outside the checkout")
        if os.path.exists(os.path.join(args.ptmv_out, "test6_ptmv.txt")):
            raise ScoreOnceError("a PTMV report already exists in --ptmv-out")
    fz = Frozen(paths, cfg)
    for t in tests:
        text = TESTS[t](fz, args)
        if t == "6":
            out = os.path.join(args.ptmv_out, "test6_ptmv.txt")
            os.makedirs(args.ptmv_out, exist_ok=True)
            write_once(out, text)
            marker = json.dumps({"test": 6, "frozen_sha256": fz.sha, "report_written_outside_checkout": True}, sort_keys=True) + "\n"
            write_once(report_path(paths, "6"), marker)
            log("test 6: report written to %s (not printed; aggregates only)" % out)
        else:
            write_once(report_path(paths, t), text)
            log(text)
            log("test %s: report written to %s" % (t, report_path(paths, t)))
    return 0
