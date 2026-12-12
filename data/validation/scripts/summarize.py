#!/usr/bin/env python3
"""Print the headline numbers of data/validation/results/{tables,audio,mfa}.json (the numbers quoted in README.md)."""

import json, os, sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../results")
t, a, m = (
    json.load(open(os.path.join(R, f)))
    for f in ("tables.json", "audio.json", "mfa.json")
)
for c in ("librispeech", "vctk"):
    T, A = t[c], a[c]
    fb = T["failure_bias"]
    print(f"== {c}")
    print(
        f"failure: {fb['n_failed']}/{fb['n_utterances_dev']} dev utterances ({fb['fail_rate']:.4f}); F {fb['by_label']['F']['rate']:.4f} M {fb['by_label']['M']['rate']:.4f}; F-M {fb['F_minus_M_rate']:.4f} CI {[round(x, 4) for x in fb['F_minus_M_ci95_speaker_bootstrap']]}"
    )
    print(
        "spearman fail-rate vs F0:",
        {
            k: (round(v["rho"], 3), round(v["p"], 2))
            for k, v in fb["spearman_failrate_vs_f0"].items()
        },
    )
    for l in "FM":
        s = T["scale_range"][l]["scale_quantiles"]
        print(
            f"s {l}: p2.5 {s['p2.5']:.3f} p50 {s['p50']:.3f} p97.5 {s['p97.5']:.3f}; median log-CI width {T['scale_range'][l]['log_ci_width_quantiles']['p50']:.3f}; MAD outliers {T['scale_range'][l]['mad_outlier_speakers']}"
        )
    ch = T["channel"]
    print(
        f"channel: SNR p50 {ch['snr_db']['p50']:.1f} dB (p2.5 {ch['snr_db']['p2.5']:.1f}), clip>=1e-3 {ch['clip_frac_utterances_ge']['0.001']} utts, no /s/ {ch['utterances_without_s']:.3f}, robust-graph utts {ch['align_mode_counts'].get('robust', 0)}"
    )
    b = A["band_limit"]
    print(
        f"band limit: {b['band_limited_files']}/{b['files']} sampled files ({b['band_limited_frac']:.4f}), cutoff<7kHz {b['cutoff_below_7000']}, speakers with every sampled file limited {len(b['speakers_all_files_band_limited'])}"
    )
    p = A["pitch"]
    print(
        f"pitch: octave-jump rate speakers>1%: ours {p['octave_jump_rate_ours']['speakers_with_rate_gt_0.01']}, praat {p['octave_jump_rate_praat']['speakers_with_rate_gt_0.01']}; low-F0 (<=75 Hz) frames mean ours {p['low_f0_rate_ours']['mean']:.3f}; speakers>1% {p['low_f0_rate_ours']['speakers_with_rate_gt_0.01']}/{p['low_f0_rate_ours']['n']}"
    )
    g = p["frame_agreement_ours_vs_praat"]
    print(
        f"pitch vs Praat: gross {g['gross_pitch_error']:.4f} octave {g['octave_error']:.4f}; speaker median corr {p['speaker_median_corr_ours_praat']:.3f}, p90 corr {p['speaker_p90_st_corr_ours_praat']:.3f}"
    )
    f = A["formants_second_method"]
    print(
        f"formants vs Praat Burg: |ln diff| median F1 {f['abs_ln_diff_median']['F1']:.3f} F2 {f['abs_ln_diff_median']['F2']:.3f}; speaker f2n corr {f['speaker_f2_norm_median']['corr']:.3f} rmse {f['speaker_f2_norm_median']['rmse_ln']:.3f}"
    )
    v = A["vowel_label_check"]
    bv = v["by_vowel"]
    ng = sum(x["gross"] * x["n"] for k, x in bv.items() if k != "AH") / sum(
        x["n"] for k, x in bv.items() if k != "AH"
    )
    print(
        f"vowel label: mismatch {v['mismatch_rate']:.3f} gross {v['gross_mismatch_rate']:.3f} (without AH {ng:.3f}); speakers excess {v['speakers_with_excess_gross_mismatch']['count']}/{v['speakers']}"
    )
    sh = A["split_half"]["all"]
    print(
        "split-half (Spearman-Brown, all):",
        {k: round(x["spearman_brown"], 3) for k, x in sh.items()},
    )
    l = T["labels"]
    if "libritts_p_in_dev" in l:
        print(
            "libritts-p dev:",
            {
                k: (round(x, 4) if isinstance(x, float) else x)
                for k, x in l["libritts_p_in_dev"].items()
            },
        )
    fl = l["cue_based_flip"]
    print(
        f"flip rate from cues {fl['flip_rate']:.4f} CI {[round(x, 4) for x in fl['ci95_bootstrap']]}, speakers with label posterior<0.05: {fl['speakers_label_posterior_below_0.05']}/{fl['n']}"
    )
e = a["embeddings"]
print("== embeddings")
print(
    f"speakers {e['speakers']}, utterance embeddings {e['utterance_embeddings']}; genuine median {e['genuine_half_scores']['p50']:.3f}, impostor mean {e['impostor_scores']['mean']:.3f}; thresholds bayes {e['threshold_bayes_equal_priors']:.3f} fwer {e['threshold_one_false_pair_expected']:.3f}"
)
for n in ("bayes", "fwer"):
    d = e[f"duplicate_pairs_{n}"]
    print(
        f"duplicate pairs ({n}, >= {d['threshold']:.3f}): {d['count']}, straddling dev/test {d['straddling_dev_test']}, dev folds {d['straddling_dev_folds']}, cross-corpus {d['cross_corpus']}"
    )
d = e["duplicate_pairs_bayes"]
for lo in (0.9, 0.85, 0.8):
    ps = [x for x in d["pairs"] if x["cos"] >= lo]
    print(
        f"  bayes pairs cos>={lo}: {len(ps)}, dev/test straddling {sum(x['straddles_dev_test'] for x in ps)}, dev folds straddling {sum(x['straddles_dev_folds'] for x in ps)}"
    )
u = e["utterance_vs_loo_centroid"]
print(
    f"wrong/multiple speaker: threshold {u['threshold']:.3f}, miss {u['genuine_miss_rate_at_threshold']:.4f}, flagged {u['speakers_flagged']}/{u['speakers_tested']}, dev {sum(x['fold'] != 'test' for x in u['flagged'])}"
)
print(
    "== MFA",
    {
        c: (
            round(x["midpoint_ours_inside_mfa"]["value"], 3),
            round(x["start_within_20ms"], 3),
            x["utterances"],
        )
        for c, x in m.items()
    },
)
