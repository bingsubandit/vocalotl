"""Human-label evaluation of the vocalotl aligner and of MFA (locked test sets: TIMIT sample, Hillenbrand 1995).

usage: run_eval.py prep  --data DIR --work DIR --cmudict FILE [--pools DIR] [--no-phone]
       run_eval.py score --data DIR --work DIR --cmudict FILE --model align.bin --cli align_cli --out DIR [--no-mfa]
`prep` renders the conditions (clean, phone chain, WORLD +4 / +8 semitones) as .f32 for the aligner and as .wav + .lab in the MFA corpus
layout. MFA runs between the two steps (workflow eval-human.yml). `score` runs the aligner, compares it and MFA with the human labels
(and with each other) and prints and writes every number. Nothing is selected on these data. See PREREGISTRATION.md.
"""

import argparse
import copy
import hashlib
import json
import math
import os
import subprocess
import sys
import zlib

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
TRAIN = os.path.join(HERE, "..", "crates", "align", "train")
RESULTS = os.path.join(HERE, "..", "crates", "align", "results", "dev")
sys.path.insert(0, HERE)
sys.path.insert(0, TRAIN)
import common  # noqa: E402
import labels  # noqa: E402
import matching  # noqa: E402
import phones as PH  # noqa: E402
import score  # noqa: E402
import stats  # noqa: E402

SR = 16000
TIMIT_CONDS = {
    "clean": 0,
    "phone": None,
    "p4": 4,
    "p8": 8,
}  # name -> semitones (phone chain: None)
HB_CONDS = {"clean": 0, "phone": None}
SUB_KEYS = ["le20", "slot_mid_in"]
NO_VISITS = np.zeros((0, 7))


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def fname(uid):
    return uid.replace(".", "_")


# ------------------------------------------------------------------ corpora


def load_timit(data, cmu):
    root = f"{data}/timit/timit"
    out = []
    for spk, sent in labels.timit_utts(root):
        u = labels.read_timit_utt(f"{root}/{spk}", sent, spk)
        labels.mark_oov(u, cmu)
        x, sr = sf.read(f"{root}/{spk}/{sent}.wav", dtype="float32")
        assert sr == SR and x.ndim == 1, (spk, sent, sr)
        out.append((u, x))
    return out


def load_hillenbrand(data):
    out = []
    for u, path in labels.read_hillenbrand(f"{data}/hillenbrand/x"):
        x, sr = sf.read(path, dtype="float32")
        assert sr == SR and x.ndim == 1, (u.id, sr)
        out.append((u, x))
    return out


# ------------------------------------------------------------------ conditions


def world_shift(x, semitones):
    """WORLD resynthesis with F0 x 2^(n/12). The spectral envelope (formants) and aperiodicity are kept, so timing and formants are preserved.
    The output has the length and the RMS of the input."""
    import pyworld as pw

    xd = x.astype(np.float64)
    f0, t = pw.harvest(xd, SR, frame_period=5.0)
    f0 = pw.stonemask(xd, f0, t, SR)
    sp = pw.cheaptrick(xd, f0, t, SR)
    ap = pw.d4c(xd, f0, t, SR)
    y = pw.synthesize(f0 * 2 ** (semitones / 12), sp, ap, SR, frame_period=5.0)
    y = np.pad(y, (0, max(0, len(x) - len(y))))[: len(x)]
    r0, r1 = np.sqrt(np.mean(xd**2)), np.sqrt(np.mean(y**2))
    return np.clip(y * (r0 / r1 if r1 > 0 else 1.0), -1, 1).astype(np.float32)


def q16(x):
    return (np.round(np.clip(x, -1, 1) * 32767) / 32768).astype(np.float32)


def speaker_f0(items):
    """Median voiced F0 per speaker (Hz) of the clean audio, WORLD harvest (an F0 tracker, not an aligner)."""
    import pyworld as pw

    pooled = {}
    for u, x in items:
        f0, _ = pw.harvest(x.astype(np.float64), SR, frame_period=5.0)
        pooled.setdefault(u.spk, []).append(f0[f0 > 0])
    return {s: float(np.median(np.concatenate(v))) for s, v in pooled.items()}


def render(corpus, items, conds, pools, work):
    """Write every condition of every utterance: .f32 for the aligner, .wav and .lab (MFA corpus layout, one folder per speaker)."""
    import codec

    phone = None
    if any(v is None for v in conds.values()):
        import evalsets

        if len(codec.available(codec.TEST)) != len(codec.TEST):
            raise RuntimeError(
                "ffmpeg lacks a held-out test codec: %s" % codec.available(codec.TEST)
            )
        phone = evalsets.conditions("test", pools)["phone"]
    with codec.Tmp() as tmp:
        for u, x in items:
            for c, semi in conds.items():
                if semi is None:
                    rng = np.random.default_rng(
                        [zlib.crc32(b"phone"), zlib.crc32(u.id.encode())]
                    )
                    y = q16(phone(x.copy(), rng, tmp))
                else:
                    y = q16(x if semi == 0 else world_shift(x, semi))
                os.makedirs(f"{work}/audio/{corpus}/{c}", exist_ok=True)
                y.tofile(f"{work}/audio/{corpus}/{c}/{fname(u.id)}.f32")
                d = f"{work}/mfa_in/{corpus}/{c}/{u.spk}"
                os.makedirs(d, exist_ok=True)
                sf.write(f"{d}/{fname(u.id)}.wav", y, SR, subtype="PCM_16")
                open(f"{d}/{fname(u.id)}.lab", "w").write(
                    " ".join(w.text for w in u.words) + "\n"
                )


ARPA = {
    "ae": "AE1",
    "aa": "AA1",
    "ao": "AO1",
    "eh": "EH1",
    "er": "ER1",
    "ey": "EY1",
    "ih": "IH1",
    "iy": "IY1",
    "ow": "OW1",
    "uh": "UH1",
    "ah": "AH1",
    "uw": "UW1",
}


def prep(a):
    cmu = common.load_cmudict(a.cmudict)
    drop = (
        (lambda d: {k: v for k, v in d.items() if v is not None})
        if a.no_phone
        else (lambda d: d)
    )
    conds_t, conds_h = drop(TIMIT_CONDS), drop(HB_CONDS)
    timit = load_timit(a.data, cmu)
    f0 = speaker_f0(timit)
    render("timit", timit, conds_t, a.pools, a.work)
    man = {
        "timit": dict(
            conds=conds_t,
            utts=[u.id for u, _ in timit],
            f0=f0,
            texts={u.id: [w.text for w in u.words] for u, _ in timit},
            spk={u.id: u.spk for u, _ in timit},
        )
    }
    del timit
    hb = load_hillenbrand(a.data)
    render("hillenbrand", hb, conds_h, a.pools, a.work)
    man["hillenbrand"] = dict(
        conds=conds_h,
        utts=[u.id for u, _ in hb],
        texts={u.id: [w.text for w in u.words] for u, _ in hb},
        spk={u.id: u.spk for u, _ in hb},
        codes={u.id: u.meta["code"] for u, _ in hb},
    )
    with open(f"{a.work}/hvd.dict", "w") as f:  # MFA dictionary of the /hVd/ words: the aligner's own strict phone string "hh V d"
        for code, v in PH.HB_VOWEL.items():
            f.write("%s\tHH %s D\n" % (PH.HB_WORD[code], ARPA[v]))
    json.dump(man, open(f"{a.work}/manifest.json", "w"))
    print("prep done:", {k: len(v["utts"]) for k, v in man.items()})


# ------------------------------------------------------------------ running the aligner


def run_cli(cli, model, work, tag, rows):
    """rows: [(key, f32 path, graph text, mode, params)] -> (segs, visits) by key."""
    b, o = f"{work}/batch_{tag}.tsv", f"{work}/out_{tag}.tsv"
    with open(b, "w") as f:
        for r in rows:
            f.write("\t".join(r) + "\n")
    subprocess.run([cli, model, b, o], check=True)
    segs, visits, _ = score.read_out(o)
    return segs, visits


def graph_names(words):
    return [[[common.CLASSES[i] for i in v] for v in w] for w in words]


def deployed_graph(ref_res, cmu):
    """Per word all CMUdict variants; a word without an entry gets the reference pronunciation (such words are not scored)."""
    ws = []
    for w in ref_res.words:
        if w.text in cmu:
            ws.append(cmu[w.text])
        elif w.phones:
            ws.append([[common.CID[p.lab] for p in w.phones]])
        else:
            raise ValueError("%s: empty reference word %r" % (ref_res.id, w.text))
    return ws


def mfa_load(root, corpus, cond, refs):
    """{uid: Utt or None} from the TextGrid tree of MFA."""
    out = {}
    for u, ref in refs.items():
        p = "%s/%s/%s/%s/%s.TextGrid" % (root, corpus, cond, ref.spk, fname(u))
        out[u] = (
            labels.mfa_utt(p, u, ref.spk, [w.text for w in ref.words])
            if os.path.exists(p)
            else None
        )
    return out


def build_recs(refs, hyps, f0_fn):
    out = {}
    for uid, ref in refs.items():
        h = hyps.get(uid)
        if ref is None or h is None:
            continue
        r = matching.compare(ref, h)
        r.f0 = f0_fn(ref)
        out[uid] = r
    return out


def timit_runs(a, cond, uids, refs, texts, cmu, mfa_clean, strict, robust):
    """Aligner hypotheses {run: {uid: Utt}} on TIMIT: deployed graph strict and robust, oracle (reference string), oracle on MFA's string."""
    ref_res = {u: copy.deepcopy(refs[u]) for u in uids}
    for u in uids:
        labels.resolve_dx(ref_res[u], cmu)
    wav = lambda u: f"{a.work}/audio/timit/{cond}/{fname(u)}.f32"
    graphs = {u: deployed_graph(ref_res[u], cmu) for u in uids}
    hyps = {}
    for mode, ps in (("strict", strict), ("robust", robust)):
        rows = [
            (fname(u), wav(u), common.graph_text(graphs[u]), mode, ps) for u in uids
        ]
        segs, visits = run_cli(a.cli, a.model, a.work, f"timit_{cond}_{mode}", rows)
        hyps[mode] = {
            u: labels.hyp_from_graph(
                texts[u],
                graph_names(graphs[u]),
                segs[fname(u)],
                visits.get(fname(u), NO_VISITS),
                mode,
            )
            for u in uids
        }

    def oracle(strings, lens, tag):
        ok = [u for u in uids if strings.get(u)]
        rows = [
            (
                fname(u),
                wav(u),
                ";".join(str(common.CID[p]) for p in strings[u]),
                "strict",
                strict,
            )
            for u in ok
        ]
        segs, _ = run_cli(a.cli, a.model, a.work, f"timit_{cond}_{tag}", rows)
        return {
            u: labels.hyp_from_string(
                texts[u], lens[u], strings[u], segs[fname(u)], tag
            )
            for u in ok
        }

    hyps["oracle_h"] = oracle(
        {u: [p.lab for w in ref_res[u].words for p in w.phones] for u in uids},
        {u: [len(w.phones) for w in ref_res[u].words] for u in uids},
        "oracle_h",
    )
    if mfa_clean:
        ok = {u: m for u, m in mfa_clean.items() if m is not None}
        hyps["oracle_m"] = oracle(
            {u: [p.lab for w in m.words for p in w.phones] for u, m in ok.items()},
            {u: [len(w.phones) for w in m.words] for u, m in ok.items()},
            "oracle_m",
        )
    return hyps


def hb_runs(a, cond, uids, man, strict):
    rows, glab = [], {}
    for u in uids:
        v = PH.HB_VOWEL[man["codes"][u]]
        glab[u] = ["hh", v, "d"]
        rows.append(
            (
                u,
                f"{a.work}/audio/hillenbrand/{cond}/{u}.f32",
                ",".join(str(common.CID[p]) for p in glab[u]),
                "strict",
                strict,
            )
        )
    segs, visits = run_cli(a.cli, a.model, a.work, f"hillenbrand_{cond}_strict", rows)
    return {
        "strict": {
            u: labels.hyp_from_graph(
                man["texts"][u],
                [[glab[u]]],
                segs[u],
                visits.get(u, NO_VISITS),
                "strict",
            )
            for u in uids
        }
    }


# ------------------------------------------------------------------ reporting


def pct(x, nd=1):
    return "n/a" if math.isnan(x) else "%.*f" % (nd, 100 * x)


def num(x, nd=1):
    return "n/a" if math.isnan(x) else "%.*f" % (nd, x)


def ci_str(m, ci, key, as_pct=True):
    f = pct if as_pct else num
    s = f(m[key])
    return s if key not in ci else "%s [%s, %s]" % (s, f(ci[key][0]), f(ci[key][1]))


def out_line(rep, s=""):
    print(s, flush=True)
    rep.append(s)


def score_corpus(a, rep, corpus, man, refs, cmu, strict, robust, f0_of_cond):
    """refs: {uid: Utt} human reference. Runs and reports every condition of the corpus. Returns the numbers."""
    uids = man["utts"]
    texts = man["texts"]
    spks = sorted(set(man["spk"].values()))
    p = (
        "bd" if corpus == "timit" else "edge"
    )  # TIMIT: internal boundaries; /hVd/: the two edges of the labelled vowel
    keys = [
        p + "_le10",
        p + "_le20",
        p + "_le40",
        p + "_med_ms",
        p + "_p90_ms",
        "slot_mid_in",
        "slot_agree",
        "vow_mid_in",
        "slot_purity",
    ]
    res = {}
    mfa = (
        {c: mfa_load(f"{a.work}/mfa_out", corpus, c, refs) for c in man["conds"]}
        if not a.no_mfa
        else {}
    )
    if mfa:
        out_line(
            rep,
            "MFA TextGrids read: "
            + ", ".join(
                "%s %d/%d" % (c, sum(v is not None for v in d.values()), len(uids))
                for c, d in mfa.items()
            ),
        )
    for cond in man["conds"]:
        out_line(rep)
        out_line(rep, "#### %s, condition %s" % (corpus, cond))
        out_line(rep)
        f0_fn = f0_of_cond(cond, man)
        hyps = (
            timit_runs(
                a, cond, uids, refs, texts, cmu, mfa.get("clean"), strict, robust
            )
            if corpus == "timit"
            else hb_runs(a, cond, uids, man, strict)
        )
        if mfa:
            hyps["mfa"] = mfa[cond]
        recs = {}
        for run, hy in hyps.items():
            recs[(run, "human")] = build_recs(refs, hy, f0_fn)
            if run != "mfa" and mfa:
                recs[(run, "mfa")] = build_recs(
                    {u: m for u, m in mfa["clean"].items()}, hy, f0_fn
                )
        idx = stats.make_idx(spks, tag=f"{corpus}/{cond}")
        out_line(
            rep,
            "| system | ref | utts | %s (scored/ref, cover) | median ms | P90 ms | <=10 ms | <=20 ms | <=40 ms | vowel slots (n/ref) | SLOT mid-in (primary) | label agree in slots | label-matched vowels (n) | label-matched mid-in | slot purity |"
            % ("boundaries" if p == "bd" else "vowel edges"),
        )
        out_line(rep, "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        res[cond] = dict(table={})
        for (run, ref), rs in recs.items():
            rl = [rs[u] for u in uids if u in rs]
            if not rl:
                continue
            ci = {k: stats.ci(v) for k, v in stats.boot(rl, spks, idx, keys).items()}
            m = stats.metrics(stats.Agg(rl))
            n_s, n_r = (
                (m["n_bd"], m["n_ref_int"])
                if p == "bd"
                else (m["n_edge"], m["n_ref_edge"])
            )
            out_line(
                rep,
                "| %s | %s | %d | %d/%d (%s%%) | %s | %s | %s | %s | %s | %d/%d | %s | %s | %d | %s | %s |"
                % (
                    run,
                    ref,
                    len(rl),
                    n_s,
                    n_r,
                    pct(m[p + "_cov"]),
                    ci_str(m, ci, p + "_med_ms", False),
                    ci_str(m, ci, p + "_p90_ms", False),
                    ci_str(m, ci, p + "_le10"),
                    ci_str(m, ci, p + "_le20"),
                    ci_str(m, ci, p + "_le40"),
                    m["n_slot"],
                    m["n_vow_ref"],
                    ci_str(m, ci, "slot_mid_in"),
                    ci_str(m, ci, "slot_agree"),
                    m["n_vow"],
                    ci_str(m, ci, "vow_mid_in"),
                    ci_str(m, ci, "slot_purity"),
                ),
            )
            res[cond]["table"]["%s|%s" % (run, ref)] = dict(metrics=m, ci=ci)
        out_line(rep)

        def paired(name, ra, rb, ks):
            A, B = recs.get(ra), recs.get(rb)
            if not A or not B:
                return
            cu = [u for u in uids if u in A and u in B]
            xa, xb = stats.boot([A[u] for u in cu], spks, idx, ks), stats.boot(
                [B[u] for u in cu], spks, idx, ks
            )
            ma, mb = stats.metrics(stats.Agg([A[u] for u in cu])), stats.metrics(
                stats.Agg([B[u] for u in cu])
            )
            parts, d = [], {}
            for k in ks:
                as_pct = k in stats.RATIOS
                lo, hi = stats.ci(xa[k] - xb[k])
                dv = ma[k] - mb[k]
                d[k] = (dv, lo, hi)
                f = pct if as_pct else num
                parts.append(
                    "%s %s%s%s [%s, %s]"
                    % (
                        k,
                        "+" if dv >= 0 else "",
                        f(dv),
                        " pts" if as_pct else " ms",
                        f(lo),
                        f(hi),
                    )
                )
            out_line(
                rep,
                "paired %s (%d utts, A - B): %s" % (name, len(cu), "; ".join(parts)),
            )
            res[cond].setdefault("paired", {})[name] = d

        pk = [p + "_le20", p + "_le40", "slot_mid_in", "vow_mid_in", p + "_med_ms"]
        for run in hyps:
            if run in ("mfa", "oracle_h") or (corpus != "timit" and run != "strict"):
                continue
            (
                paired(
                    "%s vs human minus mfa vs human" % run,
                    (run, "human"),
                    ("mfa", "human"),
                    pk,
                )
                if mfa
                else None
            )
        for run in hyps:
            if run in ("mfa", "oracle_h") or (corpus != "timit" and run != "strict"):
                continue
            (
                paired(
                    "optimism of %s = (vs MFA clean) minus (vs human)" % run,
                    (run, "mfa"),
                    (run, "human"),
                    pk[:3],
                )
                if mfa
                else None
            )
        for run in ("strict", "mfa"):
            rs = recs.get((run, "human"))
            if not rs:
                continue
            rl = [rs[u] for u in uids if u in rs]
            out_line(rep)
            out_line(rep, "breakdowns, %s vs human (speaker-cluster 95%% CI)" % run)
            for kind, name, sub in stats.groups(rl):
                sp = sorted({r.spk for r in sub})
                ci = {
                    k: stats.ci(v)
                    for k, v in stats.boot(
                        sub,
                        sp,
                        stats.make_idx(sp, tag=f"{corpus}/{cond}/{run}/{name}"),
                        [p + "_" + SUB_KEYS[0], SUB_KEYS[1]],
                    ).items()
                }
                m = stats.metrics(stats.Agg(sub))
                out_line(
                    rep,
                    "- %s %s: %d speakers, %d utts, <=20 ms %s, slot mid-in %s (%d slots)"
                    % (
                        kind,
                        name,
                        len(sp),
                        len(sub),
                        ci_str(m, ci, p + "_le20"),
                        ci_str(m, ci, "slot_mid_in"),
                        m["n_slot"],
                    ),
                )
            if cond == "clean":
                m = stats.metrics(stats.Agg(rl))
                out_line(
                    rep,
                    "- by vowel (n, mid-in %, purity %): "
                    + "; ".join(
                        "%s %d %s %s" % (k, v["n"], pct(v["mid_in"]), pct(v["purity"]))
                        for k, v in stats.by_vowel(rl).items()
                    ),
                )
                if p == "bd":
                    out_line(
                        rep,
                        "- by boundary class (n, median ms, <=20 %, <=40 %): "
                        + "; ".join(
                            "%s %d %.1f %s %s"
                            % (k, v["n"], v["med_ms"], pct(v["le20"]), pct(v["le40"]))
                            for k, v in stats.by_class(rl).items()
                        ),
                    )
                    out_line(
                        rep,
                        "- by speaker (<=20 ms %, vowel mid-in %): "
                        + "; ".join(
                            "%s %s %s" % (s, pct(x["bd_le20"]), pct(x["slot_mid_in"]))
                            for s, x in (
                                (s, stats.metrics(stats.Agg(r)))
                                for s, r in sorted(stats.by_speaker(rl).items())
                            )
                        ),
                    )
                out_line(
                    rep,
                    "- old double-counting convention (start and end of every matched phone, score.py): <=20 ms %s, <=40 ms %s, median %s ms over %d edges"
                    % (
                        pct(m["old_le20"]),
                        pct(m["old_le40"]),
                        num(m["old_med_ms"]),
                        m["n_old"],
                    ),
                )
                out_line(
                    rep,
                    "- edges next to silence or gaps (not in the boundary columns): %d scored, <=20 ms %s, <=40 ms %s, median %s ms"
                    % (
                        m["n_edge"],
                        pct(m["edge_le20"]),
                        pct(m["edge_le40"]),
                        num(m["edge_med_ms"]),
                    ),
                )
                out_line(
                    rep,
                    "- /s/ purity %s over %d tokens" % (pct(m["s_purity"]), m["n_s"]),
                )
        res[cond]["per_utt"] = {
            "%s|%s" % k: [
                [
                    u,
                    r.n_ref_int,
                    len(r.bd),
                    sum(1 for x in r.bd if x[1] <= 0.02 + 1e-9),
                    len(r.vow),
                    sum(1 for x in r.vow if x[1]),
                ]
                for u, r in rs.items()
            ]
            for k, rs in recs.items()
        }
    return res


def score_main(a):
    man = json.load(open(f"{a.work}/manifest.json"))
    cmu = common.load_cmudict(a.cmudict)
    rep = []
    strict = open(f"{RESULTS}/strict_params.txt").read().strip()
    robust = strict + " " + open(f"{RESULTS}/robust_params.txt").read().strip()
    out_line(rep, "align.bin sha256 %s" % sha256(a.model))
    out_line(rep, "strict params: %s; robust params: %s" % (strict, robust))
    timit = {u.id: u for u, _ in load_timit(a.data, cmu)}
    n_oov = sum(1 for u in timit.values() for w in u.words if not w.scored)
    out_line(
        rep,
        "TIMIT: %d utterances, %d words, %d not in CMUdict (left out of the score)"
        % (len(timit), sum(len(u.words) for u in timit.values()), n_oov),
    )

    def f0_timit(cond, m):
        sem = m["conds"][cond] or 0
        return lambda ref: m["f0"][ref.spk] * 2 ** (sem / 12)

    out_line(rep)
    out_line(rep, "### TIMIT sample (TIMIT phone labels mapped to the 39 classes)")
    out = {
        "timit": score_corpus(
            a, rep, "timit", man["timit"], timit, cmu, strict, robust, f0_timit
        )
    }
    hb = {u.id: u for u, _ in load_hillenbrand(a.data)}
    out_line(rep)
    out_line(
        rep,
        '### Hillenbrand et al. 1995 /hVd/ (hand-measured vowel start and end; strict graph "hh V d")',
    )
    out["hillenbrand"] = score_corpus(
        a,
        rep,
        "hillenbrand",
        man["hillenbrand"],
        hb,
        cmu,
        strict,
        robust,
        lambda cond, m: (lambda ref: ref.f0),
    )
    os.makedirs(a.out, exist_ok=True)
    json.dump(out, open(f"{a.out}/results.json", "w"))
    open(f"{a.out}/results_printed.md", "w").write("\n".join(rep) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prep", "score"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--cmudict", required=True)
    ap.add_argument("--pools")
    ap.add_argument("--no-phone", action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--cli")
    ap.add_argument("--out")
    ap.add_argument("--no-mfa", action="store_true")
    a = ap.parse_args()
    prep(a) if a.cmd == "prep" else score_main(a)


if __name__ == "__main__":
    main()
