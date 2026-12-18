"""Audio of the live resonance research, one shard of N: python3 bench/live/fetch.py bench/live/speakers.json WORK SHARD/N [--source tar|hf]
Reads LibriSpeech train-clean-360 (CC BY 4.0): `tar` streams the OpenSLR tarball once; `hf` (default) downloads only the Hugging Face parquet
files of openslr/librispeech_asr that hold the shard's speakers (same audio; crates/pipeline/adapters/librispeech.py). Keeps the shard's speakers (every 40 listed speakers, sorted, i % N == SHARD).
Per speaker: one chapter with at least 12 utterances (seeded choice), 12 utterances of it (seeded, then sorted by id): the first 4 are take A
(the saved take), the other 8 take B (the live session). WORLD copies of the first 4 utterances of B as units `<spk>~warp0.90` ... `~f0x1.40`
(bench/real/m3b_fetch.py `world_copies`: CheapTrick envelope warped by alpha with F0 kept; F0 scaled with the envelope kept).
Writes WORK/manifest.tsv (vocalotl-cues format, meta sex=..;chapter=..) and WORK/wav/. No audio leaves the runner."""

import json, os, random, sys, tarfile, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../real"))
from m3b_fetch import to_wav, world_copies, clean  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../crates/pipeline/adapters"))

URL = "https://www.openslr.org/resources/12/train-clean-360.tar.gz"
SEED = 20261218
N_UTT, N_A, N_WORLD = 12, 4, 4


def main():
    lst = json.load(open(sys.argv[1]))
    work = sys.argv[2]
    k, n = map(int, sys.argv[3].split("/"))
    allspk = sorted(lst["sex"])
    mine = {s for i, s in enumerate(allspk) if i % n == k}
    os.makedirs(f"{work}/wav", exist_ok=True)
    raw = f"{work}/raw"
    os.makedirs(raw, exist_ok=True)
    trans = {}

    def keep(spk, ch, utt, flac, text):
        os.makedirs(f"{raw}/{spk}/{ch}", exist_ok=True)
        with open(f"{raw}/{spk}/{ch}/{utt}.flac", "wb") as f:
            f.write(flac)
        trans.setdefault(spk, {}).setdefault(ch, {})[utt] = text

    if "--source" in sys.argv and sys.argv[sys.argv.index("--source") + 1] == "tar":
        r = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "vocalotl-live"}), timeout=600)
        with tarfile.open(fileobj=r, mode="r|gz") as t:
            for m in t:
                p = m.name.split("/")
                if len(p) != 5 or not m.isfile() or p[2] not in mine:
                    continue
                if p[4].endswith(".trans.txt"):
                    for l in t.extractfile(m).read().decode().splitlines():
                        u, _, tx = l.partition(" ")
                        trans.setdefault(p[2], {}).setdefault(p[3], {})[u] = tx
                elif p[4].endswith(".flac"):
                    os.makedirs(f"{raw}/{p[2]}/{p[3]}", exist_ok=True)
                    with open(f"{raw}/{p[2]}/{p[3]}/{p[4]}", "wb") as f:
                        f.write(t.extractfile(m).read())
    else:
        import librispeech as ls

        want = {int(s) for s in mine}
        for path in ls.hf_files("train-clean-360"):
            ids = set(ls.hf_open(path).read(columns=["speaker_id"]).column(0).to_pylist())
            if not ids & want:
                continue
            pf, dest = ls.hf_download(path, raw)
            for g in range(pf.metadata.num_row_groups):
                for row in pf.read_row_group(g).to_pylist():
                    if row["speaker_id"] in want:
                        spk, ch = str(row["speaker_id"]), str(row["chapter_id"])
                        keep(spk, ch, row["id"], row["audio"]["bytes"], row["text"])
            pf.close()
            os.remove(dest)
            print("file", path, sorted(ids & want), flush=True)
    rows, world = [], []
    for s in sorted(mine):
        sex = lst["sex"][s]
        chs = sorted(c for c, u in trans.get(s, {}).items() if len(u) >= N_UTT)
        if not chs:
            print("no chapter", s, flush=True)
            continue
        ch = random.Random(f"{SEED}:{s}").choice(chs)
        ids = sorted(trans[s][ch])
        ids = sorted(random.Random(f"{SEED}:{s}:{ch}").sample(ids, N_UTT))
        for j, u in enumerate(ids):
            rel = f"wav/{clean(s)}_{clean(u)}.wav"
            if not to_wav(open(f"{raw}/{s}/{ch}/{u}.flac", "rb").read(), "flac", os.path.join(work, rel)):
                print("ffmpeg failed", u, flush=True)
                continue
            text = trans[s][ch][u]
            rows.append(("librispeech", clean(s), clean(u), rel, clean(text), f"sex={sex};chapter={ch}"))
            if N_A <= j < N_A + N_WORLD:
                world_copies(os.path.join(work, rel), clean(s), clean(u), work, world, sex, ch, clean(text))
        print("speaker", s, ch, flush=True)
    # base speakers first (A then B in utterance order), then the copies grouped by unit
    world.sort(key=lambda r: (r[1], r[2]))
    with open(f"{work}/manifest.tsv", "w") as f:
        for r in rows + world:
            f.write("\t".join(r) + "\n")
    print(len(rows), "utterances,", len(world), "copies")


if __name__ == "__main__":
    main()
