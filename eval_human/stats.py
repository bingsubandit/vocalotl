"""Metrics, breakdowns and the speaker-cluster bootstrap.

Bootstrap (pre-registered): speakers are resampled with replacement, B = 10000, numpy default_rng with a fixed seed; the whole speaker's
utterances travel together. Percent metrics come from per-speaker counts (so one matrix product gives all resamples), median and P90
from the concatenated errors of the resampled speakers. Paired differences use the same resamples for both systems.
"""

import zlib

import numpy as np

B_DEFAULT = 10000
SEED = 20261212
TOL = 1e-9
RATIOS = {
    "bd_le10": ("bd_k10", "bd_n"),
    "bd_le20": ("bd_k20", "bd_n"),
    "bd_le40": ("bd_k40", "bd_n"),
    "bd_cov": ("bd_n", "ref_int"),
    "edge_le10": ("edge_k10", "edge_n"),
    "edge_le20": ("edge_k20", "edge_n"),
    "edge_le40": ("edge_k40", "edge_n"),
    "edge_cov": ("edge_n", "ref_edge"),
    "old_le20": ("old_k20", "old_n"),
    "old_le40": ("old_k40", "old_n"),
    "vow_mid_in": ("vow_in", "vow_n"),
    "vow_mid_in_ref": ("vow_in", "vow_ref"),
    "vow_match": ("vow_n", "vow_ref"),
    "vow_purity": ("vow_ov", "vow_dur"),
    "slot_mid_in": ("slot_in", "slot_n"),
    "slot_cov": ("slot_n", "vow_ref"),
    "slot_agree": ("slot_same", "slot_n"),
    "slot_purity": ("slot_ov", "slot_dur"),
    "s_purity": ("s_ov", "s_dur"),
}
QUANT = {
    "bd_med_ms": ("bd", 50),
    "bd_p90_ms": ("bd", 90),
    "edge_med_ms": ("edge", 50),
    "edge_p90_ms": ("edge", 90),
    "old_med_ms": ("old", 50),
}
COUNT_KEYS = sorted({k for a, b in RATIOS.values() for k in (a, b)} | {"s_n"})


class Agg:
    """Sufficient statistics of a set of records: counts and error arrays (seconds)."""

    def __init__(self, recs=()):
        c = dict.fromkeys(COUNT_KEYS, 0.0)
        bd, edge, old = [], [], []
        for r in recs:
            e = np.array([x[1] for x in r.bd])
            bd.append(e)
            c["bd_n"] += len(e)
            c["bd_k10"] += (e <= 0.01 + TOL).sum()
            c["bd_k20"] += (e <= 0.02 + TOL).sum()
            c["bd_k40"] += (e <= 0.04 + TOL).sum()
            c["ref_int"] += r.n_ref_int
            e = np.array([x[1] for x in r.edges])
            edge.append(e)
            c["edge_n"] += len(e)
            c["edge_k10"] += (e <= 0.01 + TOL).sum()
            c["edge_k20"] += (e <= 0.02 + TOL).sum()
            c["edge_k40"] += (e <= 0.04 + TOL).sum()
            c["ref_edge"] += r.n_ref_edge
            e = np.array(r.old)
            old.append(e)
            c["old_n"] += len(e)
            c["old_k20"] += (e <= 0.02 + TOL).sum()
            c["old_k40"] += (e <= 0.04 + TOL).sum()
            c["slot_n"] += len(r.slot)
            c["slot_in"] += sum(1 for v in r.slot if v[1])
            c["slot_same"] += sum(1 for v in r.slot if v[0])
            c["slot_ov"] += sum(v[2] for v in r.slot)
            c["slot_dur"] += sum(v[3] for v in r.slot)
            c["vow_n"] += len(r.vow)
            c["vow_in"] += sum(1 for v in r.vow if v[1])
            c["vow_ref"] += r.n_vow_ref
            c["vow_ov"] += sum(v[2] for v in r.vow)
            c["vow_dur"] += sum(v[3] for v in r.vow)
            c["s_n"] += len(r.sph)
            c["s_ov"] += sum(v[0] for v in r.sph)
            c["s_dur"] += sum(v[1] for v in r.sph)
        self.c = c
        cat = lambda l: np.concatenate(l) if l else np.zeros(0)
        self.err = {"bd": cat(bd), "edge": cat(edge), "old": cat(old)}


def _div(a, b):
    return float(a / b) if b else float("nan")


def metrics(agg):
    out = {k: _div(agg.c[a], agg.c[b]) for k, (a, b) in RATIOS.items()}
    for k, (name, q) in QUANT.items():
        e = agg.err[name]
        out[k] = float(1000 * np.percentile(e, q)) if len(e) else float("nan")
    out.update(
        n_bd=int(agg.c["bd_n"]),
        n_ref_int=int(agg.c["ref_int"]),
        n_edge=int(agg.c["edge_n"]),
        n_old=int(agg.c["old_n"]),
        n_slot=int(agg.c["slot_n"]),
        n_vow=int(agg.c["vow_n"]),
        n_vow_ref=int(agg.c["vow_ref"]),
        n_s=int(agg.c["s_n"]),
        n_ref_edge=int(agg.c["ref_edge"]),
    )
    return out


def select(recs, pred):
    return [r for r in recs if pred(r)]


def by_speaker(recs):
    d = {}
    for r in recs:
        d.setdefault(r.spk, []).append(r)
    return d


F0_BANDS = [(0, 150), (150, 200), (200, 10**6)]


def band_name(lo, hi):
    return "%d-%d Hz" % (lo, hi) if hi < 10**6 else "%d+ Hz" % lo


def groups(recs):
    """[(kind, name, records)] for sex (or token group) and the three F0 bands; empty groups are left out."""
    out = [
        ("sex", s, select(recs, lambda r, s=s: r.sex == s))
        for s in sorted({r.sex for r in recs})
    ]
    for lo, hi in F0_BANDS:
        sub = select(recs, lambda r, lo=lo, hi=hi: lo <= r.f0 < hi)
        if sub:
            out.append(("f0", band_name(lo, hi), sub))
    return out


def by_vowel(recs):
    d = {}
    for r in recs:
        for lab, inside, ov, dur in r.vow:
            x = d.setdefault(lab, [0, 0, 0.0, 0.0])
            x[0] += 1
            x[1] += inside
            x[2] += ov
            x[3] += dur
    return {
        k: dict(n=v[0], mid_in=v[1] / v[0], purity=_div(v[2], v[3]))
        for k, v in sorted(d.items())
    }


def by_class(recs):
    d = {}
    for r in recs:
        for cls, e in r.bd:
            d.setdefault(cls, []).append(e)
    return {
        k: dict(
            n=len(v),
            med_ms=float(1000 * np.median(v)),
            le20=float((np.array(v) <= 0.02 + TOL).mean()),
            le40=float((np.array(v) <= 0.04 + TOL).mean()),
        )
        for k, v in sorted(d.items())
    }


# ------------------------------------------------------------------ bootstrap


def make_idx(spks, B=B_DEFAULT, seed=SEED, tag=""):
    """B x S matrix of speaker indices (with replacement). The seed is fixed per tag so that every system of one comparison shares it."""
    rng = np.random.default_rng([seed, zlib.crc32(tag.encode())])
    return rng.integers(0, len(spks), size=(B, len(spks)))


def boot(recs, spks, idx, keys):
    """Bootstrap distributions {key: array of B} of the metrics in `keys` for the records `recs`, over the speaker list `spks`."""
    by = by_speaker(recs)
    aggs = [Agg(by.get(s, [])) for s in spks]
    B, S = idx.shape
    W = np.zeros((B, S))
    np.add.at(W, (np.repeat(np.arange(B), S), idx.ravel()), 1.0)
    M = np.array([[a.c[k] for k in COUNT_KEYS] for a in aggs])
    T = W @ M
    col = {k: i for i, k in enumerate(COUNT_KEYS)}
    out = {}
    for k in keys:
        if k in RATIOS:
            a, b = RATIOS[k]
            with np.errstate(invalid="ignore", divide="ignore"):
                out[k] = T[:, col[a]] / T[:, col[b]]
        else:
            name, q = QUANT[k]
            arrs = [a.err[name] for a in aggs]
            out[k] = np.array(
                [
                    1000 * np.percentile(np.concatenate([arrs[j] for j in row]), q)
                    if sum(len(arrs[j]) for j in row)
                    else np.nan
                    for row in idx
                ]
            )
    return out


def ci(x, lo=2.5, hi=97.5):
    return float(np.nanpercentile(x, lo)), float(np.nanpercentile(x, hi))
