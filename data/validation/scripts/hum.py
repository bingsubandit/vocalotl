#!/usr/bin/env python3
"""Mains-hum flags per speaker (rule R4 of docs/research/label-and-hum-plan.md; detection only, no cue value is read).

Method: Thomson's (1982) multitaper harmonic F-test for a sinusoid in coloured noise, at 50 and 60 Hz times harmonics 1 to 4 (8 lines), on the pause
intervals of the aligner (`pauses` of vocalotl-dump). One interval gives F(2, 2K-2) under the null; the p-values of one speaker's intervals are
combined per line with Fisher's method (independent intervals), and the family-wise level over the 8 lines is Bonferroni, alpha = 0.01.
Derived settings (no tuning):
  - margin: 25 ms is cut from both ends of an interval, the aligner's analysis window (crates/align features: 25 ms Hann, hop 10 ms), so a speech
    frame whose window reaches into the pause is not used.
  - taper bandwidth: 2W must stay below the 10 Hz spacing of the 50 Hz and 60 Hz fundamentals, so W = 5 Hz; with NW = 2 and K = 2 NW - 1 = 3 tapers
    the shortest usable interval is T = NW / W = 0.4 s (an interval shorter than that is not used).
  - hum_db: power of the fitted line (A^2 / 2 = 2 |mu|^2) over the real-signal noise power in the 2W analysis band (S_hat * 2W / (fs / 2), the same one-sided convention as A^2 / 2), median over the intervals, of the
    strongest line of the flagged family. It is a covariate, not a threshold: the effect-size threshold is derived separately (plan, order of work 5).
Output per speaker (JSON line): hum_flag (bool or null when under MIN_PAUSE_S of usable pause), hum_hz (50 or 60 or null), hum_db, p_min (Bonferroni
adjusted), n_intervals, pause_s.
Usage:
  hum.py fetch   --corpus librispeech|vctk --subset S --shard K --shards N --work W --selection data/validation/selection.v1.tsv [--per-speaker 12]
  hum.py measure --work W --dump W/dump.jsonl --out OUT.jsonl
  hum.py merge   OUT.json IN.jsonl... (counts per corpus; the per-speaker rows are kept)
Standard library, numpy, scipy, soundfile."""

import argparse, collections, json, math, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))

ALPHA = 0.01
MAINS = (50.0, 60.0)
HARMONICS = (1, 2, 3, 4)
NW = 2
K = 2 * NW - 1
W_HZ = 5.0
MARGIN_S = 0.025
MIN_INTERVAL_S = NW / W_HZ
MIN_PAUSE_S = (
    2 * MIN_INTERVAL_S
)  # at least two usable intervals' worth: one interval gives a p-value, two let the combination mean something
LINES = [(m, h) for m in MAINS for h in HARMONICS]


def _tapers(n):
    from scipy.signal.windows import dpss

    return dpss(n, NW, Kmax=K, norm=2)  # unit energy, K x n


def harmonic_f(x, fs, freqs):
    """Thomson harmonic F-test of one segment at each frequency. Returns (F, p, line_to_noise_db) arrays. x is mean-removed first."""
    from scipy.stats import f as fdist

    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    n = len(x)
    v = _tapers(n)  # K x n
    h = v.sum(axis=1)  # H_k(0)
    hh = float((h * h).sum())
    t = np.arange(n)
    out_f, out_p, out_db = [], [], []
    for f0 in freqs:
        e = np.exp(-2j * np.pi * f0 * t / fs)
        y = (v * (x * e)).sum(axis=1)  # Y_k(f0)
        mu = (h * y).sum() / hh
        res = float((np.abs(y - mu * h) ** 2).sum())
        res = max(res, 1e-300)
        f = (K - 1) * abs(mu) ** 2 * hh / res
        out_f.append(f)
        out_p.append(float(fdist.sf(f, 2, 2 * K - 2)))
        s_hat = res / (
            K - 1
        )  # noise PSD estimate in the normalisation of unit-energy tapers (per cycle per sample)
        out_db.append(
            10
            * math.log10(max(2 * abs(mu) ** 2, 1e-300) / (s_hat * 2 * W_HZ / (fs / 2)))
        )
    return np.array(out_f), np.array(out_p), np.array(out_db)


def usable(intervals, fs, n_samples):
    """Pause intervals (seconds) trimmed by the margin and at least MIN_INTERVAL_S long -> sample ranges."""
    out = []
    for a, b in intervals:
        a, b = a + MARGIN_S, b - MARGIN_S
        if b - a >= MIN_INTERVAL_S:
            i, j = int(round(a * fs)), min(int(round(b * fs)), n_samples)
            if j - i >= int(MIN_INTERVAL_S * fs):
                out.append((i, j))
    return out


def fisher_p(ps):
    from scipy.stats import chi2

    ps = np.clip(np.asarray(ps, dtype=float), 1e-300, 1.0)
    return float(chi2.sf(-2 * np.log(ps).sum(), 2 * len(ps)))


def speaker_flag(segments, fs):
    """segments: list of 1-D arrays (the usable pause intervals of one speaker). Returns the speaker record fields."""
    pause_s = sum(len(s) for s in segments) / fs
    rec = {"n_intervals": len(segments), "pause_s": round(pause_s, 3)}
    if pause_s < MIN_PAUSE_S or not segments:
        return {**rec, "hum_flag": None, "hum_hz": None, "hum_db": None, "p_min": None}
    freqs = [m * h for m, h in LINES]
    ps, dbs = [], []
    for s in segments:
        _, p, db = harmonic_f(s, fs, freqs)
        ps.append(p)
        dbs.append(db)
    ps, dbs = np.array(ps), np.array(dbs)  # intervals x lines
    comb = np.array([fisher_p(ps[:, j]) for j in range(len(LINES))])
    adj = np.minimum(comb * len(LINES), 1.0)  # Bonferroni over the 8 lines
    flag = bool(adj.min() < ALPHA)
    rec["p_min"] = float(adj.min())
    rec["hum_flag"] = flag
    if not flag:
        return {**rec, "hum_hz": None, "hum_db": None}
    fam = LINES[int(np.argmin(comb))][0]
    cols = [j for j, (m, _) in enumerate(LINES) if m == fam]
    meds = np.median(dbs[:, cols], axis=0)
    return {**rec, "hum_hz": fam, "hum_db": round(float(meds.max()), 2)}


# ---------------------------------------------------------------- pipeline pieces


def read_selection_all(path, corpus, per_speaker):
    """Up to per_speaker utterances of each speaker of the corpus from the selection file (ids only: every role, dev and test), by seeded hash."""
    import vcommon as V

    by = collections.defaultdict(list)
    with open(path) as f:
        next(f)
        for l in f:
            c, s, u = l.split("\t")[:3]
            if c == corpus:
                by[s].append(u)
    keep = {}
    for s, us in by.items():
        for u in sorted(set(us), key=lambda u: V.hkey("hum", u))[:per_speaker]:
            keep[(s, u)] = True
    return keep


def fetch(a):
    import common

    sel = read_selection_all(a.selection, a.corpus, a.per_speaker)
    os.makedirs(a.work, exist_ok=True)
    man = common.Manifest(a.work)
    if a.corpus == "librispeech":
        import librispeech

        args = argparse.Namespace(
            subset=a.subset, shard=a.shard, shards=a.shards, work=a.work
        )
        for r in librispeech.iter_hf(args):
            spk, utt = str(r["speaker_id"]), r["id"]
            if (spk, utt) in sel:
                man.add(
                    "librispeech", spk, utt, r["audio"]["bytes"], "flac", r["text"], {}
                )
    elif a.corpus == "vctk":
        import vctk

        src = vctk.Source("")
        src.nameset = set(src.names)
        info = [
            l.split()[0]
            for l in src.read("speaker-info.txt").decode().splitlines()[1:]
            if l.split()
        ]
        for spk in common.pick_speakers(info, a.shard, a.shards):
            for utt in src.utts(spk):
                if (spk, utt) in sel and src.exists(f"txt/{spk}/{utt}.txt"):
                    man.add(
                        "vctk",
                        spk,
                        utt,
                        src.read(f"wav48_silence_trimmed/{spk}/{utt}_mic1.flac"),
                        "flac",
                        src.read(f"txt/{spk}/{utt}.txt").decode().strip(),
                        {},
                    )
    else:
        raise SystemExit(f"no adapter branch for corpus {a.corpus}")
    man.close()


def measure(a):
    import soundfile as sf

    paths = {}
    for l in open(os.path.join(a.work, "manifest.tsv"), encoding="utf-8"):
        f = l.rstrip("\n").split("\t")
        paths[(f[1], f[2])] = (f[0], os.path.join(a.work, f[3]))
    segs = collections.defaultdict(list)
    corpus_of, n_utt = {}, collections.Counter()
    for l in open(a.dump):
        d = json.loads(l)
        if d.get("status") != "ok" or "pauses" not in d:
            continue
        k = (d["speaker"], d["utt"])
        if k not in paths:
            continue
        corpus, wav = paths[k]
        x, fs = sf.read(wav, dtype="float32")
        x = x.mean(1) if x.ndim > 1 else x
        for i, j in usable([tuple(p) for p in d["pauses"]], fs, len(x)):
            segs[d["speaker"]].append(x[i:j])
        corpus_of[d["speaker"]] = corpus
        n_utt[d["speaker"]] += 1
    with open(a.out, "w") as out:
        for spk in sorted(corpus_of):
            rec = speaker_flag(segs[spk], 16000)
            out.write(
                json.dumps(
                    {
                        "corpus": corpus_of[spk],
                        "speaker": spk,
                        "n_utt": n_utt[spk],
                        **rec,
                    },
                    sort_keys=True,
                )
                + "\n"
            )


def merge(a):
    rows = []
    for p in a.inputs:
        rows += [json.loads(l) for l in open(p) if l.strip()]
    by = collections.defaultdict(list)
    for r in rows:
        by[r["corpus"]].append(r)
    counts = {}
    for c, rs in sorted(by.items()):
        counts[c] = {
            "speakers": len(rs),
            "flagged": sum(r["hum_flag"] is True for r in rs),
            "flagged_50": sum(r.get("hum_hz") == 50.0 for r in rs),
            "flagged_60": sum(r.get("hum_hz") == 60.0 for r in rs),
            "not_flagged": sum(r["hum_flag"] is False for r in rs),
            "insufficient_pause": sum(r["hum_flag"] is None for r in rs),
        }
    json.dump(
        {"alpha": ALPHA, "counts": counts, "speakers": rows if a.rows else None},
        open(a.out, "w"),
        indent=1,
        sort_keys=True,
    )
    print(json.dumps(counts, indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--corpus", required=True)
    f.add_argument("--subset", default="all")
    f.add_argument("--shard", type=int, default=0)
    f.add_argument("--shards", type=int, default=1)
    f.add_argument("--work", required=True)
    f.add_argument("--selection", required=True)
    f.add_argument("--per-speaker", type=int, default=12)
    m = sub.add_parser("measure")
    m.add_argument("--work", required=True)
    m.add_argument("--dump", required=True)
    m.add_argument("--out", required=True)
    g = sub.add_parser("merge")
    g.add_argument("out")
    g.add_argument("inputs", nargs="+")
    g.add_argument("--no-rows", dest="rows", action="store_false")
    a = ap.parse_args()
    {"fetch": fetch, "measure": measure, "merge": merge}[a.cmd](a)


if __name__ == "__main__":
    main()
