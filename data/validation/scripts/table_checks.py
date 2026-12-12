#!/usr/bin/env python3
"""Table-based checks of the M2 data validation, DEV folds only: failure bias, plausible range of s, channel, corpus shift,
labels, coverage. Usage: table_checks.py UTT_DIR OUT.json [--corpora librispeech vctk]
Reads data/cues/<corpus>.speakers.v1.jsonl and UTT_DIR/<corpus>.utterances.v1.jsonl.gz. A new corpus is added by its name.
Honest evaluation: utterance and speaker records of test-fold speakers are used for COUNTS only (n speakers, n utterances)."""

import argparse, collections, json, math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcommon as V

RNG_SEED = 20261212
N_BOOT = 2000
CUES = [
    "f0_median_st_re100",
    "f0_p90_st_re100",
    "f0_sd_st",
    "f0_voiced_frac",
    "scale",
    "f2_norm_median",
    "s_peak_hz_median",
    "s_cog_hz_median",
    "s_peak_edge_frac",
    "vowel_dispersion",
    "vowel_hull_area",
]


def q(x, ps=(0.5, 2.5, 25, 50, 75, 97.5, 99.5)):
    x = np.asarray([v for v in x if v is not None and np.isfinite(v)], float)
    if not len(x):
        return {}
    return {f"p{p:g}": float(np.percentile(x, p)) for p in ps} | {"n": int(len(x))}


def mad_outliers(x, z=3.5):
    """Iglewicz-Hoaglin modified z-score rule (|M| > 3.5), the standard robust outlier rule."""
    x = np.asarray(x, float)
    m = np.nanmedian(x)
    mad = np.nanmedian(np.abs(x - m))
    return np.abs(0.6745 * (x - m) / mad) > z if mad > 0 else np.zeros(len(x), bool)


def cluster_boot_diff(groups_a, groups_b, stat, n=N_BOOT, seed=RNG_SEED):
    """Speaker-cluster bootstrap CI of stat(a)-stat(b); each group is a (successes, trials) pair of one speaker."""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(groups_a, float), np.asarray(groups_b, float)
    d = []
    for _ in range(n):
        ia, ib = rng.integers(0, len(a), len(a)), rng.integers(0, len(b), len(b))
        d.append(stat(a[ia]) - stat(b[ib]))
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def rate(g):
    return g[:, 0].sum() / max(g[:, 1].sum(), 1)


def load_corpus(corpus, utt_dir, splits, spk):
    """One pass over the utterance table. Dev speakers: every record kept compactly. Test speakers: counts only."""
    dev, n_test_utt = [], collections.Counter()
    for r in V.iter_jsonl(V.utterance_path(corpus, utt_dir)):
        rec = splits.get((corpus, r["speaker"]))
        if rec is None:
            continue
        if not V.is_dev(rec):
            n_test_utt[r["speaker"]] += 1
            continue
        o = {
            "speaker": r["speaker"],
            "ok": r["status"] == "ok",
            "label": rec["label"],
            "fold": rec["fold"],
        }
        if r["status"] != "ok":
            o["reason"] = r.get("reason", "")
        else:
            c, qu = r["cues"], r["quality"]
            o.update(
                {k: c.get(k) for k in CUES},
                ceiling=c.get("scale_ceiling_hz"),
                ci=c.get("scale_ci95"),
                s_n=c.get("s_n_tokens"),
            )
            o.update(
                {
                    k: qu.get(k)
                    for k in (
                        "duration_s",
                        "speech_s",
                        "native_rate",
                        "snr_db",
                        "clip_frac",
                        "peak_abs",
                        "n_vowel_tokens",
                        "n_s_intervals",
                        "phone_conf_mean",
                        "vowel_conf_mean",
                        "garbage_frac",
                        "n_oov",
                        "align_mode",
                    )
                }
            )
        dev.append(o)
    return dev, n_test_utt


def failure_bias(dev, spk):
    by_spk = collections.defaultdict(lambda: [0, 0])  # failed, total
    reasons = collections.Counter()
    for o in dev:
        g = by_spk[o["speaker"]]
        g[1] += 1
        if not o["ok"]:
            g[0] += 1
            reasons[o["reason"]] += 1
    lab = {o["speaker"]: o["label"] for o in dev}
    out = {
        "n_utterances_dev": len(dev),
        "n_failed": sum(g[0] for g in by_spk.values()),
        "reasons": dict(reasons),
    }
    out["fail_rate"] = out["n_failed"] / len(dev)
    grp = {l: np.array([by_spk[s] for s in by_spk if lab[s] == l], float) for l in "FM"}
    out["by_label"] = {
        l: {"rate": float(rate(g)), "speakers": len(g)} for l, g in grp.items()
    }
    if all(len(g) for g in grp.values()):
        out["F_minus_M_rate"] = float(rate(grp["F"]) - rate(grp["M"]))
        out["F_minus_M_ci95_speaker_bootstrap"] = cluster_boot_diff(
            grp["F"], grp["M"], rate
        )
    # failure versus the speaker's pitch (speaker-table F0), within label: Spearman of speaker failure rate on F0
    from scipy.stats import spearmanr

    out["spearman_failrate_vs_f0"] = {}
    for l in "FM":
        ss = [
            s
            for s in by_spk
            if lab[s] == l
            and spk.get(s, {}).get("cues", {}).get("f0_median_st_re100") is not None
        ]
        if len(ss) > 5:
            f0 = [spk[s]["cues"]["f0_median_st_re100"] for s in ss]
            fr = [by_spk[s][0] / by_spk[s][1] for s in ss]
            rho, p = spearmanr(f0, fr)
            out["spearman_failrate_vs_f0"][l] = {
                "rho": float(rho),
                "p": float(p),
                "n": len(ss),
            }
    # failure rate by pitch band (4-semitone bands of the speaker F0, both labels pooled and per label)
    bands = collections.defaultdict(lambda: np.zeros(2))
    for s, g in by_spk.items():
        f = spk.get(s, {}).get("cues", {}).get("f0_median_st_re100")
        if f is not None:
            b = int(math.floor(f / 4)) * 4
            bands[(lab[s], b)] += g
    out["by_f0_band_st"] = {
        f"{l}:{b}..{b + 4}": {"rate": float(v[0] / v[1]), "n_utt": int(v[1])}
        for (l, b), v in sorted(bands.items())
    }
    # utterances that are ok but contribute no usable cue (null scale)
    ok = [o for o in dev if o["ok"]]
    out["ok_with_null_scale"] = sum(o["scale"] is None for o in ok)
    return out


def scale_range(spk_dev):
    out = {}
    for l in "FM":
        s = np.array(
            [
                r["cues"]["scale"]
                for r in spk_dev
                if r["meta"]["sex"] == l and r["cues"]["scale"] is not None
            ],
            float,
        )
        ci = np.array(
            [
                r["cues"]["scale_ci95"]
                for r in spk_dev
                if r["meta"]["sex"] == l and r["cues"]["scale_ci95"]
            ],
            float,
        )
        w = np.log(ci[:, 1] / ci[:, 0])
        ceil = collections.Counter(
            int(r["cues"]["scale_ceiling_hz"])
            for r in spk_dev
            if r["meta"]["sex"] == l and r["cues"]["scale_ceiling_hz"]
        )
        out[l] = {
            "scale_quantiles": q(s),
            "log_ci_width_quantiles": q(w),
            "ceiling_counts": dict(sorted(ceil.items())),
            "mad_outlier_speakers": int(mad_outliers(np.log(s)).sum()),
            "n": len(s),
        }
    return out


def quality_noise(dev, spk):
    """Cue noise versus utterance quality: robust spread (MAD) of ln s_utt - ln s_speaker in bins of each quality covariate, tokens >= 10 only
    (so the token count does not confound). Bins are quantile bins of the covariate (5 bins)."""
    out = {}
    base = {s: r["cues"]["scale"] for s, r in spk.items() if r["cues"]["scale"]}
    rows = [
        o
        for o in dev
        if o["ok"]
        and o["scale"]
        and o["speaker"] in base
        and (o["n_vowel_tokens"] or 0) >= 10
    ]
    dev_sc = np.array([math.log(o["scale"] / base[o["speaker"]]) for o in rows])
    for cov in ("snr_db", "clip_frac", "phone_conf_mean", "garbage_frac"):
        v = np.array([np.nan if o[cov] is None else o[cov] for o in rows], float)
        ok = np.isfinite(v)
        if ok.sum() < 200:
            continue
        edges = np.unique(np.percentile(v[ok], np.linspace(0, 100, 6)))
        rng = np.random.default_rng(RNG_SEED)
        res = []
        for i in range(len(edges) - 1):
            m = ok & (v >= edges[i]) & ((v < edges[i + 1]) | (i == len(edges) - 2))
            x = dev_sc[m]
            if len(x) < 30:
                continue
            mad = lambda y: 1.4826 * np.median(np.abs(y - np.median(y)))
            bs = [mad(x[rng.integers(0, len(x), len(x))]) for _ in range(300)]
            res.append(
                {
                    "lo": float(edges[i]),
                    "hi": float(edges[i + 1]),
                    "n": int(m.sum()),
                    "mad_ln_s": float(mad(x)),
                    "ci95": [
                        float(np.percentile(bs, 2.5)),
                        float(np.percentile(bs, 97.5)),
                    ],
                }
            )
        out[cov] = res
    return out


def channel(dev, spk_dev):
    out = {}
    ok = [o for o in dev if o["ok"]]
    out["native_rate_counts"] = dict(collections.Counter(o["native_rate"] for o in ok))
    out["snr_db"] = q([o["snr_db"] for o in ok])
    out["snr_null_frac"] = float(np.mean([o["snr_db"] is None for o in ok]))
    cf = np.array([o["clip_frac"] or 0 for o in ok], float)
    out["clip_frac_utterances_ge"] = {
        f"{t:g}": int((cf >= t).sum()) for t in (1e-6, 1e-4, 1e-3, 1e-2)
    }
    out["peak_abs_ge_0.999"] = int(sum((o["peak_abs"] or 0) >= 0.999 for o in ok))
    out["utterances_without_s"] = float(
        np.mean([(o["n_s_intervals"] or 0) == 0 for o in ok])
    )
    out["speaker_s_peak_edge_frac"] = {
        l: q([r["cues"]["s_peak_edge_frac"] for r in spk_dev if r["meta"]["sex"] == l])
        for l in "FM"
    }
    out["align_mode_counts"] = dict(collections.Counter(o["align_mode"] for o in ok))
    out["oov_utterances"] = int(sum((o["n_oov"] or 0) > 0 for o in ok))
    return out


def coverage(spk_dev, test_counts, corpus, splits):
    out = {"dev_speakers": len(spk_dev)}
    by = collections.defaultdict(lambda: [0, 0.0])
    for r in spk_dev:
        k = r["meta"]["sex"]
        by[k][0] += 1
        by[k][1] += r["quality"]["duration_s"] / 3600
    out["by_label"] = {
        k: {"speakers": v[0], "hours": round(v[1], 2)} for k, v in by.items()
    }
    fb = collections.defaultdict(lambda: [0, 0.0])
    for r in spk_dev:
        f = r["cues"]["f0_median_st_re100"]
        if f is not None:
            k = f"{r['meta']['sex']}:{int(math.floor(f / 4)) * 4}..{int(math.floor(f / 4)) * 4 + 4}st"
            fb[k][0] += 1
            fb[k][1] += r["quality"]["duration_s"] / 3600
    out["by_label_and_f0_band"] = {
        k: {"speakers": v[0], "hours": round(v[1], 2)} for k, v in sorted(fb.items())
    }
    for key in ("accent", "age", "subset"):
        vals = collections.Counter(
            (r["meta"]["sex"], r["meta"].get(key))
            for r in spk_dev
            if r["meta"].get(key)
        )
        if vals:
            out[f"by_label_and_{key}"] = {
                f"{a}:{b}": n for (a, b), n in sorted(vals.items())
            }
    out["by_fold"] = dict(
        collections.Counter(
            str(splits[(corpus, r["speaker"])]["fold"]) for r in spk_dev
        )
    )
    out["test_fold_counts_only"] = {
        "speakers": len(test_counts["speakers"]),
        "utterances": int(sum(test_counts["utts"].values())),
    }
    return out


def labels(spk_dev, corpus):
    out = {}
    if corpus == "librispeech":
        c = collections.Counter()
        for r in spk_dev:
            m = r["meta"]
            maj = r.get("libritts_p_majority")
            c[
                (
                    "agree"
                    if maj == m["sex"]
                    else maj
                    if maj in ("tie", "none")
                    else "disagree"
                )
            ] += 1
        n_ann = c["agree"] + c["disagree"]
        out["libritts_p_in_dev"] = dict(c) | {
            "annotated_dev_speakers": n_ann,
            "disagree_rate_among_annotated": c["disagree"] / max(n_ann, 1),
            "tie": c["tie"],
        }
        out["note"] = (
            "All 40 disputed speakers (37 disagreements, 3 ties) were put in the dev folds by make_splits.py, so the dev disagreement rate "
            "is inflated against the corpus (1.5% disagree over all annotated speakers, data/cues/README.md)."
        )
    out["cue_based_flip"] = flip_model(spk_dev)
    return out


def flip_model(spk_dev):
    """Noisy-label logistic regression (Lawrence & Schoelkopf 2001, Natarajan et al. 2013): P(y_obs=1|x) = (1-e)*sigma(w.x) + e*(1-sigma(w.x))
    on (F0 median in st, ln s, normalised F2 median), dev speakers; e is the label flip rate that the cues alone support. With
    overlapping classes it is an upper bound of the label noise (cue overlap between true classes is not separable from flips).
    CI by bootstrap over speakers (100 resamples)."""
    from scipy.optimize import minimize

    X, y = [], []
    for r in spk_dev:
        c = r["cues"]
        if (
            c["f0_median_st_re100"] is None
            or not c["scale"]
            or c["f2_norm_median"] is None
        ):
            continue
        X.append([c["f0_median_st_re100"], math.log(c["scale"]), c["f2_norm_median"]])
        y.append(1.0 if r["meta"]["sex"] == "F" else 0.0)
    X, y = np.array(X), np.array(y)
    mu, sd = X.mean(0), X.std(0)
    X = (X - mu) / sd
    X1 = np.c_[np.ones(len(X)), X]

    def nll(p, X1, y):
        w, e = p[:-1], 1 / (1 + math.exp(-p[-1]))
        s = 1 / (1 + np.exp(-X1 @ w))
        pr = np.clip((1 - e) * s + e * (1 - s), 1e-12, 1 - 1e-12)
        return -np.sum(y * np.log(pr) + (1 - y) * np.log(1 - pr)) + 0.5e-3 * np.sum(
            w[1:] ** 2
        )

    def fit(X1, y):
        r = minimize(
            nll, np.r_[np.zeros(X1.shape[1]), -4.0], args=(X1, y), method="L-BFGS-B"
        )
        return 1 / (1 + math.exp(-r.x[-1])), r.x[:-1]

    e, w = fit(X1, y)
    rng = np.random.default_rng(RNG_SEED)
    bs = []
    for _ in range(100):
        i = rng.integers(0, len(y), len(y))
        bs.append(fit(X1[i], y[i])[0])
    # speakers whose cues put the observed label at posterior < 5% under the noise-free part of the fit
    s = 1 / (1 + np.exp(-X1 @ w))
    p_obs = np.where(y == 1, s, 1 - s)
    return {
        "flip_rate": float(e),
        "ci95_bootstrap": [
            float(np.percentile(bs, 2.5)),
            float(np.percentile(bs, 97.5)),
        ],
        "n": int(len(y)),
        "speakers_label_posterior_below_0.05": int((p_obs < 0.05).sum()),
    }


def corpus_shift(per_corpus_spk):
    """Within label, per cue: shift between each pair of corpora in pooled-SD units (Hodges-Lehmann median of pairwise differences / pooled MAD-SD
    of the two groups), speaker bootstrap 95% CI. Dev speakers only."""
    names = sorted(per_corpus_spk)
    out = {}
    rng = np.random.default_rng(RNG_SEED)
    for a_i in range(len(names)):
        for b_i in range(a_i + 1, len(names)):
            A, B = names[a_i], names[b_i]
            for l in "FM":
                for cue in CUES:
                    xa = np.array(
                        [
                            r["cues"][cue]
                            for r in per_corpus_spk[A]
                            if r["meta"]["sex"] == l and r["cues"].get(cue) is not None
                        ],
                        float,
                    )
                    xb = np.array(
                        [
                            r["cues"][cue]
                            for r in per_corpus_spk[B]
                            if r["meta"]["sex"] == l and r["cues"].get(cue) is not None
                        ],
                        float,
                    )
                    if len(xa) < 10 or len(xb) < 10:
                        continue

                    def hl(a, b):
                        sa, sb = (
                            a[rng.integers(0, len(a), min(len(a), 400))],
                            b[rng.integers(0, len(b), min(len(b), 400))],
                        )
                        return np.median(sa[:, None] - sb[None, :])

                    def sd(x):
                        return 1.4826 * np.median(np.abs(x - np.median(x)))

                    pooled = math.sqrt((sd(xa) ** 2 + sd(xb) ** 2) / 2)
                    d = []
                    for _ in range(300):
                        a, b = (
                            xa[rng.integers(0, len(xa), len(xa))],
                            xb[rng.integers(0, len(xb), len(xb))],
                        )
                        d.append(np.median(a) - np.median(b))
                    out[f"{A}-{B}|{l}|{cue}"] = {
                        "median_diff": float(np.median(xa) - np.median(xb)),
                        "pooled_sd": pooled,
                        "std_shift": float((np.median(xa) - np.median(xb)) / pooled),
                        "ci95_std_shift": [
                            float(np.percentile(d, 2.5) / pooled),
                            float(np.percentile(d, 97.5) / pooled),
                        ],
                        "n": [len(xa), len(xb)],
                    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("utt_dir")
    ap.add_argument("out")
    ap.add_argument("--corpora", nargs="+", default=["librispeech", "vctk"])
    a = ap.parse_args()
    splits = V.load_splits()
    res, per_spk = {}, {}
    for corpus in a.corpora:
        spk = V.speaker_table(corpus)
        devset = V.dev_speakers(corpus, splits)
        spk_dev = [r for s, r in spk.items() if s in devset and r["status"] == "ok"]
        test_sp = {s for (c, s), r in splits.items() if c == corpus and not V.is_dev(r)}
        dev, n_test_utt = load_corpus(corpus, a.utt_dir, splits, spk)
        per_spk[corpus] = spk_dev
        spk_ok_dev = {
            s: r for s, r in spk.items() if s in devset and r["status"] == "ok"
        }
        res[corpus] = {
            "failure_bias": failure_bias(dev, spk_ok_dev),
            "scale_range": scale_range(spk_dev),
            "quality_noise": quality_noise(dev, spk_ok_dev),
            "channel": channel(dev, spk_dev),
            "labels": labels(spk_dev, corpus),
            "coverage": coverage(
                spk_dev, {"speakers": test_sp, "utts": n_test_utt}, corpus, splits
            ),
        }
        print(corpus, "done", file=sys.stderr)
    res["corpus_shift"] = corpus_shift(per_spk)
    json.dump(res, open(a.out, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
