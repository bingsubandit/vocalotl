#!/usr/bin/env python3
"""Choose the utterances of the audio-based validation checks, from the per-utterance tables, deterministically (seeded hash).
Usage: select_samples.py UTT_DIR OUT.tsv [--corpora librispeech vctk]
Output columns: corpus, speaker, utt, fold, roles (comma list):
  sample  up to N_SAMPLE ok utterances of at least MIN_DUR_S per speaker (dev: cues, F0, formants, band limit, embeddings; test: embeddings only)
  second  the first N_SECOND of the dev sample (second F0 tracker, second formant method)
  mfa     the N_MFA dev utterances per corpus with the lowest hash (Montreal Forced Aligner agreement)
  half    every ok utterance of the N_HALF dev speakers per corpus with the lowest hash (split-half reliability)
Honest evaluation: for a test-fold speaker only the identifiers are read (never a cue value or a quality field); its sample is the
first N_SAMPLE ids by hash, whatever their status. Dev utterances need status ok and the duration from the table."""

import argparse, collections, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vcommon as V

N_SAMPLE = 12
N_SECOND = 4
N_MFA = 200
N_HALF = {"librispeech": 60, "vctk": 30}
MIN_DUR_S = 2.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("utt_dir")
    ap.add_argument("out")
    ap.add_argument("--corpora", nargs="+", default=["librispeech", "vctk"])
    a = ap.parse_args()
    splits = V.load_splits()
    rows = []
    for corpus in a.corpora:
        dev_ok = collections.defaultdict(
            list
        )  # speaker -> [utt] (dev, ok, long enough)
        test_ids = collections.defaultdict(list)
        for r in V.iter_jsonl(V.utterance_path(corpus, a.utt_dir)):
            rec = splits.get((corpus, r["speaker"]))
            if rec is None:
                continue
            if rec["fold"] == "excluded":
                continue
            if rec["fold"] == "test":
                test_ids[r["speaker"]].append(r["utt"])  # identifier only
            elif r["status"] == "ok" and r["quality"]["duration_s"] >= MIN_DUR_S:
                dev_ok[r["speaker"]].append(r["utt"])
        fold = lambda s: str(splits[(corpus, s)]["fold"])
        sel = {}
        for s, us in dev_ok.items():
            us.sort(key=lambda u: V.hkey("sel", u))
            for i, u in enumerate(us[:N_SAMPLE]):
                sel[(s, u)] = {"sample"} | ({"second"} if i < N_SECOND else set())
        for s, us in test_ids.items():
            for u in sorted(us, key=lambda u: V.hkey("sel", u))[:N_SAMPLE]:
                sel[(s, u)] = {"sample"}
        pool = sorted(
            ((V.hkey("mfa", u), s, u) for (s, u), r in sel.items() if "second" in r)
        )[:N_MFA]
        for _, s, u in pool:
            sel[(s, u)].add("mfa")
        half = sorted(dev_ok, key=lambda s: V.hkey("half", s))[
            : N_HALF.get(corpus, 100)
        ]
        for s in half:
            for u in dev_ok[s]:
                sel.setdefault((s, u), set()).add("half")
        for (s, u), roles in sorted(sel.items()):
            rows.append((corpus, s, u, fold(s), ",".join(sorted(roles))))
    with open(a.out, "w") as f:
        f.write("corpus\tspeaker\tutt\tfold\troles\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    c = collections.Counter((r[0], role) for r in rows for role in r[4].split(","))
    print(dict(c), len(rows), "rows")


if __name__ == "__main__":
    main()
