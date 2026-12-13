#!/usr/bin/env python3
"""Label-free split-integrity and channel checks of Common Voice, in ONE job (workflow cv-validate.yml), straight from the private releases.
Usage: cv_validate.py OUT.json --speakers SPLIT.json --datasets slug1,slug2,... [--per-speaker 4] [--limit-speakers N] [--work DIR]
Why one job: ECAPA embeddings of Common Voice speakers must not leave the job (biometric-like derived data of people who agreed not to be identified; the
MDC terms), so duplicates are found inside it and only pairs of hashed speaker ids with their cosine, and per-speaker band-limit counts, are written. No audio,
no embeddings, no cue values are read or written; the split file is used only to know which speaker ids exist (test-fold speakers are included on purpose: the
duplicate check is how test leakage is found, as in data/validation/README.md for LibriSpeech and VCTK).
Method (same as the LibriSpeech/VCTK check): ECAPA-TDNN (speechbrain/spkrec-ecapa-voxceleb), 4 clips per speaker by smallest sha256 of the clip file name (never by
quality), two halves of 2 clips; genuine score = cosine of the two half-means of one speaker, impostor = random pairs of different speakers; threshold = Bayes point of the
Gaussian fits (audio_lib.genuine_impostor_threshold); a pair is a duplicate candidate when the cosine of the two speaker means is at least the threshold. Band limit: audio_lib.band_limit
on the native-rate decoded clip."""

import argparse, collections, hashlib, io, json, os, subprocess, sys, tarfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
import audio_lib as L
import commonvoice as cv


def to16k(x, fs):
    from math import gcd

    from scipy.signal import resample_poly

    if fs == 16000:
        return x
    g = gcd(16000, fs)
    return resample_poly(x, 16000 // g, fs // g).astype("float32")


def decode(mp3):
    """Native-rate mono float32 and its rate (ffmpeg through a pipe, WAV out)."""
    import soundfile as sf

    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-f", "wav", "pipe:1"],
        input=mp3,
        capture_output=True,
    )
    if r.returncode:
        return None, 0
    x, fs = sf.read(io.BytesIO(r.stdout), dtype="float32")
    return x, fs


def samples(slug, wanted, per, args):
    """Yields (sid, clip name, mp3 bytes) for the wanted speakers of one dataset: `per` clips each, the smallest sha256 of the clip file name."""
    tables, plan = {}, None
    with tarfile.open(fileobj=cv.open_archive(slug, args), mode="r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if m.isfile() and base in cv.TABLES:
                tables[base] = tf.extractfile(m).read()
            elif m.isfile() and "/clips/" in "/" + m.name:
                if plan is None:
                    rows = [
                        r
                        for t, d in sorted(tables.items())
                        if t != "clip_durations.tsv"
                        for r in cv.read_tsv(d)
                    ]
                    info, drop = cv.select_speakers(rows, None, 0)
                    print(
                        slug,
                        "conflicting-gender client_ids (label changes between clips):",
                        drop["label_changes"],
                        "undeclared:",
                        drop["undeclared"],
                        "speakers with a label:",
                        len(info),
                    )
                    plan = {}
                    for cid, i in info.items():
                        s = cv.sid(cid)
                        if s in wanted:
                            for r in sorted(
                                i["clips"], key=lambda r: cv.clip_key(r["path"])
                            )[:per]:
                                plan[os.path.basename(r["path"])] = s
                    args.conflicts[slug] = drop["label_changes"]
                p = os.path.basename(m.name)
                if p in plan:
                    yield plan[p], p, tf.extractfile(m).read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--speakers", required=True)
    ap.add_argument("--datasets", required=True)
    ap.add_argument("--per-speaker", type=int, default=4)
    ap.add_argument("--limit-speakers", type=int, default=0)
    ap.add_argument("--work", default="cvval-work")
    ap.add_argument("--release-repo", default="bingsubandit/vocalotl-data")
    a = ap.parse_args()
    a.conflicts = {}
    import torch
    from speechbrain.inference.speaker import EncoderClassifier

    wanted = sorted(
        {
            s["speaker"]
            for s in json.load(open(a.speakers))["speakers"]
            if s["corpus"] == "commonvoice"
        }
    )
    if a.limit_speakers:
        wanted = wanted[: a.limit_speakers]
    wanted = set(wanted)
    enc = EncoderClassifier.from_hparams(
        source="speechbrain/spkrec-ecapa-voxceleb",
        savedir=os.path.join(a.work, "ecapa"),
        run_opts={"device": "cpu"},
    )
    torch.set_num_threads(os.cpu_count() or 1)
    emb = collections.defaultdict(
        list
    )  # sid -> [(clip, unit vector)]; kept in memory only
    band = collections.defaultdict(lambda: {"clips": 0, "limited": 0, "cutoffs": []})
    seen_in = {}
    for slug in a.datasets.split(","):
        n = 0
        for s, p, mp3 in samples(slug, wanted, a.per_speaker, a):
            x, fs = decode(mp3)
            if x is None or len(x) < fs:  # under 1 s: not usable for either check
                continue
            b = L.band_limit(x, fs)
            band[s]["clips"] += 1
            band[s]["limited"] += int(b["band_limited"])
            if b["cutoff_hz"]:
                band[s]["cutoffs"].append(b["cutoff_hz"])
            x16 = to16k(x, fs)
            with torch.no_grad():
                e = (
                    enc.encode_batch(torch.from_numpy(x16[: 16000 * 15])[None])
                    .squeeze()
                    .numpy()
                )
            emb[s].append((p, e / np.linalg.norm(e)))
            seen_in.setdefault(s, slug)
            n += 1
        print(slug, "clips embedded:", n, flush=True)
    ids = sorted(s for s in emb if len(emb[s]) >= 2)
    mean = lambda es: L.unit(np.mean([e for _, e in es], 0))
    halves = {}
    for s in ids:
        es = sorted(emb[s], key=lambda t: hashlib.sha256(t[0].encode()).hexdigest())
        halves[s] = (mean(es[0::2]), mean(es[1::2]))
    gen = np.array([float(halves[s][0] @ halves[s][1]) for s in ids])
    M = np.stack([mean(emb[s]) for s in ids])
    rng = np.random.default_rng(20261213)
    i = rng.integers(0, len(ids), 200000)
    j = rng.integers(0, len(ids), 200000)
    k = i != j
    imp = np.sum(
        np.stack([halves[ids[a_]][0] for a_ in i[k]])
        * np.stack([halves[ids[b_]][1] for b_ in j[k]]),
        1,
    )
    thr = L.genuine_impostor_threshold(gen, imp)
    pairs = []
    for lo in range(0, len(ids), 2000):
        C = M[lo : lo + 2000] @ M.T
        for r, c in zip(*np.where(C >= min(thr, 0.758))):
            if lo + r < c:
                pairs.append([ids[lo + r], ids[c], round(float(C[r, c]), 4)])
    res = {
        "speakers_embedded": len(ids),
        "genuine": {"n": len(gen), "mean": float(gen.mean()), "sd": float(gen.std())},
        "impostor": {
            "n": int(k.sum()),
            "mean": float(imp.mean()),
            "sd": float(imp.std()),
        },
        "threshold_bayes": thr,
        "threshold_fixed_librispeech_vctk": 0.758,
        "pairs_at_threshold": [p for p in pairs if p[2] >= thr],
        "pairs_at_0.758": [p for p in pairs if p[2] >= 0.758],
        "conflicting_gender_client_ids_by_dataset": a.conflicts,
        "dataset_of_speaker": seen_in,
        "band": {
            s: {
                "clips": b["clips"],
                "limited": b["limited"],
                "min_cutoff_hz": min(b["cutoffs"]) if b["cutoffs"] else None,
            }
            for s, b in sorted(band.items())
        },
    }
    json.dump(res, open(a.out, "w"))
    print(
        json.dumps(
            {
                k_: v
                for k_, v in res.items()
                if k_ in ("speakers_embedded", "genuine", "impostor", "threshold_bayes")
            }
        )
    )
    print(
        "pairs at Bayes threshold:",
        len(res["pairs_at_threshold"]),
        "at 0.758:",
        len(res["pairs_at_0.758"]),
    )


if __name__ == "__main__":
    main()
