#!/usr/bin/env python3
"""Fetch base voices for the resynthesis tool: DEVELOPMENT LibriSpeech speakers only (folds 0-4 of data/splits/m3_speakers.json), CC BY.
Usage: fetch_base.py --subset dev-clean --per-sex 3 --utts 10 --work DIR
Writes DIR/manifest.tsv (vocalotl-cues manifest; meta sex=F|M, the dev label, used only to choose the direction of the H&C shift).
The split file is read for corpus, speaker, fold and label; a speaker of fold test or excluded is never kept (asserted). Speakers are chosen
by sha256 order of the id, utterances by sha256 order among those with at least 25 words (about 8 s or more)."""

import argparse, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
SPLITS = os.path.join(HERE, "../../../data/splits/m3_speakers.json")
H = lambda *p: hashlib.sha256(("resynth:" + ":".join(map(str, p))).encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", default="dev-clean")
    ap.add_argument("--per-sex", type=int, default=3)
    ap.add_argument("--utts", type=int, default=10)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    import common, librispeech

    dev = {
        s["speaker"]: s["label"]
        for s in json.load(open(SPLITS))["speakers"]
        if s["corpus"] == "librispeech" and str(s["fold"]) in "01234" and s["fold"] not in ("test", "excluded")
    }
    # candidate speakers come from the subset's rows below; choose after reading the speaker ids of the subset
    rows = list(librispeech.iter_hf(argparse.Namespace(subset=a.subset, shard=0, shards=1, work=a.work)))
    spk_all = sorted({str(r["speaker_id"]) for r in rows})
    pick = []
    for sex in "FM":
        c = sorted((s for s in spk_all if dev.get(s) == sex), key=lambda s: H("spk", s))
        pick += c[: a.per_sex]
    assert pick and all(s in dev for s in pick)
    man = common.Manifest(a.work)
    n = 0
    for s in pick:
        us = sorted((r for r in rows if str(r["speaker_id"]) == s and len(r["text"].split()) >= 25), key=lambda r: H("utt", r["id"]))
        for r in us[: a.utts]:
            man.add("librispeech", s, r["id"], r["audio"]["bytes"], "flac", r["text"], {"sex": dev[s]})
            n += 1
    man.close()
    print(f"{len(pick)} speakers ({sum(dev[s] == 'F' for s in pick)} F, {sum(dev[s] == 'M' for s in pick)} M), {n} utterances")


if __name__ == "__main__":
    main()
