#!/usr/bin/env python3
"""Fetch the Test 4 base voices: the 20 locked-fold LibriSpeech speakers of bench/m3/test4_base_voices.json (CC BY; audio stays on the runner).
Usage: fetch_base_locked.py --work DIR [--list FILE]
The speakers sit in the original LibriSpeech subsets named in the list (train-clean-360, train-other-500, test-clean). Per parquet file only the
`speaker_id` column is read first; whole row groups are fetched only where a base voice has rows. Utterances: sha256 order of the id among those with
at least 25 words, 10 per speaker (same rule as fetch_base.py). Writes DIR/manifest.tsv (meta sex=F|M, the list's label)."""
import argparse, collections, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
LIST = os.path.join(HERE, "../test4_base_voices.json")
H = lambda *p: hashlib.sha256(("resynth:" + ":".join(map(str, p))).encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--list", default=LIST)
    ap.add_argument("--utts", type=int, default=10)
    a = ap.parse_args()
    import common, librispeech

    spec = json.load(open(a.list))["speakers"]
    sex = {s["speaker"]: x for x in "FM" for s in spec[x]}
    by_subset = collections.defaultdict(set)
    for x in "FM":
        for s in spec[x]:
            by_subset[s["subset"]].add(s["speaker"])
    rows = collections.defaultdict(list)
    for subset, want in sorted(by_subset.items()):
        for path in librispeech.hf_files(subset):
            pf = librispeech.hf_open(path)
            for g in range(pf.metadata.num_row_groups):
                ids = {str(v) for v in pf.read_row_group(g, columns=["speaker_id"]).column(0).to_pylist()}
                if not ids & want:
                    continue
                for r in pf.read_row_group(g).to_pylist():
                    s = str(r["speaker_id"])
                    if s in want and len(r["text"].split()) >= 25:
                        rows[s].append(r)
            print("%s: %s scanned" % (subset, os.path.basename(path)), flush=True)
    missing = sorted(set(sex) - set(rows))
    assert not missing, "no rows for " + ",".join(missing)
    man = common.Manifest(a.work)
    n = 0
    for s in sorted(sex):
        for r in sorted(rows[s], key=lambda r: H("utt", r["id"]))[: a.utts]:
            man.add("librispeech", s, r["id"], r["audio"]["bytes"], "flac", r["text"], {"sex": sex[s]})
            n += 1
    man.close()
    print("%d speakers (%d F, %d M), %d utterances" % (len(sex), sum(v == "F" for v in sex.values()), sum(v == "M" for v in sex.values()), n))


if __name__ == "__main__":
    main()
