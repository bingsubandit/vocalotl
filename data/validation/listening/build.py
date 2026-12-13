#!/usr/bin/env python3
"""Build the audio of the listening audit (items.v1.json) with the clips v2 recipe (data/clips/build.py): the parts of an item joined
with a 0.3 s gap, two-pass EBU R128 loudnorm (-18 LUFS), mono, Opus in WebM and AAC in MP4 at 24 kbit/s. File name = the item's audio id.

  build.py librispeech --subset S --shard K --shards N --out DIR   extract the items' utterances of one slice of the parquet files
  build.py vctk --out DIR                                          the same for VCTK
  build.py encode --raw RAW_DIR... --out DIR                       join and encode every item, write DIR/listening.json
listening.json is the only index the page reads: {"items": [{"id", "audio"}]}. It has no speaker, label, corpus or group.
"""

import argparse, importlib.util, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "clips_build", os.path.join(HERE, "../../clips/build.py")
)
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


def items():
    return json.load(open(os.path.join(HERE, "items.v1.json")))["items"]


def originals():
    return [i for i in items() if "repeat_of" not in i]


def use_items():
    """Make the clips builder extract the items' utterances: one synthetic clip per speaker, keyed corpus/speaker."""
    B.selection = lambda: {
        "clips": {i["speaker"]: {"parts": i["parts"]} for i in originals()}
    }


def encode_all(a):
    os.makedirs(a.out, exist_ok=True)
    done = {}
    for it in originals():
        paths = []
        for u in it["parts"]:
            hit = [
                f"{d}/raw/{u}.flac"
                for d in a.raw
                if os.path.exists(f"{d}/raw/{u}.flac")
            ]
            if not hit:
                raise SystemExit(f"raw audio missing: {u} ({it['id']})")
            paths.append(hit[0])
        with tempfile.TemporaryDirectory() as t:
            wav = os.path.join(t, "clip.wav")
            B.join_parts(paths, wav)
            done[it["audio"]] = B.encode(
                open(wav, "rb").read(), "wav", it["audio"], a.out
            )
    json.dump(
        {
            "schema": "vocalotl-listening/1",
            "items": [{"id": i["id"], "audio": i["audio"]} for i in items()],
        },
        open(f"{a.out}/listening.json", "w"),
    )
    sizes = {
        f: sum(os.path.getsize(f"{a.out}/{f}/{x}") for x in os.listdir(f"{a.out}/{f}"))
        for f in ("webm", "m4a")
    }
    print(
        len(done),
        "audio files, bytes",
        sizes,
        "; durations",
        sorted(v["dur_s"] for v in done.values())[::10],
    )


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("librispeech")
    p.add_argument("--subset", required=True)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--out", required=True)
    p.set_defaults(f=lambda a: (use_items(), B.librispeech(a)))
    p = sub.add_parser("vctk")
    p.add_argument("--out", required=True)
    p.set_defaults(f=lambda a: (use_items(), B.vctk(a)))
    p = sub.add_parser("encode")
    p.add_argument("--raw", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(f=encode_all)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
