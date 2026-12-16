"""Feature building (bench/PREREGISTRATION_M3_DRAFT.md section 2; docs/plan.md 99-111, 374-392).

Cue columns (plan 102): f0_med, f0_p90, f0_sd (speech-gated hum-cleaned f0g_* cues, semitones re 100 Hz), ln_s (resonance, ln of
`scale`), f2n (f2_norm_median), ln_speak (ln of s_peak_hz_median), vdisp (vowel_dispersion).
`v_ln_s` is the measurement variance of ln_s from scale_ci95 (plan 387: inverse-variance weighting as a measurement-error term).
Missing cues are NaN and are marginalised by the model.
"""
import math

import numpy as np
import pandas as pd

Z95 = 1.959963984540054
S_CUES = ("s_peak_hz_median", "s_cog_hz_median", "s_peak_edge_frac")  # the /s/ cues a band-limit blank removes


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return v if math.isfinite(v) else float("nan")


def _ln(x):
    v = _num(x)
    return math.log(v) if v > 0 else float("nan")


def measurement_var_ln_s(scale, ci):
    """Variance of ln s from the 95% interval of s: ((ln hi - ln lo) / (2 * 1.96))^2. NaN if unusable."""
    try:
        lo, hi = float(ci[0]), float(ci[1])
    except (TypeError, ValueError, IndexError):
        return float("nan")
    if not (lo > 0 and hi > 0 and hi >= lo):
        return float("nan")
    return ((math.log(hi) - math.log(lo)) / (2 * Z95)) ** 2


def age_band(corpus, age):
    """Decade name (Common Voice vocabulary). VCTK ages are numbers; LibriSpeech has none."""
    names = ["teens", "twenties", "thirties", "fourties", "fifties", "sixties", "seventies", "eighties", "nineties"]
    a = str(age or "").strip()
    if not a:
        return "unknown"
    if a.isdigit():
        i = max(1, min(9, int(a) // 10)) - 1
        return names[i]
    return a


def accent_group(corpus, row):
    m = row["meta"]
    a = m.get("accents", m.get("accent", ""))
    a = str(a or "").split("|")[0].strip()
    return a.lower() if a else "unknown"


def band(x, edges, labels):
    if not math.isfinite(x):
        return "missing"
    for e, lab in zip(edges, labels):
        if x < e:
            return lab
    return labels[-1]


def build_features(rows, cfg):
    """DataFrame, one line per speaker: ids, label (1 = F), cues, v_ln_s and group columns (no cue payload beyond that)."""
    min_frames = cfg["min_uncensored_voiced_s"] / cfg["f0_frame_hop_s"]
    f0b = cfg["f0_bands_hz"]
    snrb = cfg["snr_bands_db"]
    out = []
    for r in rows:
        c = r["cues"]
        w = (r.get("dsp") or {}).get("weight") or {}
        blank = r.get("_blanks", set())
        # F0: under 2 s of uncensored voicing gives no F0 cue (draft section 1)
        f0_ok = _num(c.get("f0g_uncensored_frames")) >= min_frames
        f0 = (lambda k: _num(c.get(k)) if f0_ok else float("nan"))
        s_ok = not (blank & set(S_CUES))
        sp = _num(c.get("s_peak_hz_median"))
        scale = _num(c.get("scale"))
        ln_s = math.log(scale) if scale > 0 else float("nan")
        v = measurement_var_ln_s(scale, c.get("scale_ci95")) if math.isfinite(ln_s) else float("nan")
        f0hz = f0("f0g_median_hz")
        snr = _num(r.get("quality", {}).get("snr_db"))
        out.append(
            dict(
                corpus=r["corpus"],
                speaker=str(r["speaker"]),
                fold=r["_fold"],
                label=1 if r["meta"]["sex"] == "F" else 0,
                f0_med=f0("f0g_median_st_re100"),
                f0_p90=f0("f0g_p90_st_re100"),
                f0_sd=f0("f0g_sd_st"),
                ln_s=ln_s,
                f2n=_num(c.get("f2_norm_median")),
                ln_speak=math.log(sp) if (s_ok and sp > 0) else float("nan"),
                vdisp=_num(c.get("vowel_dispersion")),
                vhull=_num(c.get("vowel_hull_area")),
                ln_hull=_ln(c.get("vowel_hull_area")),
                # voice-quality ablation cues (dsp.weight payload; Iseli-Alwan corrected H1*-H2* in dB; Praat-style CPPS over vowel frames in dB)
                h1h2=_num(w.get("h1h2_star_db")),
                cpps=_num(w.get("cpps_praat_vowels_db")),
                ltp_sum=_num(r.get("libritts_p_sum")),
                hum_r4=r.get("_hum_r4"),
                v_ln_s=v,
                age_band=age_band(r["corpus"], r["meta"].get("age")),
                accent=accent_group(r["corpus"], r),
                f0_band=band(f0hz, f0b, ["<%g Hz" % f0b[0], "%g-%g Hz" % tuple(f0b), ">=%g Hz" % f0b[1]]),
                snr_band=band(snr, snrb, ["<%g dB" % snrb[0], "%g-%g dB" % tuple(snrb), ">=%g dB" % snrb[1]]),
                hum_frac=_num(c.get("f0g_hum_frac")),
            )
        )
    df = pd.DataFrame(out)
    df["label_name"] = np.where(df["label"] == 1, "F", "M")
    # measurement variance of an unusable CI: the speaker keeps its ln s with the median variance of its corpus (decision D5)
    for corp, g in df.groupby("corpus"):
        med = g["v_ln_s"].median()
        m = (df["corpus"] == corp) & df["v_ln_s"].isna() & df["ln_s"].notna()
        df.loc[m, "v_ln_s"] = med if math.isfinite(med) else 0.0
    return df


AGE_STRATA = ("teens", "twenties", "thirties", "fourties", "fifties", "sixty_plus")


def age_stratum(band):
    """Age stratum of a decade name: sixties and older pooled; None when the age is unknown."""
    if band in AGE_STRATA[:5]:
        return band
    if band in ("sixties", "seventies", "eighties", "nineties"):
        return "sixty_plus"
    return None


def age_weights(df, min_cell=20):
    """Age post-stratification weights (sensitivity fit, draft section 9). Within each corpus x label cell that has a usable age spread
    (at least 3 strata with `min_cell` or more speakers), every such stratum gets the same total weight (the cell's weight in those strata
    is kept: weight = mean stratum size / stratum size). Speakers of smaller strata, with unknown age, and every speaker of a cell
    without an age spread (LibriSpeech: no age; VCTK: one decade holds most speakers) keep weight 1. Returns (weights, info) where
    info lists per corpus the strata used and the Kish effective sample size of the whole frame."""
    w = np.ones(len(df))
    strat = df["age_band"].map(age_stratum)
    used = {}
    for (corp, lab), cell in df.groupby(["corpus", "label"]):
        s = strat.loc[cell.index]
        counts = s.dropna().value_counts()
        keep = [b for b in counts.index if counts[b] >= min_cell]
        if len(keep) < 3:
            continue
        target = counts[keep].mean()
        for b in keep:
            w[df.index.get_indexer(s.index[s == b])] = target / counts[b]
        used.setdefault(corp, {})["F" if lab == 1 else "M"] = sorted(keep)
    return w, dict(strata=used, kish_n=float(w.sum() ** 2 / (w ** 2).sum()), n_weighted=int((w != 1).sum()))
