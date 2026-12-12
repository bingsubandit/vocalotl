#!/usr/bin/env python3
"""LibriSpeech (CC BY 4.0, https://www.openslr.org/12) adapter. Subsets: dev-clean, test-clean, train-clean-100, ...
Sources: `hf` (default): the Hugging Face parquet shards of openslr/librispeech_asr (the same audio, ~480 MB files of about 20 speakers each);
shard k of n is the k-th contiguous group of files, so a job downloads only its own files (plus the few rows of the speaker that
straddles the last file boundary). `tar`: streams the OpenSLR tarball and keeps the speakers with id mod shards == shard (every shard
reads the whole tarball; fine for small subsets only). `--root`: a local LibriSpeech/ folder (tar layout).
Meta: sex (F/M from SPEAKERS.TXT, the corpus authors' label), sex_src, subset. SPEAKERS.TXT is read from the head of the dev-clean tarball
(its names column is never used). Usage: librispeech.py --subset dev-clean --shard 0 --shards 4 --work DIR [--source hf|tar] [--root DIR]"""

import argparse, io, json, os, sys, tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

URL = (
    "https://openslr.elda.org/resources/12/{subset}.tar.gz"
)  # OpenSLR mirror, as crates/align/train/fetch_data.sh


HF = "https://huggingface.co/datasets/openslr/librispeech_asr"
HF_DIR = {
    "dev-clean": "validation.clean",
    "dev-other": "validation.other",
    "test-clean": "test.clean",
    "test-other": "test.other",
    "train-clean-100": "train.clean.100",
    "train-clean-360": "train.clean.360",
    "train-other-500": "train.other.500",
}


def fetch_speakers_txt():
    """SPEAKERS.TXT is the fourth member of every OpenSLR LibriSpeech tarball: read it and stop."""
    resp = common.open_url(URL.format(subset="dev-clean"))
    with tarfile.open(fileobj=resp, mode="r|gz") as tf:
        for m in tf:
            if m.name.endswith("SPEAKERS.TXT"):
                return tf.extractfile(m).read().decode("utf-8", "replace")
    raise RuntimeError("SPEAKERS.TXT not found")


def hf_files(subset):
    d = HF_DIR[subset]
    r = common.open_url(
        f"https://huggingface.co/api/datasets/openslr/librispeech_asr/tree/main/all/{d}"
    )
    names = sorted(x["path"] for x in json.load(r) if x["path"].endswith(".parquet"))
    return names


def hf_group(files, shard, shards):
    """Contiguous group of files of shard k: ceil(n / shards) files each (later shards may be empty)."""
    m = -(-len(files) // shards)
    return files[shard * m : (shard + 1) * m]


def hf_open(path):
    import pyarrow as pa, pyarrow.parquet as pq

    return pq.ParquetFile(
        pa.PythonFile(common.RangeFile(f"{HF}/resolve/main/{path}"), mode="r")
    )


def hf_download(path, work):
    import pyarrow.parquet as pq

    os.makedirs(work, exist_ok=True)
    dest = os.path.join(
        work, os.path.basename(os.path.dirname(path)) + "_" + os.path.basename(path)
    )
    with common.open_url(f"{HF}/resolve/main/{path}") as r, open(dest, "wb") as f:
        while b := r.read(1 << 22):
            f.write(b)
    return pq.ParquetFile(dest), dest


def iter_hf(args):
    """Yields (speaker, chapter, utt id, flac bytes, text) of this shard's files. A speaker split over two files belongs to the shard
    holding its first rows: the shard skips the head speaker of its first file when it equals the last speaker of the previous file,
    and reads the rows of its own last speaker from the next file (only the row groups that contain them)."""
    files = hf_files(args.subset)
    mine = hf_group(files, args.shard, args.shards)
    if not mine:
        return
    i0 = files.index(mine[0])
    skip = None
    if i0 > 0:
        prev = hf_open(files[i0 - 1]).read(columns=["speaker_id"]).column(0).to_pylist()
        head = (
            hf_open(mine[0])
            .read_row_group(0, columns=["speaker_id"])
            .column(0)[0]
            .as_py()
        )
        if prev[-1] == head:
            skip = head
    last = None
    for p in mine:
        pf, dest = hf_download(
            p, args.work
        )  # whole file: one streaming GET (about 20 MB/s) beats block-wise range reads
        for g in range(pf.metadata.num_row_groups):
            t = pf.read_row_group(g)
            for r in t.to_pylist():
                if r["speaker_id"] == skip:
                    continue
                last = r["speaker_id"]
                yield r
        pf.close()
        os.remove(dest)
    i1 = files.index(mine[-1]) + 1
    if i1 < len(files):
        pf = hf_open(files[i1])
        for g in range(pf.metadata.num_row_groups):
            t = pf.read_row_group(g)
            rows = [r for r in t.to_pylist() if r["speaker_id"] == last]
            yield from rows
            if len(rows) < t.num_rows:
                return


def main_hf(args, sex):
    man = common.Manifest(args.work)
    seen, n = [], 0
    for r in iter_hf(args):
        spk = str(r["speaker_id"])
        if spk not in seen[-1:]:
            if spk in seen:
                print(
                    f"warning: speaker {spk} is not contiguous in the parquet files",
                    file=sys.stderr,
                )
            if args.limit_speakers and len(seen) >= args.limit_speakers:
                break
            seen.append(spk)
        man.add(
            "librispeech",
            spk,
            r["id"],
            r["audio"]["bytes"],
            "flac",
            r["text"],
            meta_of(spk, sex, args),
        )
        n += 1
    man.close()
    print(f"{len(set(seen))} speakers, {n} utterances")


def meta_of(spk, sex, args):
    return {"sex": sex.get(spk, "?"), "sex_src": "SPEAKERS.TXT", "subset": args.subset}


def shard_of(spk, shards):
    """Speakers are split by number (speaker ids are integers), so no speaker list is needed while streaming."""
    return int(spk) % shards


def iter_members(args):
    """Yields (speaker, chapter, file name, bytes) for this shard's speakers, plus ('', '', 'SPEAKERS.TXT', bytes).
    From a local root (LibriSpeech/ folder) or by streaming the tarball (nothing else is written to disk)."""
    if args.root:
        spk_txt = open(os.path.join(args.root, "SPEAKERS.TXT"), "rb").read()
        yield "", "", "SPEAKERS.TXT", spk_txt
        base = os.path.join(args.root, args.subset)
        for spk in sorted(os.listdir(base)):
            if shard_of(spk, args.shards) != args.shard:
                continue
            for ch in sorted(os.listdir(os.path.join(base, spk))):
                d = os.path.join(base, spk, ch)
                for fn in sorted(os.listdir(d)):
                    yield spk, ch, fn, open(os.path.join(d, fn), "rb").read()
        return
    resp = common.open_url(URL.format(subset=args.subset))
    with tarfile.open(fileobj=resp, mode="r|gz") as tf:
        for m in tf:
            if not m.isfile():
                continue
            parts = m.name.split("/")  # LibriSpeech/<subset>/<spk>/<chapter>/<file>
            if len(parts) == 2 and parts[1] == "SPEAKERS.TXT":
                yield "", "", "SPEAKERS.TXT", tf.extractfile(m).read()
            elif len(parts) == 5 and shard_of(parts[2], args.shards) == args.shard:
                yield parts[2], parts[3], parts[4], tf.extractfile(m).read()


def parse_speakers(txt):
    """SPEAKERS.TXT: 'ID | SEX | SUBSET | MINUTES | NAME'."""
    out = {}
    for l in txt.splitlines():
        if l.startswith(";") or "|" not in l:
            continue
        f = [x.strip() for x in l.split("|")]
        out[f[0]] = f[1]
    return out


def main():
    ap = common.add_common_args(argparse.ArgumentParser())
    ap.add_argument("--source", choices=["hf", "tar"], default="hf")
    args = ap.parse_args()
    if args.source == "hf" and not args.root:
        main_hf(args, parse_speakers(fetch_speakers_txt()))
        return
    sex, trans, pending = {}, {}, {}
    # The shard's audio is held in memory until the stream ends (SPEAKERS.TXT may come late): use enough shards that a shard fits.
    for spk, ch, name, data in iter_members(args):
        if name == "SPEAKERS.TXT":
            sex = parse_speakers(data.decode("utf-8", "replace"))
        elif name.endswith(".trans.txt"):
            trans[(spk, ch)] = dict(
                l.split(" ", 1) for l in data.decode("utf-8").splitlines() if " " in l
            )
        elif name.endswith(".flac"):
            pending.setdefault(spk, {}).setdefault(ch, []).append((name[:-5], data))
    keep = common.pick_speakers(pending.keys(), 0, 1, args.limit_speakers)
    man = common.Manifest(args.work)
    for spk in keep:
        for ch, items in sorted(pending[spk].items()):
            t = trans.get((spk, ch), {})
            for utt, data in sorted(items):
                if utt in t:
                    man.add(
                        "librispeech",
                        spk,
                        utt,
                        data,
                        "flac",
                        t[utt],
                        meta_of(spk, sex, args),
                    )
    man.close()


if __name__ == "__main__":
    main()
