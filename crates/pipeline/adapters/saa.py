#!/usr/bin/env python3
"""Speech Accent Archive (SAA; Weinberger, George Mason University, http://accent.gmu.edu; CC BY-NC-SA 4.0) adapter for the M3 external
test (docs/research/m3-external-sets.md, bench/PREREGISTRATION_M3_DRAFT.md decision 7).

Audio: the FLAC copy on OSF (https://osf.io/e2j5y, folder flac_files, about 3,019 files, 3.46 GB, "Please call Stella" read by each
speaker). Metadata: speaker_information.xlsx of https://osf.io/yh23d (https://osf.io/download/9tupa/). No login or key.

The adapter reads ONLY the frozen speaker list (default `bench/m3/saa_frozen_list.json`, built by `tools/saa_frozen_list.py` from the
metadata and the OSF listing, committed by the lead before any extraction). It does not read the spreadsheet. The list rule (decision 7):
  age 18 or more, AND a metadata row, AND the audio file present, AND gender 'female' or 'male'.
A row has its audio when `<stem of speech_sample>.flac` is in the OSF listing (exact match; 40 misspelt file names and 52 rows without a
file are therefore dropped and counted, never repaired). Speaker id = first 16 hex digits of sha256('saa:' + audio stem).
Meta per utterance: sex (F/M), age_band (18-29, 30-49, 50-69, 70+), l1 (the native_language string of the row), l1_english (yes/no).
One utterance per speaker (utt 'stella'). Sharding: sorted hashed ids, index mod shards. Native sample rate: the FLAC STREAMINFO header of
each file is read and only the counts per rate are printed at the end (no per-speaker value in the log).
Usage: saa.py --subset all --shard 0 --shards 4 --work DIR [--speaker-list PATH] [--root DIR_WITH_FLAC_FILES]
"""

import argparse, collections, concurrent.futures, hashlib, json, os, re, sys, urllib.request, zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LIST = os.path.normpath(os.path.join(HERE, "..", "..", "..", "bench", "m3", "saa_frozen_list.json"))
XLSX_URL = "https://osf.io/download/9tupa/"
LISTING_URL = "https://api.osf.io/v2/nodes/e2j5y/files/osfstorage/6a0f9d2e3c8c30eec4229a58/?page%5Bsize%5D=100"
TEXT = (
    "Please call Stella. Ask her to bring these things with her from the store: Six spoons of fresh snow peas, five thick slabs of "
    "blue cheese, and maybe a snack for her brother Bob. We also need a small plastic snake and a big toy frog for the kids. "
    "She can scoop these things into three red bags, and we will go meet her Wednesday at the train station."
)
MIN_AGE = 18


def hash_id(stem):
    return hashlib.sha256(("saa:" + stem).encode()).hexdigest()[:16]


def age_band(age):
    return "18-29" if age < 30 else "30-49" if age < 50 else "50-69" if age < 70 else "70+"


# ---- metadata (list building) ------------------------------------------------------------------------------------------------


def read_xlsx(data):
    """First worksheet of an .xlsx (bytes) as a list of dicts keyed by the header row. Standard library only."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    t = "{%s}" % ns["m"]
    z = zipfile.ZipFile(__import__("io").BytesIO(data))
    ss = [
        "".join(x.text or "" for x in si.iter(t + "t"))
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns)
    ]
    rows = []
    for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).find("m:sheetData", ns).findall("m:row", ns):
        d = {}
        for c in r.findall("m:c", ns):
            v = c.find("m:v", ns)
            if v is not None:
                d[re.match("[A-Z]+", c.get("r")).group()] = ss[int(v.text)] if c.get("t") == "s" else v.text
        rows.append(d)
    head = rows[0]
    return [{head[k]: v for k, v in r.items() if k in head} for r in rows[1:]]


def audio_stem(row):
    """File stem of the row's recording: speech_sample without its extension, lower case. None if the cell is empty."""
    s = (row.get("speech_sample") or "").strip().lower()
    return os.path.splitext(s)[0] or None


def parse_age(v):
    try:
        a = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return a if a == a else None


def build_list(rows, flac_names):
    """The frozen list from metadata rows (dicts as read_xlsx) and the OSF file names. Returns (list dict, nothing per speaker beyond
    hashed id and the 4 meta fields). Exclusions are counted in this order; each row is counted once, at its first failing step:
    no_audio (the stem has no exact .flac in the listing), duplicate_audio (a stem used by 2 or more rows: all of them go),
    age_missing, under_18, gender_not_f_m. The rule of decision 7 is the conjunction; the order only decides which count a row falls in."""
    flac = {n.lower() for n in flac_names if n.lower().endswith(".flac")}
    stems = [audio_stem(r) for r in rows]
    use = collections.Counter(s for s in stems if s)
    c = collections.Counter()
    speakers = {}
    for r, s in zip(rows, stems):
        if not s or s + ".flac" not in flac:
            c["no_audio"] += 1
        elif use[s] > 1:
            c["duplicate_audio"] += 1
        elif parse_age(r.get("age")) is None:
            c["age_missing"] += 1
        elif parse_age(r.get("age")) < MIN_AGE:
            c["under_18"] += 1
        elif (r.get("gender") or "").strip().lower() not in ("female", "male"):
            c["gender_not_f_m"] += 1
        else:
            a = parse_age(r["age"])
            l1 = (r.get("native_language") or "").strip().lower()
            speakers[hash_id(s)] = {
                "sex": "F" if r["gender"].strip().lower() == "female" else "M",
                "age_band": age_band(a),
                "l1": l1,
                "l1_english": "yes" if l1 == "english" else "no",
            }
    row_stems = {s + ".flac" for s in stems if s}
    n_f = sum(v["sex"] == "F" for v in speakers.values())
    n_en = sum(v["l1_english"] == "yes" for v in speakers.values())
    return {
        "rule": "age >= 18 AND metadata row AND audio file present AND gender in (female, male); decision 7 of bench/PREREGISTRATION_M3_DRAFT.md",
        "id": "first 16 hex digits of sha256('saa:' + audio file stem)",
        "counts": {
            "metadata_rows": len(rows),
            "flac_files": len(flac),
            "flac_without_row": len(flac - row_stems),
            **{k: c[k] for k in ("no_audio", "duplicate_audio", "age_missing", "under_18", "gender_not_f_m")},
            "kept": len(speakers),
            "kept_female": n_f,
            "kept_male": len(speakers) - n_f,
            "kept_english_l1": n_en,
        },
        "speakers": dict(sorted(speakers.items())),
    }


def osf_listing():
    """[(file name, size, download url)] of the flac_files folder through the OSF API (metadata only)."""
    url, out = LISTING_URL, []
    while url:
        d = json.load(common.open_url(url))
        out += [(x["attributes"]["name"], x["attributes"]["size"], x["links"]["download"]) for x in d["data"]]
        url = d["links"].get("next")
    return out


# ---- extraction --------------------------------------------------------------------------------------------------------------


def flac_rate(data):
    """Sampling rate (Hz) from the STREAMINFO block of a FLAC file; None if it is not FLAC."""
    if len(data) < 22 or data[:4] != b"fLaC":
        return None
    return (data[18] << 12) | (data[19] << 4) | (data[20] >> 4)


def select_speakers(listed_ids, shard, shards, limit=0):
    return common.pick_speakers(listed_ids, shard, shards, limit)


def main():
    ap = common.add_common_args(argparse.ArgumentParser())
    ap.add_argument("--speaker-list", default=DEFAULT_LIST, help="the frozen list built by tools/saa_frozen_list.py")
    args = ap.parse_args()
    if not os.path.exists(args.speaker_list):
        raise SystemExit(f"frozen speaker list not found: {args.speaker_list}")
    with open(args.speaker_list, encoding="utf-8") as f:
        frozen = json.load(f)["speakers"]
    if args.root:
        files = {hash_id(f[:-5].lower()): os.path.join(args.root, f) for f in os.listdir(args.root) if f.lower().endswith(".flac")}
        url_of = lambda i: files.get(i)
    else:
        urls = {}
        for n, _, u in osf_listing():
            if n.lower().endswith(".flac"):
                urls[hash_id(n[:-5].lower())] = u
        url_of = urls.get
    keep = select_speakers(frozen.keys(), args.shard, args.shards, args.limit_speakers)
    missing = [i for i in keep if not url_of(i)]
    if missing:
        raise SystemExit(f"{len(missing)} listed speakers have no audio file in the source (the frozen list and the archive differ)")

    def get(i):
        u = url_of(i)
        if args.root:
            with open(u, "rb") as f:
                return f.read()
        return common.open_url(u).read()

    man = common.Manifest(args.work)
    rates = collections.Counter()
    with concurrent.futures.ThreadPoolExecutor(3) as ex:  # OSF throttles (429) many parallel downloads from one IP
        # map keeps order; at most 32 files in flight per batch bounds memory
        for k in range(0, len(keep), 32):
            batch = keep[k : k + 32]
            for i, data in zip(batch, ex.map(get, batch)):
                rates[flac_rate(data)] += 1
                m = frozen[i]
                man.add("saa", i, "stella", data, "flac", TEXT, {"sex": m["sex"], "age_band": m["age_band"], "l1": m["l1"], "l1_english": m["l1_english"]})
    man.close()
    print("saa: native sample rates (Hz: files):", ", ".join(f"{r}: {n}" for r, n in sorted(rates.items(), key=lambda t: (t[0] is None, t[0]))))


if __name__ == "__main__":
    main()
