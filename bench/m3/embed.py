#!/usr/bin/env python3
"""Per-speaker ECAPA-TDNN embeddings for the M3 challenger (bench/m3/EMBEDDINGS.md).

Usage: python3 -I bench/m3/embed.py --manifest work/manifest.tsv --out out/emb.jsonl [--max-utts 20] [--model-dir DIR]

Reads the manifest the corpus adapters write (corpus, speaker, utt, wav, transcript, meta; tab separated; wav relative to the manifest).
The `speaker` column is already the key of the cue tables (Common Voice: first 16 hex digits of sha256(client_id), made by the adapter),
so it is copied verbatim and no raw id is ever read. Per speaker: the (at most) N utterances with the smallest sha256 of the utterance id
(never chosen by audio quality), 16 kHz mono, one embedding each from speechbrain/spkrec-ecapa-voxceleb (CPU), L2-normalised, averaged.
Output JSONL, sorted by speaker: {"corpus","speaker","n_utts","embedding"} with 192 floats at 5 decimals. No audio, transcript or metadata.
A side file OUT.meta.json holds versions and counts (no speaker ids). Only numpy is needed to import this module; torch is loaded on use.
"""

import argparse, hashlib, json, os, sys, wave

DIM = 192
MODEL = "speechbrain/spkrec-ecapa-voxceleb"
MODEL_REVISION = "0f99f2d0ebe89ac095bcc5903c4dd8f72b367286"  # Hugging Face commit of the model repository (2025-02-18)
SR = 16000
MIN_S = 1.0  # shorter utterances are skipped (the next one in hash order takes the place)
MAX_S = 30.0  # longer ones are cut to their first 30 s (CPU time; LibriSpeech utterances reach 35 s)


def utt_key(utt):
    return hashlib.sha256(utt.encode("utf-8")).hexdigest()


def select_utts(utts, n):
    """The utterance ids of one speaker in selection order: smallest sha256 of the id first (ties by id). The caller takes the first N
    that can be read, so a failed or too short utterance is replaced by the next one."""
    return sorted(set(utts), key=lambda u: (utt_key(u), u))[: n if n > 0 else None]


def read_manifest(path):
    """{(corpus, speaker): [(utt, wav path)]} in manifest order."""
    base = os.path.dirname(os.path.abspath(path))
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 4:
                continue
            out.setdefault((p[0], p[1]), []).append((p[2], os.path.join(base, p[3])))
    return out


def read_wav(path):
    """Mono float32 samples and the sampling rate of a 16-bit PCM WAV (what the adapters write)."""
    import numpy as np

    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("not 16-bit PCM")
        ch, sr, raw = w.getnchannels(), w.getframerate(), w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def mean_unit(vectors):
    """Mean of the L2-normalised vectors (not normalised again)."""
    import numpy as np

    v = np.asarray(vectors, dtype="float64")
    v = v / np.linalg.norm(v, axis=1, keepdims=True)
    return v.mean(axis=0)


def make_line(corpus, speaker, n_utts, emb):
    if len(emb) != DIM:
        raise ValueError("embedding has %d values, expected %d" % (len(emb), DIM))
    return json.dumps(
        {"corpus": corpus, "speaker": speaker, "n_utts": n_utts, "embedding": [round(float(x), 5) for x in emb]},
        separators=(",", ":"),
    )


def load_model(model_dir=None):
    """The pinned model on CPU. model_dir (or the Hugging Face cache) is filled by snapshot_download at MODEL_REVISION."""
    import torch
    from huggingface_hub import snapshot_download
    from speechbrain.inference.speaker import EncoderClassifier

    torch.set_num_threads(os.cpu_count() or 1)
    src = snapshot_download(MODEL, revision=MODEL_REVISION, local_dir=model_dir)
    return EncoderClassifier.from_hparams(source=src, savedir=os.path.join(model_dir or src, "sb"), run_opts={"device": "cpu"})


def embed_file(clf, path):
    """One 192-vector from one WAV file, or None when it is unreadable or shorter than MIN_S."""
    import torch
    import torchaudio.functional as AF

    try:
        x, sr = read_wav(path)
    except Exception as e:  # noqa: BLE001
        print("skip %s: %s" % (os.path.basename(path), e), file=sys.stderr)
        return None
    t = torch.from_numpy(x)
    if sr != SR:
        t = AF.resample(t, sr, SR)
    if t.numel() < MIN_S * SR:
        return None
    t = t[: int(MAX_S * SR)]
    with torch.no_grad():
        return clf.encode_batch(t.unsqueeze(0)).reshape(-1).numpy()


def run(manifest, out, max_utts=20, embed=None, model_dir=None):
    """Writes OUT and OUT.meta.json. `embed(path) -> vector or None` replaces the model (tests)."""
    if embed is None:
        clf = load_model(model_dir)
        embed = lambda p: embed_file(clf, p)  # noqa: E731
    spk = read_manifest(manifest)
    lines, skipped, utts = [], 0, 0
    for (corpus, speaker) in sorted(spk, key=lambda k: (k[1], k[0])):
        paths = dict(spk[(corpus, speaker)])
        vecs = []
        for u in select_utts(paths, 0):  # all, in selection order; stop at N readable ones
            if len(vecs) >= max_utts:
                break
            v = embed(paths[u])
            if v is not None:
                vecs.append(v)
        if not vecs:
            skipped += 1
            print("no usable utterance for one speaker of %s" % corpus, file=sys.stderr)
            continue
        utts += len(vecs)
        lines.append(make_line(corpus, speaker, len(vecs), mean_unit(vecs)))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write("".join(l + "\n" for l in lines))
    meta = {"model": MODEL, "model_revision": MODEL_REVISION, "max_utts": max_utts, "min_s": MIN_S, "max_s": MAX_S, "sr": SR,
            "speakers": len(lines), "speakers_without_embedding": skipped, "utterances_embedded": utts}
    try:
        import speechbrain, torch, torchaudio

        meta.update(speechbrain=speechbrain.__version__, torch=torch.__version__, torchaudio=torchaudio.__version__)
    except ImportError:
        pass
    with open(out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    print("embeddings: %d speakers, %d utterances -> %s" % (len(lines), utts, out))
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-utts", type=int, default=20)
    ap.add_argument("--model-dir", default=None, help="where the model files are stored (default: Hugging Face cache)")
    a = ap.parse_args()
    run(a.manifest, a.out, a.max_utts, model_dir=a.model_dir)


if __name__ == "__main__":
    main()
