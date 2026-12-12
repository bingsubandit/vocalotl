#!/usr/bin/env python3
"""Merge the shard outputs of validate-audio.yml into the audio-based results of the M2 data validation.
Usage: audio_merge.py ART_DIR OUT.json [--corpora librispeech vctk]
ART_DIR/<anything>/ holds the shard output folders (utt_stats.jsonl, tokens.tsv.gz, emb.npz, half.jsonl); a shard belongs to the corpus named by its
`corpus` fields. Dev folds only for every cue-bearing number; embeddings of all speakers (label-free) for the split-integrity checks."""

import argparse, collections, glob, gzip, json, math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio_lib as L
import vcommon as V

SEED = V.SEED


def q(x, ps=(2.5, 25, 50, 75, 97.5)):
    x = np.asarray([v for v in x if v is not None and np.isfinite(v)], float)
    return (
        {f"p{p:g}": float(np.percentile(x, p)) for p in ps} | {"n": int(len(x))}
        if len(x)
        else {}
    )


def binom_upper(n, p, level=0.999):
    from scipy.stats import binom

    return int(binom.ppf(level, n, p))


def load_shards(art, corpus):
    utt, toks, half, emb = [], [], [], []
    for d in sorted(glob.glob(os.path.join(art, f"val-{corpus}-*"))):
        f = os.path.join(d, "utt_stats.jsonl")
        if os.path.exists(f):
            r = [json.loads(l) for l in open(f)]
            utt += [x for x in r if x["corpus"] == corpus]
        t = os.path.join(d, "tokens.tsv.gz")
        h = os.path.join(d, "half.jsonl")
        if os.path.exists(h):
            half += [
                json.loads(l)
                for l in open(h)
                if l.strip() and f'"corpus":"{corpus}"' in l
            ]
        if os.path.exists(t):
            with gzip.open(t, "rt") as fh:
                for l in fh:
                    toks.append(l.rstrip("\n").split("\t"))
        e = os.path.join(d, "emb.npz")
        if os.path.exists(e):
            z = np.load(e)
            keep = [
                i
                for i, k in enumerate(z["keys"])
                if (corpus, k.split("\t")[0]) in V_SPLITS
            ]
            emb.append((z["E"][keep], [tuple(z["keys"][i].split("\t")) for i in keep]))
    return utt, toks, half, emb


def pitch_checks(utt, splits, corpus):
    out = {}
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in utt:
        o = r.get("f0_ours")
        if o:
            per[r["speaker"]]["oj_o"].append(o["octave_jump"])
            per[r["speaker"]]["lo_o"].append(o["low_f0"])
        p = r.get("f0_praat")
        if p:
            per[r["speaker"]]["oj_p"].append(p["octave_jump"])
            per[r["speaker"]]["lo_p"].append(p["low_f0"])
            per[r["speaker"]]["med_o"].append(o["median_hz"])
            per[r["speaker"]]["med_p"].append(p["median_hz"])
            per[r["speaker"]]["p90_o"].append(o["p90_st"])
            per[r["speaker"]]["p90_p"].append(p["p90_st"])
    mean = lambda v: float(np.mean([x for x in v if x is not None])) if any(
        x is not None for x in v
    ) else None
    spk = {s: {k: mean(v) for k, v in d.items()} for s, d in per.items()}
    for key, name in (
        ("oj_o", "octave_jump_rate_ours"),
        ("oj_p", "octave_jump_rate_praat"),
        ("lo_o", "low_f0_rate_ours"),
        ("lo_p", "low_f0_rate_praat"),
    ):
        v = [d[key] for d in spk.values() if d.get(key) is not None]
        out[name] = q(v, (50, 90, 97.5, 99)) | {
            "speakers_with_rate_gt_0.01": int(sum(x > 0.01 for x in v)),
            "mean": float(np.mean(v)) if v else None,
        }
    ag = [r["f0_agree"] for r in utt if r.get("f0_agree")]
    if ag:
        w = np.array([a["n_both"] for a in ag], float)
        out["frame_agreement_ours_vs_praat"] = {
            "utterances": len(ag),
            "gross_pitch_error": float(
                np.average([a["gross_error"] for a in ag], weights=w)
            ),
            "octave_error": float(
                np.average([a["octave_error"] for a in ag], weights=w)
            ),
            "median_abs_cents_utt_median": float(
                np.median(
                    [
                        a["median_abs_cents"]
                        for a in ag
                        if a["median_abs_cents"] is not None
                    ]
                )
            ),
        }
    # speaker-level F0 median and p90 (the cues): difference in semitones, ours minus Praat, by label
    for cue, ko, kp in (("median", "med_o", "med_p"), ("p90_st", "p90_o", "p90_p")):
        by = {"F": [], "M": []}
        for s, d in spk.items():
            if d.get(ko) is None or d.get(kp) is None:
                continue
            dv = float(L.st(d[ko]) - L.st(d[kp])) if cue == "median" else d[ko] - d[kp]
            by[splits[(corpus, s)]["label"]].append(dv)
        out[f"speaker_{cue}_diff_st_ours_minus_praat"] = {
            l: q(v) | {"mean": float(np.mean(v)) if v else None} for l, v in by.items()
        }
        both = [
            (d[ko], d[kp])
            for d in spk.values()
            if d.get(ko) is not None and d.get(kp) is not None
        ]
        if len(both) > 5:
            out[f"speaker_{cue}_corr_ours_praat"] = float(
                np.corrcoef(np.array(both).T)[0, 1]
            )
    out["speaker_rates"] = {
        s: {k: d.get(k) for k in ("oj_o", "lo_o", "oj_p", "lo_p")}
        for s, d in sorted(spk.items())
    }
    return out


def formant_checks(utt):
    rows = []
    for r in utt:
        for t in r.get("formants", []):
            if None not in t[1:7]:
                rows.append((r["speaker"],) + tuple(t))
    if not rows:
        return {}
    lab = np.array([r[1] for r in rows])
    f1o, f2o, f1p, f2p, d1, d2 = (
        np.array([r[i] for r in rows], float) for i in range(2, 8)
    )
    l1, l2 = np.log(f1p / f1o), np.log(f2p / f2o)
    out = {"tokens": len(rows), "ln_ratio_praat_over_ours": {"F1": q(l1), "F2": q(l2)}}
    out["abs_ln_diff_median"] = {
        "F1": float(np.median(np.abs(l1))),
        "F2": float(np.median(np.abs(l2))),
    }
    out["share_within_10pct"] = {
        "F1": float(np.mean(np.abs(l1) < math.log(1.1))),
        "F2": float(np.mean(np.abs(l2) < math.log(1.1))),
    }
    per = collections.defaultdict(list)
    for i, r in enumerate(rows):
        per[r[0]].append(i)
    so, sp, bias = [], [], []
    for s, ix in per.items():
        if len(ix) >= 10:
            so.append(np.median(d2[ix]))
            sp.append(np.median(d2[ix] + l2[ix]))
    if len(so) > 5:
        so, sp = np.array(so), np.array(sp)
        out["speaker_f2_norm_median"] = {
            "speakers": len(so),
            "corr": float(np.corrcoef(so, sp)[0, 1]),
            "rmse_ln": float(np.sqrt(np.mean((so - sp) ** 2))),
            "mean_diff_ln_praat_minus_ours": float(np.mean(sp - so)),
        }
    out["by_vowel_abs_ln_diff_F2"] = {
        v: float(np.median(np.abs(l2[lab == v])))
        for v in sorted(set(lab))
        if (lab == v).sum() >= 30
    }
    return out


def token_mismatch(toks, spk_tab, splits, corpus):
    if not toks:
        return {}
    s_of = {
        s: r["cues"]["scale"]
        for s, r in spk_tab.items()
        if r["status"] == "ok" and r["cues"]["scale"]
    }
    rows = [
        t
        for t in toks
        if t[0] in s_of
        and V_SPLITS.get((corpus, t[0]))
        and V_SPLITS[(corpus, t[0])]["fold"] != "test"
    ]
    spk = np.array([t[0] for t in rows])
    labels = np.array([t[3] for t in rows])
    ls = np.log(np.array([s_of[s] for s in spk]))
    Z = np.c_[
        np.log(np.array([float(t[5]) for t in rows])) - ls,
        np.log(np.array([float(t[6]) for t in rows])) - ls,
    ]
    ok = np.isfinite(Z).all(1)
    spk, labels, Z = spk[ok], labels[ok], Z[ok]
    folds = np.array([str(V_SPLITS[(corpus, s)]["fold"]) for s in spk])
    mism, gross, pred = L.classify_tokens(Z, labels, folds)
    out = {
        "tokens": int(len(Z)),
        "mismatch_rate": float(mism.mean()),
        "gross_mismatch_rate": float(gross.mean()),
        "by_vowel": {
            v: {
                "n": int((labels == v).sum()),
                "mismatch": float(mism[labels == v].mean()),
                "gross": float(gross[labels == v].mean()),
            }
            for v in sorted(set(labels))
        },
    }
    # per speaker: binomial upper bound under the corpus rate (99.9%): the speakers whose rate is not explained by token sampling
    byspk = collections.defaultdict(lambda: [0, 0, 0])
    for s, m, g in zip(spk, mism, gross):
        byspk[s][0] += int(m)
        byspk[s][1] += int(g)
        byspk[s][2] += 1
    flagged = [
        s
        for s, (m, g, n) in byspk.items()
        if n >= 30 and g > binom_upper(n, max(out["gross_mismatch_rate"], 1e-4))
    ]
    out["speakers"] = len(byspk)
    out["speaker_mismatch_rate"] = q(
        [m / n for m, g, n in byspk.values()], (50, 90, 97.5, 99)
    )
    out["speakers_with_excess_gross_mismatch"] = {
        "count": len(flagged),
        "ids": sorted(flagged),
        "rule": "tokens >= 30 and gross mismatches above the binomial 99.9% quantile at the corpus gross rate",
    }
    return out


def band_checks(utt):
    out = {"files": len(utt)}
    cuts = [r["band"]["cutoff_hz"] for r in utt if r["band"]["band_limited"]]
    out["band_limited_files"] = len(cuts)
    out["band_limited_frac"] = len(cuts) / max(len(utt), 1)
    out["cutoff_hz_quantiles"] = q(cuts)
    out["cutoff_below_7000"] = int(sum(c < 7000 for c in cuts))
    out["by_native_rate"] = {
        str(rt): {
            "files": sum(r["native_rate"] == rt for r in utt),
            "band_limited": sum(
                r["native_rate"] == rt and r["band"]["band_limited"] for r in utt
            ),
        }
        for rt in sorted({r["native_rate"] for r in utt})
    }
    per = collections.defaultdict(lambda: [0, 0])
    for r in utt:
        per[r["speaker"]][1] += 1
        per[r["speaker"]][0] += int(r["band"]["band_limited"])
    out["speakers_all_files_band_limited"] = sorted(
        s for s, (a, n) in per.items() if n >= 3 and a == n
    )
    out["speakers_some_files_band_limited"] = int(
        sum(0 < a < n for a, n in per.values())
    )
    return out


def reliability(half):
    A, B = {}, {}
    for r in half:
        if r.get("status") != "ok":
            continue
        s = r["speaker"]
        (A if s.endswith("~A") else B)[s[:-2]] = r
    common = sorted(set(A) & set(B))
    out = {"speakers": len(common)}
    if len(common) < 5:
        return out
    cues = [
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
    lab = {
        s: V_SPLITS[(A[s]["corpus"], s)]["label"]
        for s in common
        if (A[s]["corpus"], s) in V_SPLITS
    }
    for scope in ("all", "F", "M"):
        sel = [s for s in common if scope == "all" or lab.get(s) == scope]
        out[scope] = {
            c: L.split_half(
                [
                    A[s]["cues"].get(c) if A[s]["cues"].get(c) is not None else np.nan
                    for s in sel
                ],
                [
                    B[s]["cues"].get(c) if B[s]["cues"].get(c) is not None else np.nan
                    for s in sel
                ],
            )
            for c in cues
        }
    # per-vowel normalised F2
    vs = sorted({v for s in common for v in A[s]["cues"]["f2_norm_by_vowel"]})
    out["f2_norm_by_vowel_all"] = {
        v: L.split_half(
            [
                A[s]["cues"]["f2_norm_by_vowel"].get(v, {}).get("median", np.nan)
                for s in common
            ],
            [
                B[s]["cues"]["f2_norm_by_vowel"].get(v, {}).get("median", np.nan)
                for s in common
            ],
        )
        for v in vs
    }
    return out


def embedding_checks(emb_by_corpus):
    """Speaker-embedding checks over ALL speakers (label-free; ids and embeddings only)."""
    keys, E = [], []
    for corpus, parts in emb_by_corpus.items():
        for e, k in parts:
            E.append(e)
            keys += [(corpus,) + kk for kk in k]
    if not E:
        return {}
    E = L.unit(np.concatenate(E))
    corp = np.array([k[0] for k in keys])
    spk = np.array([k[1] for k in keys])
    fold = np.array([k[3] for k in keys])
    ids = sorted({(c, s) for c, s in zip(corp, spk)})
    idx = {i: [] for i in ids}
    for j, (c, s) in enumerate(zip(corp, spk)):
        idx[(c, s)].append(j)
    out = {"utterance_embeddings": int(len(E)), "speakers": len(ids)}
    # --- genuine / impostor scores on halves (hash-split utterances) --------------------------------------------------------------------
    cA, cB, keep = [], [], []
    for i in ids:
        js = sorted(idx[i], key=lambda j: V.hkey("embhalf", keys[j][2]))
        if len(js) >= 4:
            cA.append(L.unit(E[js[0::2]].mean(0)))
            cB.append(L.unit(E[js[1::2]].mean(0)))
            keep.append(i)
    cA, cB = np.array(cA), np.array(cB)
    S = cA @ cB.T
    gen = np.diag(S).copy()
    iu = ~np.eye(len(S), dtype=bool)
    imp = S[iu]
    t_bayes = L.genuine_impostor_threshold(gen, imp)
    # family-wise threshold: expected number of impostor pairs at or above it among all speaker pairs = 1 (Gaussian tail of the impostor scores)
    from scipy.stats import norm

    n_pairs = len(ids) * (len(ids) - 1) / 2
    t_fwer = float(np.mean(imp) + np.std(imp) * norm.isf(1.0 / n_pairs))
    out["genuine_half_scores"] = q(gen)
    out["impostor_scores"] = q(imp, (50, 97.5, 99.9)) | {
        "mean": float(imp.mean()),
        "sd": float(imp.std()),
    }
    out["threshold_bayes_equal_priors"] = t_bayes
    out["threshold_one_false_pair_expected"] = t_fwer
    out["speaker_pairs_total"] = int(n_pairs)
    # --- duplicates: speaker centroids over all utterances ----------------------------------------------------------------------------------
    C = L.unit(np.array([E[idx[i]].mean(0) for i in ids]))
    P = C @ C.T
    iu2 = np.triu_indices(len(ids), 1)
    sc = P[iu2]
    for name, t in (("fwer", t_fwer), ("bayes", t_bayes)):
        sel = np.where(sc >= t)[0]
        pairs = []
        for k in sel:
            a, b = iu2[0][k], iu2[1][k]
            fa, fb = V_SPLITS[ids[a]]["fold"], V_SPLITS[ids[b]]["fold"]
            pairs.append(
                {
                    "a": "/".join(ids[a]),
                    "b": "/".join(ids[b]),
                    "cos": float(sc[k]),
                    "folds": [str(fa), str(fb)],
                    "straddles_dev_test": (fa == "test") != (fb == "test"),
                    "straddles_dev_folds": fa != "test" and fb != "test" and fa != fb,
                    "cross_corpus": ids[a][0] != ids[b][0],
                }
            )
        out[f"duplicate_pairs_{name}"] = {
            "threshold": t,
            "count": len(pairs),
            "straddling_dev_test": int(sum(p["straddles_dev_test"] for p in pairs)),
            "straddling_dev_folds": int(sum(p["straddles_dev_folds"] for p in pairs)),
            "cross_corpus": int(sum(p["cross_corpus"] for p in pairs)),
            "pairs": sorted(pairs, key=lambda p: -p["cos"])[:200],
        }
    out["top_pair_cos"] = [float(x) for x in np.sort(sc)[::-1][:10]]
    # --- wrong or multiple speakers per id: each utterance against the leave-one-out centroid of its speaker ----------------------------------
    sc_u, spk_of = [], []
    cent = {i: E[idx[i]].sum(0) for i in ids}
    for i in ids:
        if len(idx[i]) < 5:
            continue
        for j in idx[i]:
            c = L.unit(cent[i] - E[j])
            sc_u.append(float(E[j] @ c))
            spk_of.append(i)
    sc_u = np.array(sc_u)
    # impostor utterance scores: random utterance against centroids of other speakers
    rng = np.random.default_rng(SEED)
    imp_u = []
    for _ in range(100000):
        j = int(rng.integers(len(E)))
        i2 = ids[int(rng.integers(len(ids)))]
        if i2 != (corp[j], spk[j]):
            imp_u.append(float(E[j] @ L.unit(cent[i2])))
    t_u = L.genuine_impostor_threshold(sc_u, imp_u)
    miss = float(np.mean(sc_u < t_u))
    per = collections.defaultdict(lambda: [0, 0])
    for s, v in zip(spk_of, sc_u):
        per[s][1] += 1
        per[s][0] += int(v < t_u)
    flagged = [
        (s, a, n) for s, (a, n) in per.items() if a > binom_upper(n, miss) and a >= 2
    ]
    out["utterance_vs_loo_centroid"] = {
        "genuine": q(sc_u),
        "impostor": q(imp_u),
        "threshold": t_u,
        "genuine_miss_rate_at_threshold": miss,
        "speakers_tested": len(per),
        "speakers_flagged": len(flagged),
        "flagged": [
            {"id": "/".join(s), "fold": str(V_SPLITS[s]["fold"]), "below": a, "n": n}
            for s, a, n in sorted(flagged, key=lambda x: -x[1] / x[2])[:200]
        ],
        "rule": "speaker flagged when utterances below the threshold exceed the binomial 99.9% quantile at the genuine miss rate (and at least 2)",
    }
    return out


V_SPLITS = {}


def main():
    global V_SPLITS
    ap = argparse.ArgumentParser()
    ap.add_argument("art")
    ap.add_argument("out")
    ap.add_argument("--corpora", nargs="+", default=["librispeech", "vctk"])
    a = ap.parse_args()
    V_SPLITS = V.load_splits()
    res, embs = {}, {}
    for corpus in a.corpora:
        utt, toks, half, emb = load_shards(a.art, corpus)
        if not utt:
            print(corpus, "no shard output, skipped", file=sys.stderr)
            continue
        spk_tab = V.speaker_table(corpus)
        dev = [r for r in utt if V_SPLITS[(corpus, r["speaker"])]["fold"] != "test"]
        res[corpus] = {
            "n_dev_utterances_measured": len(dev),
            "band_limit": band_checks(dev),
            "pitch": pitch_checks(dev, V_SPLITS, corpus),
            "formants_second_method": formant_checks(dev),
            "vowel_label_check": token_mismatch(toks, spk_tab, V_SPLITS, corpus),
            "split_half": reliability(half),
        }
        embs[corpus] = emb
        print(corpus, "done", file=sys.stderr)
    res["embeddings"] = embedding_checks(embs)
    json.dump(res, open(a.out, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
