#!/usr/bin/env python3
"""Build the reference clips (rules in data/clips/README.md). Needs ffmpeg (libopus, aac); LibriSpeech also pyarrow.

  build.py librispeech --subset train-other-500 --shard 0 --shards 8 --out DIR   extract the selected utterances of one slice of the parquet files to DIR/raw/<utt>.flac
  build.py vctk --out DIR                                                         the same for the selected VCTK utterances (zip read by range)
  build.py encode --raw RAW_DIR... --shard K --shards N --out DIR                 join the parts of each clip, encode one hash shard of the speakers
  build.py merge --out DIR PART_DIR...                                            join the encoded shards, write clips.json

Every clip: the parts joined in order with a 0.3 s gap, two-pass EBU R128 loudnorm (I=-18 LUFS, TP=-1.5 dBTP, LRA=11, linear), mono,
then Opus in WebM (24 kbit/s) and AAC-LC in MP4 (24 kbit/s). Files: OUT/webm/<corpus>-<speaker>.webm and OUT/m4a/<corpus>-<speaker>.m4a.
"""

import argparse, json, os, re, subprocess, sys, tempfile, wave, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../crates/pipeline/adapters"))
LOUD = "I=-18:TP=-1.5:LRA=11"
GAP_S = 0.3
KBPS = "24k"


def run(cmd, data=None):
    p = subprocess.run(cmd, input=data, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode()[-500:])
    return p


def encode(audio, ext, base, out):
    """audio: bytes of a FLAC file. Writes OUT/webm/base.webm and OUT/m4a/base.m4a; returns the measured stats."""
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, "in." + ext)
        open(src, "wb").write(audio)
        p = run(
            [
                "ffmpeg",
                "-hide_banner",
                "-nostats",
                "-i",
                src,
                "-af",
                f"loudnorm={LOUD}:print_format=json",
                "-f",
                "null",
                "-",
            ]
        )
        m = json.loads(re.findall(r"\{[^{}]*\}", p.stderr.decode())[-1])
        af = (
            f"loudnorm={LOUD}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000"
        )
        os.makedirs(f"{out}/webm", exist_ok=True)
        os.makedirs(f"{out}/m4a", exist_ok=True)
        common = [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-y",
            "-i",
            src,
            "-af",
            af,
            "-ac",
            "1",
            "-map_metadata",
            "-1",
        ]
        run(
            common
            + [
                "-c:a",
                "libopus",
                "-b:a",
                KBPS,
                "-vbr",
                "on",
                "-application",
                "audio",
                f"{out}/webm/{base}.webm",
            ]
        )
        run(
            common
            + [
                "-c:a",
                "aac",
                "-b:a",
                KBPS,
                "-ar",
                "24000",
                "-movflags",
                "+faststart",
                f"{out}/m4a/{base}.m4a",
            ]
        )
        dur = float(
            run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    f"{out}/webm/{base}.webm",
                ]
            ).stdout
        )
    return {"in_lufs": float(m["input_i"]), "dur_s": round(dur, 2)}


def selection():
    return json.load(open(os.path.join(HERE, "selection.v2.json")))


def librispeech(a):
    import librispeech as lsa  # adapter: hf_files, hf_group, hf_download

    sel = selection()
    want = {
        u
        for k, v in sel["clips"].items()
        if k.startswith("librispeech/")
        for u in v["parts"]
    }
    files = lsa.hf_group(lsa.hf_files(a.subset), a.shard, a.shards)
    os.makedirs(f"{a.out}/raw", exist_ok=True)
    n = 0
    for path in files:
        pf, dest = lsa.hf_download(path, a.out + "/tmp")
        for g in range(pf.metadata.num_row_groups):
            ids = pf.read_row_group(g, columns=["id"]).column(0).to_pylist()
            if not any(i in want for i in ids):
                continue
            for r in pf.read_row_group(g).to_pylist():
                if r["id"] in want:
                    open(f"{a.out}/raw/{r['id']}.flac", "wb").write(r["audio"]["bytes"])
                    n += 1
        pf.close()
        os.remove(dest)
    print(a.subset, a.shard, n, "utterances")


def vctk(a):
    import zipfile, common

    sel = selection()
    z = zipfile.ZipFile(
        common.RangeFile(
            "https://datashare.ed.ac.uk/bitstream/handle/10283/3443/VCTK-Corpus-0.92.zip"
        )
    )
    os.makedirs(f"{a.out}/raw", exist_ok=True)
    n = 0
    for k, v in sel["clips"].items():
        if not k.startswith("vctk/"):
            continue
        spk = k.split("/")[1]
        for utt in v["parts"]:
            open(f"{a.out}/raw/{utt}.flac", "wb").write(
                z.read(f"wav48_silence_trimmed/{spk}/{utt}_mic1.flac")
            )
            n += 1
    print("vctk", n, "utterances")


def to_wav(src, dst):
    run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-y",
            "-i",
            src,
            "-ac",
            "1",
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            dst,
        ]
    )


def join_parts(paths, dst):
    """Concatenate FLAC files to one 48 kHz mono WAV with GAP_S of silence between them (a single file is just converted)."""
    with tempfile.TemporaryDirectory() as t:
        frames = []
        for i, p in enumerate(paths):
            w = os.path.join(t, f"{i}.wav")
            to_wav(p, w)
            with wave.open(w) as f:
                frames.append(f.readframes(f.getnframes()))
        gap = b"\0\0" * round(GAP_S * 48000)
        with wave.open(dst, "wb") as o:
            o.setnchannels(1)
            o.setsampwidth(2)
            o.setframerate(48000)
            o.writeframes(gap.join(frames))


def encode_shard(a):
    sel = selection()["clips"]
    done = {}
    for k, v in sorted(sel.items()):
        if zlib.crc32(k.encode()) % a.shards != a.shard:
            continue
        paths = []
        for u in v["parts"]:
            hit = [
                f"{d}/raw/{u}.flac"
                for d in a.raw
                if os.path.exists(f"{d}/raw/{u}.flac")
            ]
            if not hit:
                raise SystemExit(f"raw audio missing: {u} ({k})")
            paths.append(hit[0])
        with tempfile.TemporaryDirectory() as t:
            wav = os.path.join(t, "clip.wav")
            join_parts(paths, wav)
            c, s = k.split("/")
            done[k] = {
                "parts": v["parts"],
                **encode(open(wav, "rb").read(), "wav", f"{c}-{s}", a.out),
            }
    json.dump(done, open(f"{a.out}/part-encode-{a.shard}.json", "w"))
    print("shard", a.shard, len(done), "clips")


def merge(a):
    clips = {}
    for d in a.parts:
        for f in sorted(os.listdir(d)):
            if f.startswith("part-"):
                j = json.load(open(f"{d}/{f}"))
                clips.update(j)
        for fmt in ("webm", "m4a"):
            if os.path.isdir(f"{d}/{fmt}"):
                os.makedirs(f"{a.out}/{fmt}", exist_ok=True)
                for f in os.listdir(f"{d}/{fmt}"):
                    os.replace(f"{d}/{fmt}/{f}", f"{a.out}/{fmt}/{f}")
    sizes = {
        fmt: sum(
            os.path.getsize(f"{a.out}/{fmt}/{f}") for f in os.listdir(f"{a.out}/{fmt}")
        )
        for fmt in ("webm", "m4a")
    }
    sel = selection()["clips"]
    missing = sorted(set(sel) - set(clips))
    json.dump(
        {
            "schema": "vocalotl-clips/2",
            "n": len(clips),
            "bytes": sizes,
            "loudnorm": LOUD,
            "kbps": KBPS,
            "missing_audio": missing,
            "clips": dict(sorted(clips.items())),
        },
        open(f"{a.out}/clips.json", "w"),
    )
    print(
        len(clips),
        "clips; bytes",
        sizes,
        "; missing audio",
        len(missing),
        missing[:10],
    )
    if missing:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("librispeech")
    p.add_argument("--subset", required=True)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--out", required=True)
    p.set_defaults(f=librispeech)
    p = sub.add_parser("vctk")
    p.add_argument("--out", required=True)
    p.set_defaults(f=vctk)
    p = sub.add_parser("encode")
    p.add_argument("--raw", nargs="+", required=True)
    p.add_argument("--shard", type=int, required=True)
    p.add_argument("--shards", type=int, required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(f=encode_shard)
    p = sub.add_parser("merge")
    p.add_argument("--out", required=True)
    p.add_argument("parts", nargs="+")
    p.set_defaults(f=merge)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
