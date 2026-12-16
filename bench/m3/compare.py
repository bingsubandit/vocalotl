"""Paired speaker-bootstrap comparison of two models on the same speakers (draft section 8; challenger minus core).

`paired_bootstrap` resamples speakers (with replacement, all speakers together), recomputes on each resample the class-balanced log loss,
the 10-bin ECE and the class-balanced log loss of every group (draft section 5 groups), and returns the estimates and 95% percentile CIs of
the differences b - a. `ship_rule` applies section 8: ships only if the CI of the overall delta log loss lies below 0, the upper bound of
delta ECE is at most 0.01, and no group's delta log loss CI lies above 0. Aggregates only; no per-speaker output.
"""
import numpy as np

from . import metrics as mt

GROUP_COLS = [("label_name", "label"), ("corpus", "corpus"), ("age_band", "age band"), ("accent", "accent"), ("f0_band", "F0 band"), ("snr_band", "SNR band")]
ACCENT_MIN = 50
ECE_MARGIN = 0.01


def group_masks(df, min_n=5, accent_min=ACCENT_MIN):
    """[(title, group name, boolean mask)] for the groups with at least min_n speakers; accents under accent_min are pooled as 'other'."""
    out = []
    for col, title in GROUP_COLS:
        v = df[col]
        if col == "accent":
            v = v.where(v.map(v.value_counts()) >= accent_min, "other (<%d)" % accent_min)
        for g, sub in df.groupby(v):
            if len(sub) >= min_n:
                out.append((title, str(g), (v == g).to_numpy()))
    return out


def _counts(n, B, rng):
    C = np.zeros((B, n), dtype=np.float32)
    for b in range(B):
        C[b] = np.bincount(rng.integers(0, n, n), minlength=n)
    return C


def _loss(y, p):
    p = np.clip(np.asarray(p, float), mt.EPS, 1 - mt.EPS)
    return -np.where(y == 1, np.log(p), np.log(1 - p))


def _cb(C, y, loss, mask):
    """Class-balanced mean loss of every resample (B,) over the speakers in mask."""
    parts = []
    for k in (0, 1):
        m = ((y == k) & mask).astype(np.float32)
        if m.sum() == 0:
            continue
        den = C @ m
        num = C @ (loss * m).astype(np.float32)
        with np.errstate(invalid="ignore", divide="ignore"):
            parts.append(np.where(den > 0, num / den, np.nan))
    return np.nanmean(np.stack(parts), axis=0) if len(parts) > 1 else parts[0]


def _ece(C, y, p, bins=10):
    b = np.minimum((np.asarray(p) * bins).astype(int), bins - 1)
    H = np.zeros((len(p), bins), dtype=np.float32)
    H[np.arange(len(p)), b] = 1
    cnt_total = C.sum(1)
    sp = C @ (H * np.asarray(p)[:, None]).astype(np.float32)
    sy = C @ (H * np.asarray(y)[:, None]).astype(np.float32)
    return np.abs(sp - sy).sum(1) / cnt_total


def _ci(x):
    x = x[np.isfinite(x)]
    return (float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))) if len(x) >= 10 else (float("nan"), float("nan"))


def paired_bootstrap(df, p_a, p_b, B=1000, seed=0, min_n=5, bins=10, groups=True):
    """Delta = b - a. df has label, label_name, corpus and the group columns of features.build_features; p_a, p_b are P(F) arrays."""
    y = df["label"].to_numpy()
    p_a, p_b = np.asarray(p_a, float), np.asarray(p_b, float)
    n = len(y)
    rng = np.random.default_rng(seed)
    C = _counts(n, B, rng)
    la, lb = _loss(y, p_a), _loss(y, p_b)
    allm = np.ones(n, bool)
    ll_a, ll_b = _cb(C, y, la, allm), _cb(C, y, lb, allm)
    e_a, e_b = _ece(C, y, p_a, bins), _ece(C, y, p_b, bins)
    res = dict(n=n, B=B,
               ll_a=mt.log_loss_cb(y, p_a), ll_b=mt.log_loss_cb(y, p_b), ece_a=mt.ece(y, p_a, bins), ece_b=mt.ece(y, p_b, bins))
    res["d_ll"] = res["ll_b"] - res["ll_a"]
    res["d_ll_ci"] = _ci(ll_b - ll_a)
    res["d_ece"] = res["ece_b"] - res["ece_a"]
    res["d_ece_ci"] = _ci(e_b - e_a)
    res["groups"] = []
    if groups:
        for title, g, m in group_masks(df, min_n):
            d = _cb(C, y, lb, m) - _cb(C, y, la, m)
            est = mt.log_loss_cb(y[m], p_b[m]) - mt.log_loss_cb(y[m], p_a[m])
            res["groups"].append(dict(title=title, group=g, n=int(m.sum()), d_ll=float(est), ci=_ci(d)))
    return res


def ship_rule(res, ece_margin=ECE_MARGIN):
    """Draft section 8. Returns dict(ll_below_zero, ece_ok, groups_above_zero, ships)."""
    ll_ok = bool(res["d_ll_ci"][1] < 0)
    ece_ok = bool(res["d_ece_ci"][1] <= ece_margin)
    bad = [(g["title"], g["group"]) for g in res["groups"] if np.isfinite(g["ci"][0]) and g["ci"][0] > 0]
    return dict(ll_below_zero=ll_ok, ece_ok=ece_ok, groups_above_zero=bad, ships=bool(ll_ok and ece_ok and not bad))


def format_result(res, name_a="core", name_b="challenger"):
    r = ship_rule(res)
    f = lambda x: "%+.4f" % x
    L = ["  n=%d, %d speaker-bootstrap resamples; delta = %s minus %s" % (res["n"], res["B"], name_b, name_a),
         "  class-balanced log loss: %s %.4f, %s %.4f, delta %s [%s, %s]" % (name_a, res["ll_a"], name_b, res["ll_b"], f(res["d_ll"]), f(res["d_ll_ci"][0]), f(res["d_ll_ci"][1])),
         "  ECE (10 bins): %s %.4f, %s %.4f, delta %s [%s, %s]" % (name_a, res["ece_a"], name_b, res["ece_b"], f(res["d_ece"]), f(res["d_ece_ci"][0]), f(res["d_ece_ci"][1])),
         "  per-group delta class-balanced log loss (groups of 5 or more speakers):",
         "    %-12s %-26s %5s  %s" % ("grouping", "group", "n", "delta [95% CI]")]
    for g in res["groups"]:
        L.append("    %-12s %-26s %5d  %s [%s, %s]%s" % (g["title"], g["group"][:26], g["n"], f(g["d_ll"]), f(g["ci"][0]), f(g["ci"][1]),
                                                   "  <- CI above 0" if g["ci"][0] > 0 else ""))
    L.append("  section 8 rule: delta log loss CI below 0: %s; delta ECE upper bound <= %.2f: %s; groups with CI above 0: %d -> would ship: %s" % (
        r["ll_below_zero"], ECE_MARGIN, r["ece_ok"], len(r["groups_above_zero"]), r["ships"]))
    return L
