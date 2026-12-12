"""Fetch the fresh real test set listed in test_list.json (VCTK by HTTP range requests, LibriSpeech dev-clean from the tarball).
Writes DATA/{vctk,libri}/... and DATA/manifest.json in the schema of spikes/formants-real (so its align.py can be reused).
   python3 fetch_test.py test_list.json DATA"""

import json, os, random, struct, subprocess, sys, tarfile, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor
from remotezip import RemoteZip

VCTK_URL = "https://datashare.ed.ac.uk/server/api/core/bitstreams/535f4286-e54c-4038-838c-a02285e32cb2/content"
LIBRI_SUBSET = "dev-clean"  # v2 list: "test-other"
LIBRI_URL = "https://www.openslr.org/resources/12/%s.tar.gz"
N_SENT = 24

lst = json.load(open(sys.argv[1]))
root = sys.argv[2]
LK = "libri_test_other" if "libri_test_other" in lst else "libri_dev_clean"
if LK == "libri_test_other":
    LIBRI_SUBSET = "test-other"
os.makedirs(root, exist_ok=True)
man = {"seed": lst["seed"], "vctk": {}, "libri": {}}
z = RemoteZip(VCTK_URL)
infos = {i.filename: i for i in z.infolist()}
todo = []
for s, d in lst["vctk"].items():
    man["vctk"][s] = dict(gender=d["gender"], split="test", utts=d["utts"])
    os.makedirs(f"{root}/vctk/{s}", exist_ok=True)
    for i in d["utts"]:
        todo.append(
            (
                f"wav48_silence_trimmed/{s}/{i}_mic1.flac",
                f"{root}/vctk/{s}/{i}_mic1.flac",
            )
        )
        todo.append((f"txt/{s}/{i}.txt", f"{root}/vctk/{s}/{i}.txt"))


def get(a):
    src, dst = a
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return
    i = infos[src]
    req = urllib.request.Request(
        VCTK_URL,
        headers={
            "Range": f"bytes={i.header_offset}-{i.header_offset + 30 + 1024 + i.compress_size}"
        },
    )
    b = urllib.request.urlopen(req, timeout=120).read()
    nl, el = struct.unpack("<HH", b[26:30])
    d = b[30 + nl + el : 30 + nl + el + i.compress_size]
    d = d if i.compress_type == 0 else zlib.decompress(d, -15)
    open(dst + ".part", "wb").write(d)
    os.replace(dst + ".part", dst)


with ThreadPoolExecutor(16) as ex:
    list(ex.map(get, todo))
tgz = f"{root}/{LIBRI_SUBSET}.tar.gz"
if not os.path.exists(tgz):
    subprocess.check_call(["curl", "-sL", "-o", tgz, LIBRI_URL % LIBRI_SUBSET])
utts = {}
with tarfile.open(tgz) as t:
    mem = t.getmembers()
    for m in mem:
        p = m.name.split("/")
        if len(p) == 5 and p[-1].endswith(".trans.txt") and p[2] in lst[LK]:
            for l in t.extractfile(m).read().decode().splitlines():
                u, _, tx = l.partition(" ")
                utts.setdefault(p[2], {})[u] = (m.name.rsplit("/", 1)[0], tx)
    rng = random.Random(lst["seed"])
    for s in sorted(lst[LK]):
        ids = sorted(utts[s])
        rng.shuffle(ids)
        ids = sorted(ids[:N_SENT])
        man["libri"][s] = dict(gender=lst[LK][s]["gender"], split="test", utts=ids)
        os.makedirs(f"{root}/libri/{s}", exist_ok=True)
        for u in ids:
            d, tx = utts[s][u]
            open(f"{root}/libri/{s}/{u}.flac", "wb").write(
                t.extractfile(f"{d}/{u}.flac").read()
            )
            open(f"{root}/libri/{s}/{u}.txt", "w").write(tx)
json.dump(man, open(f"{root}/manifest.json", "w"), indent=1)
print({k: len(v) for k, v in man.items() if isinstance(v, dict)})
