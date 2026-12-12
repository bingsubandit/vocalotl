"""Fetch the real dev audio of the M3b round into a vocalotl-cues style manifest (manifest.tsv + wav/), one shard of N.
   python3 m3b_fetch.py m3b_dev_list.json WORK SHARD/N [--utts 24] [--per-chapter 8] [--chapters 3] [--world]
VCTK: first N utterances (seeded shuffle) of mic1 by HTTP range reads of the 11 GB zip.  LibriSpeech: the speaker's first 3 chapters, 8 utterances
each (seeded), from the OpenSLR subset tarball.  Manifest meta: sex, chapter.  --world (speakers of the list's `world` group, first 12 utterances):
WORLD copies `<spk>~warp0.90` ... `~f0x1.40` as in bench/real/real_features.py (CheapTrick envelope warp by alpha with F0 kept; F0 scaled with the envelope kept)."""

import json, os, random, struct, subprocess, sys, tarfile, urllib.request, zlib, hashlib
from concurrent.futures import ThreadPoolExecutor

VCTK_URL = "https://datashare.ed.ac.uk/server/api/core/bitstreams/535f4286-e54c-4038-838c-a02285e32cb2/content"
LIBRI_URL = "https://www.openslr.org/resources/12/%s.tar.gz"
SEED = 20261215
WARPS = [0.90, 0.95, 1.05, 1.10]
F0X = [0.70, 1.40]


def clean(s):
    return (
        str(s)
        .replace("\t", " ")
        .replace("\n", " ")
        .replace(";", ",")
        .replace("=", ":")
        .strip()
    )


def to_wav(src_bytes, ext, dst):
    r = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            ext,
            "-i",
            "pipe:0",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            dst,
        ],
        input=src_bytes,
        capture_output=True,
    )
    return r.returncode == 0


def world_copies(wav, spk, utt, work, rows, sex, chapter, text):
    import numpy as np, pyworld as pw, soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly

    x, fs = sf.read(wav, dtype="float64")
    if x.ndim > 1:
        x = x.mean(1)
    if fs != 16000:
        g = gcd(int(fs), 16000)
        x = resample_poly(x, 16000 // g, int(fs) // g)
    fs = 16000
    f0, t = pw.dio(x, fs, f0_floor=60, f0_ceil=500)
    f0 = pw.stonemask(x, f0, t, fs)
    sp = pw.cheaptrick(x, f0, t, fs)
    ap = pw.d4c(x, f0, t, fs)
    nb = sp.shape[1]
    fr = np.arange(nb) / (nb - 1) * fs / 2
    outs = {}
    for a in WARPS:
        spw = np.array([np.interp(fr / a, fr, row) for row in sp])
        outs[f"warp{a:.2f}"] = pw.synthesize(f0, spw, ap, fs)[: len(x)]
    for r in F0X:
        outs[f"f0x{r:.2f}"] = pw.synthesize(f0 * r, sp, ap, fs)[: len(x)]
    for var, y in outs.items():
        rel = f"wav/{spk}~{var}_{utt}.wav"
        sf.write(os.path.join(work, rel), np.clip(y, -1, 1), fs, subtype="PCM_16")
        rows.append(
            (("world", f"{spk}~{var}", utt, rel, text, f"sex={sex};chapter={chapter}"))
        )


def main():
    lst = json.load(open(sys.argv[1]))
    work = sys.argv[2]
    k, n = map(int, sys.argv[3].split("/"))
    a = sys.argv
    n_utt = int(a[a.index("--utts") + 1]) if "--utts" in a else 24
    per_ch = int(a[a.index("--per-chapter") + 1]) if "--per-chapter" in a else 8
    n_ch = int(a[a.index("--chapters") + 1]) if "--chapters" in a else 3
    os.makedirs(f"{work}/wav", exist_ok=True)
    allspk = sorted(lst["vctk"]) + sorted(lst["libri"])
    mine = {s for i, s in enumerate(allspk) if i % n == k}
    rows = []

    def add(corpus, spk, utt, audio, ext, text, chapter):
        rel = f"wav/{clean(spk)}_{clean(utt)}.wav"
        if to_wav(audio, ext, os.path.join(work, rel)):
            rows.append(
                (
                    corpus,
                    clean(spk),
                    clean(utt),
                    rel,
                    clean(text),
                    f"sex={lst['sex'].get(spk, '?')};chapter={chapter}",
                )
            )
            if (
                spk in lst["world"]
                and "--world" in a
                and sum(1 for r in rows if r[1] == clean(spk) and r[0] != "world") <= 12
            ):
                world_copies(
                    os.path.join(work, rel),
                    clean(spk),
                    clean(utt),
                    work,
                    rows,
                    lst["sex"].get(spk, "?"),
                    chapter,
                    text,
                )

    # ---- VCTK
    vs = [s for s in sorted(lst["vctk"]) if s in mine]
    if vs:
        from remotezip import RemoteZip

        z = RemoteZip(VCTK_URL)
        infos = {i.filename: i for i in z.infolist()}

        def get(name):
            i = infos[name]
            req = urllib.request.Request(
                VCTK_URL,
                headers={
                    "Range": f"bytes={i.header_offset}-{i.header_offset + 30 + 1024 + i.compress_size}"
                },
            )
            b = urllib.request.urlopen(req, timeout=120).read()
            nl, el = struct.unpack("<HH", b[26:30])
            d = b[30 + nl + el : 30 + nl + el + i.compress_size]
            return d if i.compress_type == 0 else zlib.decompress(d, -15)

        for s in vs:
            ids = sorted(
                x.split("/")[-1][:-4]
                for x in infos
                if x.startswith(f"txt/{s}/")
                and x.endswith(".txt")
                and f"wav48_silence_trimmed/{s}/{x.split('/')[-1][:-4]}_mic1.flac"
                in infos
            )
            random.Random(f"{SEED}:{s}").shuffle(ids)
            ids = sorted(ids[:n_utt])
            with ThreadPoolExecutor(8) as ex:
                aud = list(
                    ex.map(
                        lambda i: (
                            get(f"wav48_silence_trimmed/{s}/{i}_mic1.flac"),
                            get(f"txt/{s}/{i}.txt"),
                        ),
                        ids,
                    )
                )
            for i, (fl, tx) in zip(ids, aud):
                add("vctk", s, i, fl, "flac", tx.decode("utf-8", "replace"), 0)
            print("vctk", s, len(ids), flush=True)
    # ---- LibriSpeech
    only = a[a.index("--only-subset") + 1] if "--only-subset" in a else None
    fixed = lst.get("chapters", {})
    for sub in sorted(set(lst["libri"].values())):
        if only and sub != only:
            continue
        want = {s for s, x in lst["libri"].items() if x == sub and s in mine}
        if not want:
            continue
        if fixed:
            # test list: the listed chapters (first 3), the first 8 utterances of each seen in the tarball; streamed (the training subsets are 20-30 GB)
            chs = {s: sorted(fixed[s])[:n_ch] for s in want}
            got, trans, cnt = {}, {}, {}
            r = urllib.request.urlopen(urllib.request.Request(LIBRI_URL % sub, headers={"User-Agent": "vocalotl-m3b"}), timeout=300)
            with tarfile.open(fileobj=r, mode="r|gz") as t:
                for m in t:
                    p = m.name.split("/")
                    if len(p) != 5 or not m.isfile() or p[2] not in want or p[3] not in chs[p[2]]:
                        continue
                    if p[4].endswith(".trans.txt"):
                        for l in t.extractfile(m).read().decode().splitlines():
                            u, _, tx = l.partition(" ")
                            trans.setdefault((p[2], p[3]), {})[u] = tx
                    elif p[4].endswith(".flac"):
                        key = (p[2], p[3])
                        if cnt.get(key, 0) < per_ch:
                            cnt[key] = cnt.get(key, 0) + 1
                            got.setdefault(key, []).append((p[4][:-5], t.extractfile(m).read()))
            for (s, ch), items in sorted(got.items()):
                for u, b in sorted(items):
                    add("librispeech", s, u, b, "flac", trans.get((s, ch), {}).get(u, ""), ch)
            print("libri test", sub, len(got), "chapters", flush=True)
            continue
        tgz = f"{work}/{sub}.tar.gz"
        subprocess.check_call(
            ["curl", "-sL", "--retry", "5", "-o", tgz, LIBRI_URL % sub]
        )
        with tarfile.open(tgz) as t:
            trans = {}
            for m in t.getmembers():
                p = m.name.split("/")
                if len(p) == 5 and p[-1].endswith(".trans.txt") and p[2] in want:
                    for l in t.extractfile(m).read().decode().splitlines():
                        u, _, tx = l.partition(" ")
                        trans.setdefault(p[2], {}).setdefault(p[3], {})[u] = tx
            for s in sorted(want):
                chs = sorted(trans.get(s, {}))
                chs = sorted(
                    random.Random(f"{SEED}:{s}").sample(chs, min(n_ch, len(chs)))
                )
                for ch in chs:
                    ids = sorted(trans[s][ch])
                    random.Random(f"{SEED}:{s}:{ch}").shuffle(ids)
                    for u in sorted(ids[:per_ch]):
                        add(
                            "librispeech",
                            s,
                            u,
                            t.extractfile(
                                f"LibriSpeech/{sub}/{s}/{ch}/{u}.flac"
                            ).read(),
                            "flac",
                            trans[s][ch][u],
                            ch,
                        )
                print("libri", s, len(chs), flush=True)
        os.remove(tgz)
    with open(f"{work}/manifest.tsv", "w") as f:
        for r in rows:
            f.write("\t".join(r) + "\n")
    print(len(rows), "utterances")


if __name__ == "__main__":
    main()
