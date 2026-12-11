"""Fetch the subsample of VCTK 0.92 and LibriSpeech test-clean used by the real-voice benchmark.
Speakers are drawn with a fixed seed BEFORE any result is computed; the dev/test split is fixed here.
Usage: python3 fetch.py DATA_DIR      (writes DATA_DIR/{vctk,libri}/... and manifest.json)
VCTK is read by HTTP range requests out of the 11 GB zip (only the chosen files are transferred)."""
import sys, os, json, random, io, tarfile, urllib.request, subprocess
from remotezip import RemoteZip
from concurrent.futures import ThreadPoolExecutor

VCTK_URL = "https://datashare.ed.ac.uk/server/api/core/bitstreams/535f4286-e54c-4038-838c-a02285e32cb2/content"
LIBRI_URL = "https://www.openslr.org/resources/12/test-clean.tar.gz"
SEED = 20261211
N_VCTK_DEV, N_VCTK_TEST = 12, 28   # half female, half male each
N_LIBRI = 32                       # all test, half female
N_SENT = 24                        # utterances per speaker (two disjoint halves of 12)

def pick(rng, spk_gender, n):
    f = sorted(s for s, g in spk_gender.items() if g == "F"); m = sorted(s for s, g in spk_gender.items() if g == "M")
    rng.shuffle(f); rng.shuffle(m)
    return f[: n // 2], m[: n // 2], f[n // 2:], m[n // 2:]

def main(root):
    rng = random.Random(SEED)
    os.makedirs(root, exist_ok=True)
    man = {"seed": SEED, "vctk": {}, "libri": {}}
    # ---- VCTK
    z = RemoteZip(VCTK_URL)
    names = set(i.filename for i in z.infolist())
    info = z.read("speaker-info.txt").decode().splitlines()[1:]
    sg = {}
    for l in info:
        p = l.split()
        if len(p) >= 3:
            s, g = p[0], p[2]
            if f"wav48_silence_trimmed/{s}/{s}_001_mic2.flac" in names and any(n.startswith(f"txt/{s}/") for n in names) and \
               any(n.startswith(f"wav48_silence_trimmed/{s}/") and n.endswith("mic1.flac") for n in names):
                sg[s] = g
    f1, m1, f2, m2 = pick(rng, sg, N_VCTK_DEV + N_VCTK_TEST)
    nd = N_VCTK_DEV // 2
    split = {s: "dev" for s in f1[:nd] + m1[:nd]}
    split.update({s: "test" for s in f1[nd:] + m1[nd:]})
    todo = []
    for s, g in sg.items():
        if s in split:
            ids = sorted(n.split("/")[-1][:-4] for n in names if n.startswith(f"txt/{s}/") and n.endswith(".txt"))
            ids = [i for i in ids if f"wav48_silence_trimmed/{s}/{i}_mic1.flac" in names and f"wav48_silence_trimmed/{s}/{i}_mic2.flac" in names]
            rng.shuffle(ids); ids = sorted(ids[:N_SENT])
            man["vctk"][s] = dict(gender=g, split=split[s], utts=ids)
            os.makedirs(f"{root}/vctk/{s}", exist_ok=True)
            for i in ids:
                for mic in (1, 2):
                    fn = f"{root}/vctk/{s}/{i}_mic{mic}.flac"
                    if not os.path.exists(fn):
                        todo.append((f"wav48_silence_trimmed/{s}/{i}_mic{mic}.flac", fn))
                todo.append((f"txt/{s}/{i}.txt", f"{root}/vctk/{s}/{i}.txt"))
    infos = {i.filename: i for i in z.infolist()}
    import struct, zlib, urllib.request
    def get(a):
        src, dst = a
        if os.path.exists(dst) and os.path.getsize(dst) > 0: return
        i = infos[src]
        req = urllib.request.Request(VCTK_URL, headers={"Range": f"bytes={i.header_offset}-{i.header_offset + 30 + 1024 + i.compress_size}"})
        b = urllib.request.urlopen(req, timeout=120).read()
        nl, el = struct.unpack("<HH", b[26:30])
        d = b[30 + nl + el: 30 + nl + el + i.compress_size]
        d = d if i.compress_type == 0 else zlib.decompress(d, -15)
        open(dst + ".part", "wb").write(d)
        os.replace(dst + ".part", dst)
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(get, todo))
    # ---- LibriSpeech test-clean (whole tar, 346 MB; SPEAKERS.TXT is inside it)
    tgz = f"{root}/test-clean.tar.gz"
    if not os.path.exists(tgz):
        subprocess.check_call(["curl", "-sL", "-o", tgz, LIBRI_URL])
    gender = {}; utts = {}
    with tarfile.open(tgz) as t:
        mem = t.getmembers()
        for m in mem:
            p = m.name.split("/")
            if p[-1] == "SPEAKERS.TXT":
                for l in t.extractfile(m).read().decode().splitlines():
                    q = [x.strip() for x in l.split("|")]
                    if len(q) > 2 and q[0].isdigit():
                        gender[q[0]] = q[1]
            if len(p) == 5 and p[-1].endswith(".trans.txt"):
                for l in t.extractfile(m).read().decode().splitlines():
                    u, _, tx = l.partition(" ")
                    utts.setdefault(u.split("-")[0], {})[u] = (m.name.rsplit("/", 1)[0], tx)
        have = {s: g for s, g in gender.items() if s in utts}
        f1, m1, _, _ = pick(rng, have, N_LIBRI)
        for s in f1 + m1:
            ids = sorted(utts[s]); rng.shuffle(ids); ids = sorted(ids[:N_SENT])
            man["libri"][s] = dict(gender=have[s], split="test", utts=ids)
            os.makedirs(f"{root}/libri/{s}", exist_ok=True)
            for u in ids:
                d, tx = utts[s][u]
                open(f"{root}/libri/{s}/{u}.flac", "wb").write(t.extractfile(f"{d}/{u}.flac").read())
                open(f"{root}/libri/{s}/{u}.txt", "w").write(tx)
    json.dump(man, open(f"{root}/manifest.json", "w"), indent=1)
    print({k: len(v) for k, v in man.items() if isinstance(v, dict)})

if __name__ == "__main__":
    main(sys.argv[1])
