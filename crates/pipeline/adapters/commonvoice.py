#!/usr/bin/env python3
"""Common Voice Scripted Speech 27.0, English (CC0; Mozilla Data Collective, https://datacollective.mozillafoundation.org) adapter.
Speakers (client_id) are kept when they declared a gender label (female_feminine, male_masculine or another self-described category;
undeclared and do_not_wish_to_say are dropped), the label is the same on every clip, and their validated clips total at least 60 s.
Meta: sex (F for female_feminine, M for male_masculine, O for every other category), gender_cv (the raw category), sex_src
(commonvoice_self_report), age, accents. The class densities of the model use only F and M; the O speakers are kept for the descriptive checks.
Speaker ids are the first 16 hex digits of sha256(client_id) (the raw client_id is a hash of a device id and is not written out).

Two sources (needs ffmpeg):
  --root DIR   an extracted release folder (validated.tsv, clip_durations.tsv, clips/); how the tests run.
  (default)    download through the MDC API with the key in the environment variable MDC_API_KEY (never printed or logged):
               the archive is streamed (r|gz) and only this shard's speakers are kept. The metadata tables must come before the clips in
               the archive; if they do not, the adapter stops with a message (the layout of the real archive was not seen: no key existed
               when this was written, so the API route is UNTESTED against the real service).
Usage: commonvoice.py --subset en --shard 0 --shards 40 --work DIR [--root DIR] [--min-seconds 60]"""

import argparse, csv, hashlib, io, json, os, sys, tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

API = "https://datacollective.mozillafoundation.org/api"
DATASET_ID = os.environ.get(
    "MDC_DATASET_ID", ""
)  # id of "Common Voice Scripted Speech 27.0 - English" (set once known)
UNDECLARED = {
    "",
    "do_not_wish_to_say",
    "do not wish to say",
    "undeclared",
    "other_unspecified",
}
FMT = {"mp3": "mp3", "wav": "wav", "flac": "flac", "ogg": "ogg"}


def sid(client_id):
    return hashlib.sha256(client_id.encode()).hexdigest()[:16]


def sex_code(cat):
    return {"female_feminine": "F", "male_masculine": "M"}.get(cat, "O")


def read_tsv(data):
    return list(
        csv.DictReader(
            io.StringIO(data.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE
        )
    )


def select_speakers(rows, durations, min_seconds=60.0):
    """rows: validated.tsv rows; durations: {clip path: seconds}. Returns {client_id: {label, age, accents, seconds, clips}} for the
    qualifying speakers, and a dict of drop counts by reason."""
    by = {}
    for r in rows:
        by.setdefault(r["client_id"], []).append(r)
    keep, drop = {}, {"undeclared": 0, "label_changes": 0, "under_min_seconds": 0}
    for cid, rs in by.items():
        labels = {(r.get("gender") or "").strip() for r in rs}
        if len(labels) > 1:
            drop["label_changes"] += 1
            continue
        lab = labels.pop()
        if lab.lower() in UNDECLARED:
            drop["undeclared"] += 1
            continue
        secs = sum(durations.get(r["path"], 0.0) for r in rs)
        if secs < min_seconds:
            drop["under_min_seconds"] += 1
            continue
        keep[cid] = {
            "label": lab,
            "age": (rs[0].get("age") or "").strip(),
            "accents": (rs[0].get("accents") or "").strip(),
            "seconds": secs,
            "clips": rs,
        }
    return keep, drop


def read_durations(data):
    """clip_durations.tsv: columns clip, duration[ms]."""
    out = {}
    for r in read_tsv(data):
        k = r.get("clip") or r.get("path")
        v = r.get("duration[ms]") or r.get("duration_ms") or r.get("duration")
        if k and v:
            out[k] = float(v) / 1000.0
    return out


def emit(man, spk_info, shard, shards, limit, get_clip):
    ids = {sid(c): c for c in spk_info}
    chosen = common.pick_speakers(ids.keys(), shard, shards, limit)
    for s in chosen:
        info = spk_info[ids[s]]
        meta = {
            "sex": sex_code(info["label"]),
            "gender_cv": info["label"],
            "sex_src": "commonvoice_self_report",
            "age": info["age"],
            "accents": info["accents"],
        }
        for r in sorted(info["clips"], key=lambda r: r["path"]):
            ext = r["path"].rsplit(".", 1)[-1].lower()
            man.add(
                "commonvoice",
                s,
                os.path.splitext(os.path.basename(r["path"]))[0],
                get_clip(r["path"]),
                FMT.get(ext, ext),
                r["sentence"],
                meta,
            )
    return chosen


def api_stream(key, dataset_id):
    """Download URL through the MDC API (Bearer key), then the archive as a stream. The key is only ever put in the header."""
    import urllib.request

    req = urllib.request.Request(
        f"{API}/datasets/{dataset_id}/download",
        method="POST",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "vocalotl-extract"},
    )
    try:
        url = json.load(urllib.request.urlopen(req, timeout=120))["downloadUrl"]
    except Exception as e:
        raise SystemExit(
            f"MDC API download request failed: {type(e).__name__}"
        )  # no message text: it could echo the request
    return common.open_url(url)


def main():
    ap = common.add_common_args(argparse.ArgumentParser())
    ap.add_argument("--min-seconds", type=float, default=60.0)
    args = ap.parse_args()
    man = common.Manifest(args.work)
    if args.root:
        rd = lambda n: open(os.path.join(args.root, n), "rb").read()
        rows = read_tsv(rd("validated.tsv"))
        dur = read_durations(rd("clip_durations.tsv"))
        info, drop = select_speakers(rows, dur, args.min_seconds)
        emit(
            man,
            info,
            args.shard,
            args.shards,
            args.limit_speakers,
            lambda p: rd(os.path.join("clips", p)),
        )
    else:
        key = os.environ.get("MDC_API_KEY", "")
        if not key or not DATASET_ID:
            raise SystemExit("MDC_API_KEY and MDC_DATASET_ID must be set")
        tables = {}
        info = drop = None
        with tarfile.open(fileobj=api_stream(key, DATASET_ID), mode="r|gz") as tf:
            for m in tf:
                base = os.path.basename(m.name)
                if base in ("validated.tsv", "clip_durations.tsv") and m.isfile():
                    tables[base] = tf.extractfile(m).read()
                elif m.isfile() and "/clips/" in m.name:
                    if info is None:
                        if len(tables) < 2:
                            raise SystemExit(
                                "clips come before validated.tsv / clip_durations.tsv in the archive: build a speaker list first"
                            )
                        info, drop = select_speakers(
                            read_tsv(tables["validated.tsv"]),
                            read_durations(tables["clip_durations.tsv"]),
                            args.min_seconds,
                        )
                        ids = {sid(c): c for c in info}
                        chosen = set(
                            common.pick_speakers(
                                ids.keys(), args.shard, args.shards, args.limit_speakers
                            )
                        )
                        want = {
                            r["path"]: (s, info[ids[s]])
                            for s in chosen
                            for r in info[ids[s]]["clips"]
                        }
                    p = os.path.basename(m.name)
                    if p in want:
                        s, i = want[p]
                        r = next(r for r in i["clips"] if r["path"] == p)
                        ext = p.rsplit(".", 1)[-1].lower()
                        man.add(
                            "commonvoice",
                            s,
                            os.path.splitext(p)[0],
                            tf.extractfile(m).read(),
                            FMT.get(ext, ext),
                            r["sentence"],
                            {
                                "sex": sex_code(i["label"]),
                                "gender_cv": i["label"],
                                "sex_src": "commonvoice_self_report",
                                "age": i["age"],
                                "accents": i["accents"],
                            },
                        )
    man.close()
    print("dropped speakers by reason:", json.dumps(drop))


if __name__ == "__main__":
    main()
