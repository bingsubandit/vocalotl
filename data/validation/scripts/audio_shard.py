#!/usr/bin/env python3
"""One shard of the audio-based validation checks (workflow validate-audio.yml).
  audio_shard.py fetch   --corpus C --subset S --shard K --shards N --work W --selection selection.v1.tsv
        downloads the shard (only selected utterances are converted), writes W/manifest_dump.tsv (dev utterances of role sample, for
        vocalotl-dump), W/manifest_half.tsv (role half, each speaker split into halves A and B by seeded hash, for vocalotl-cues) and W/selected.tsv.
  audio_shard.py measure --work W --out OUT --dump W/dump.jsonl [--embed]
        band limit, second F0 tracker, second formant method, speaker embeddings, MFA inputs, token table.
New corpus: add an adapter branch in `fetch` (copy of the vctk branch) and pass its name; nothing else changes.
Honest evaluation: only dev utterances get the cue-bearing measurements; test-fold utterances get an embedding (label-free split-integrity check)."""

import argparse, collections, gzip, json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
import vcommon as V


def read_selection(path, corpus):
    sel = {}
    with open(path) as f:
        next(f)
        for l in f:
            c, s, u, fo, roles = l.rstrip("\n").split("\t")
            if c == corpus:
                sel[(s, u)] = (fo, set(roles.split(",")))
    return sel


def fetch(a):
    import common

    sel = read_selection(a.selection, a.corpus)
    os.makedirs(a.work, exist_ok=True)
    man = common.Manifest(a.work)
    kept = []  # (speaker, utt, fold, roles, text)

    def want(spk, utt):
        return (spk, utt) in sel

    if a.corpus == "librispeech":
        import librispeech

        args = argparse.Namespace(
            subset=a.subset, shard=a.shard, shards=a.shards, work=a.work
        )
        for r in librispeech.iter_hf(args):
            spk, utt = str(r["speaker_id"]), r["id"]
            if want(spk, utt):
                man.add(
                    "librispeech", spk, utt, r["audio"]["bytes"], "flac", r["text"], {}
                )
                kept.append((spk, utt, r["text"]))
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
                if want(spk, utt) and src.exists(f"txt/{spk}/{utt}.txt"):
                    text = src.read(f"txt/{spk}/{utt}.txt").decode().strip()
                    man.add(
                        "vctk",
                        spk,
                        utt,
                        src.read(f"wav48_silence_trimmed/{spk}/{utt}_mic1.flac"),
                        "flac",
                        text,
                        {},
                    )
                    kept.append((spk, utt, text))
    else:
        raise SystemExit(f"no adapter branch for corpus {a.corpus}")
    man.close()
    lines = {}
    for l in open(os.path.join(a.work, "manifest.tsv"), encoding="utf-8"):
        f = l.rstrip("\n").split("\t")
        lines[(f[1], f[2])] = f
    with (
        open(os.path.join(a.work, "selected.tsv"), "w") as sf,
        open(os.path.join(a.work, "manifest_dump.tsv"), "w") as md,
        open(os.path.join(a.work, "manifest_half.tsv"), "w") as mh,
        open(os.path.join(a.work, "manifest_full.tsv"), "w") as mf,
    ):
        by_half = collections.defaultdict(list)
        for (spk, utt), f in lines.items():
            fold, roles = sel[(spk, utt)]
            sf.write(
                "\t".join([a.corpus, spk, utt, fold, ",".join(sorted(roles)), f[3]])
                + "\n"
            )
            if fold != "test" and "sample" in roles:
                md.write("\t".join(f[:5]) + "\n")
            if "half" in roles:
                by_half[spk].append(f)
            if "full" in roles:
                mf.write("\t".join(f[:5]) + "\n")
        for spk, fs in by_half.items():
            fs.sort(key=lambda f: V.hkey("halfsplit", f[2]))
            for i, f in enumerate(fs):  # alternate over the hash order: balanced halves
                g = list(f[:5])
                g[1] = f"{spk}~{'AB'[i % 2]}"
                mh.write("\t".join(g) + "\n")
    print(f"kept {len(lines)} utterances")


def read_wav(path):
    import soundfile as sf

    x, fs = sf.read(path, dtype="float32")
    return (x.mean(1) if x.ndim > 1 else x), fs


def to16k(x, fs):
    from math import gcd

    from scipy.signal import resample_poly

    if fs == 16000:
        return x
    g = gcd(16000, fs)
    return resample_poly(x, 16000 // g, fs // g).astype("float32")


def praat_f0(x16):
    import parselmouth

    p = parselmouth.Sound(x16.astype("float64"), 16000).to_pitch_ac(
        time_step=0.01, pitch_floor=60.0, pitch_ceiling=500.0
    )
    return np.nan_to_num(p.selected_array["frequency"], nan=0.0)


def praat_formants(x16, ceiling, tokens):
    """Praat Burg (Boersma & Weenink): 5 formants below the ceiling the pipeline chose for this utterance, 25 ms window, 10 ms step; per token the
    median over the frames inside [start, end]. tokens: [(label, start, end)] -> [(F1, F2)]."""
    import parselmouth

    fm = parselmouth.Sound(x16.astype("float64"), 16000).to_formant_burg(
        time_step=0.01,
        max_number_of_formants=5.0,
        maximum_formant=float(ceiling),
        window_length=0.025,
        pre_emphasis_from=50.0,
    )
    out = []
    for _, s, e in tokens:
        ts = np.arange(s + 0.005, e - 0.005, 0.01)
        f1 = [fm.get_value_at_time(1, t) for t in ts]
        f2 = [fm.get_value_at_time(2, t) for t in ts]
        f1, f2 = np.array(f1), np.array(f2)
        out.append(
            (
                float(np.nanmedian(f1)) if np.isfinite(f1).any() else None,
                float(np.nanmedian(f2)) if np.isfinite(f2).any() else None,
            )
        )
    return out


def measure(a):
    import audio_lib as L

    rows = [
        l.rstrip("\n").split("\t") for l in open(os.path.join(a.work, "selected.tsv"))
    ]
    dump = {}
    if os.path.exists(a.dump):
        for l in open(a.dump):
            d = json.loads(l)
            dump[(d["speaker"], d["utt"])] = d
    os.makedirs(a.out, exist_ok=True)
    enc = None
    if a.embed:
        import torch
        from speechbrain.inference.speaker import EncoderClassifier

        enc = EncoderClassifier.from_hparams(
            source="speechbrain/spkrec-ecapa-voxceleb",
            savedir=os.path.join(a.work, "ecapa"),
            run_opts={"device": "cpu"},
        )
        torch.set_num_threads(max(1, os.cpu_count() or 1))
    emb_keys, embs = [], []
    utt_out = open(os.path.join(a.out, "utt_stats.jsonl"), "w")
    tok_out = gzip.open(os.path.join(a.out, "tokens.tsv.gz"), "wt")
    mfa_dir = os.path.join(a.out, "mfa")
    texts = {}
    for l in open(os.path.join(a.work, "manifest.tsv"), encoding="utf-8"):
        f = l.rstrip("\n").split("\t")
        texts[(f[1], f[2])] = f[4]
    for corpus, spk, utt, fold, roles, wav in rows:
        roles = set(roles.split(","))
        if "sample" not in roles and "mfa" not in roles:
            continue
        x, fs = read_wav(os.path.join(a.work, wav))
        x16 = to16k(x, fs)
        if enc is not None and "sample" in roles:
            import torch

            e = (
                enc.encode_batch(torch.from_numpy(x16[: 16000 * 15])[None])
                .squeeze()
                .numpy()
            )
            emb_keys.append((spk, utt, fold))
            embs.append(e)
        if fold == "test":
            continue  # nothing else is measured on test-fold audio
        rec = {
            "corpus": corpus,
            "speaker": spk,
            "utt": utt,
            "fold": fold,
            "native_rate": fs,
        }
        rec["band"] = L.band_limit(x, fs)
        d = dump.get((spk, utt))
        if d and d.get("status") == "ok":
            f0 = np.array(d["f0"], float)
            rec["f0_ours"] = {
                "octave_jump": L.octave_jump_rate(f0),
                "low_f0": L.low_f0_rate(f0),
                "n_voiced": int((f0 > 0).sum()),
            }
            if "second" in roles:
                pf = praat_f0(x16)
                rec["f0_praat"] = {
                    "octave_jump": L.octave_jump_rate(pf),
                    "low_f0": L.low_f0_rate(pf),
                    "n_voiced": int((pf > 0).sum()),
                }
                rec["f0_agree"] = L.f0_agreement(f0, pf, d["f0_hop"], 0.01)
                for nm, t in (("ours", f0), ("praat", pf)):
                    v = t[t > 0]
                    rec["f0_praat" if nm == "praat" else "f0_ours"].update(
                        {
                            "median_hz": float(np.median(v)) if len(v) else None,
                            "p90_st": float(np.percentile(L.st(v), 90))
                            if len(v)
                            else None,
                        }
                    )
                ivs = {round(v[1], 4): v for v in d["vowels"]}
                toks = [t for t in d["tokens"] if round(t[1], 4) in ivs]
                pr = praat_formants(
                    x16,
                    d["ceiling"],
                    [(t[0], t[1], ivs[round(t[1], 4)][2]) for t in toks],
                )
                rec["formants"] = [
                    [t[0], t[2], t[3], p[0], p[1], t[5], t[6]] for t, p in zip(toks, pr)
                ]  # label, F1, F2 ours, F1, F2 Praat, d1, d2 ours
                rec["ceiling"] = d["ceiling"]
            for t in d["tokens"]:
                tok_out.write(
                    "\t".join(
                        [spk, utt, fold]
                        + [str(t[0])]
                        + ["nan" if v is None else f"{v:.5g}" for v in t[1:]]
                    )
                    + "\n"
                )
            rec["scale_utt"] = d["scale"]
            if "mfa" in roles:
                os.makedirs(os.path.join(mfa_dir, spk), exist_ok=True)
                import soundfile as sf

                sf.write(
                    os.path.join(mfa_dir, spk, utt + ".wav"),
                    x16,
                    16000,
                    subtype="PCM_16",
                )
                open(os.path.join(mfa_dir, spk, utt + ".lab"), "w").write(
                    texts[(spk, utt)] + "\n"
                )
                json.dump(
                    {"vowels": d["vowels"], "align_mode": d["align_mode"]},
                    open(os.path.join(mfa_dir, spk, utt + ".ours.json"), "w"),
                )
        utt_out.write(json.dumps(rec) + "\n")
    utt_out.close()
    tok_out.close()
    if embs:
        np.savez_compressed(
            os.path.join(a.out, "emb.npz"),
            E=np.array(embs, "float32"),
            keys=np.array(["\t".join(k) for k in emb_keys]),
        )


def praat_pool(a):
    """Praat autocorrelation F0 pooled over the utterances of role `praat` per speaker: median (Hz) of all voiced frames, and of the frames above
    the censoring limit (f0.rs F0_CENSOR_HZ), for the f0-refresh comparison."""
    import audio_lib as L

    per = collections.defaultdict(list)
    for l in open(os.path.join(a.work, "selected.tsv")):
        corpus, spk, utt, fold, roles, wav = l.rstrip("\n").split("\t")
        if "praat" not in roles.split(","):
            continue
        x, fs = read_wav(os.path.join(a.work, wav))
        f = praat_f0(to16k(x, fs))
        per[(corpus, spk)].append(f[f > 0])
    out = {}
    for (c, s_), fs_ in per.items():
        v = np.concatenate(fs_) if fs_ else np.array([])
        out[f"{c}/{s_}"] = {
            "utterances": len(fs_),
            "frames": int(len(v)),
            "median_hz": float(np.median(v)) if len(v) else None,
            "median_above_censor_hz": float(np.median(v[v > 63.57]))
            if (v > 63.57).any()
            else None,
            "share_at_or_below_censor": float(np.mean(v <= 63.57)) if len(v) else None,
        }
    json.dump(out, open(a.out, "w"), indent=1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    for k in ("corpus", "subset", "work", "selection"):
        f.add_argument("--" + k, required=True)
    f.add_argument("--shard", type=int, default=0)
    f.add_argument("--shards", type=int, default=1)
    m = sub.add_parser("measure")
    m.add_argument("--work", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--dump", default="")
    m.add_argument("--embed", action="store_true")
    pp = sub.add_parser("praat-pool")
    pp.add_argument("--work", required=True)
    pp.add_argument("--out", required=True)
    a = ap.parse_args()
    {"fetch": fetch, "measure": measure, "praat-pool": praat_pool}[a.cmd](a)


if __name__ == "__main__":
    main()
