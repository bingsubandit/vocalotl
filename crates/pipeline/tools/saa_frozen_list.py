#!/usr/bin/env python3
"""Builds the frozen Speech Accent Archive speaker list (decision 7 of bench/PREREGISTRATION_M3_DRAFT.md) from the public metadata.
Reads only speaker_information.xlsx and the OSF file listing (names, no audio). Writes hashed ids with sex, age band and native language,
plus the rule counts; prints the counts only (aggregates). The lead commits the output (default bench/m3/saa_frozen_list.json) BEFORE any
extraction; adapters/saa.py reads nothing else.

  python3 -I tools/saa_frozen_list.py --fetch --out ../../bench/m3/saa_frozen_list.json      # downloads the xlsx and the listing (small)
  python3 -I tools/saa_frozen_list.py --xlsx X.xlsx --listing NAMES.txt --out OUT.json       # offline; NAMES.txt: one file name per line
"""
import argparse, hashlib, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "adapters"))
import common, saa


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="download speaker_information.xlsx and the OSF listing")
    ap.add_argument("--xlsx")
    ap.add_argument("--listing", help="text file, one FLAC file name per line")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.fetch:
        data = common.open_url(saa.XLSX_URL).read()
        names = [n for n, _, _ in saa.osf_listing()]
    elif a.xlsx and a.listing:
        data = open(a.xlsx, "rb").read()
        names = [l.strip() for l in open(a.listing, encoding="utf-8") if l.strip()]
    else:
        ap.error("give --fetch or both --xlsx and --listing")
    lst = saa.build_list(saa.read_xlsx(data), names)
    lst["metadata_sha256"] = hashlib.sha256(data).hexdigest()
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(lst, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({"metadata_sha256": lst["metadata_sha256"], **lst["counts"]}, indent=1))


if __name__ == "__main__":
    main()
