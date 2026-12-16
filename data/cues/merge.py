#!/usr/bin/env python3
"""Merges the shard JSONLs of one corpus into a versioned table. Standard library only.
Usage: merge.py CORPUS IN_DIR OUT_DIR VERSION [--rosters ../splits/rosters.tsv] [--drop DROP_CLIENTS.json]
Writes OUT_DIR/<corpus>.speakers.<version>.jsonl (speaker lines, committed), OUT_DIR/<corpus>.utterances.<version>.jsonl.gz (release asset, not committed)
and OUT_DIR/<corpus>.stats.<version>.json (counts, hours, failures by reason, pipeline versions, sha256 of both tables).
A speaker present twice (Common Voice: the same client in two accent subsets) is kept once: the line with more usable utterances (ties: first by file name).
Common Voice only: also OUT_DIR/commonvoice.speakers.<version>.public.jsonl, the speaker lines with every hum key removed (see strip_hum; the full table carries per-speaker hum values and stays private).
--drop: the R3 list of hashed Common Voice client ids (private, from the release cv-r3): their speaker and utterance lines are removed (counted in stats `dropped_r3`), so one list applies to shards
extracted with an older list too. Speaker lines get libritts_p_sum and libritts_p_majority from the roster file when it has them (LibriSpeech; no relabelling, `meta.sex` stays the corpus label)."""

import collections, glob, gzip, hashlib, json, os, sys


def is_hum_key(k):
    """A key is a hum key when one of its underscore-separated parts is `hum`: hum, hum_found_frac, hum_level_db, hum_mains_hz, hum_frac, f0g_hum_frac."""
    return "hum" in k.split("_")


def strip_hum(o):
    """Copy of a JSON value without any hum key, at every depth (dicts inside dicts and lists)."""
    if isinstance(o, dict):
        return {k: strip_hum(v) for k, v in o.items() if not is_hum_key(k)}
    if isinstance(o, list):
        return [strip_hum(v) for v in o]
    return o


def main():
    corpus, indir, outdir, ver = sys.argv[1:5]
    ros = {}
    if "--rosters" in sys.argv:
        for i, l in enumerate(
            open(sys.argv[sys.argv.index("--rosters") + 1]).read().splitlines()
        ):
            f = l.split("\t")
            if i and f[0] == corpus:
                ros[f[1]] = f
    drop = set()
    if "--drop" in sys.argv:
        drop = set(json.load(open(sys.argv[sys.argv.index("--drop") + 1]))["sids"])
    dropped = set()
    spk, utt, fails, versions = {}, [], collections.Counter(), collections.Counter()
    n_utt = n_ok = 0
    hours = 0.0
    for p in sorted(glob.glob(f"{indir}/**/*.jsonl", recursive=True)):
        for l in open(p, encoding="utf-8"):
            r = json.loads(l)
            if r["speaker"] in drop:
                dropped.add(r["speaker"])
                continue
            versions[json.dumps(r["version"], sort_keys=True)] += 1
            if r["kind"] == "utterance":
                utt.append(l)
                n_utt += 1
                n_ok += r["status"] == "ok"
                if r["status"] == "ok":
                    hours += r["quality"]["duration_s"] / 3600
                else:
                    fails[("utterance", r["reason"][:80])] += 1
            else:
                k = r["speaker"]
                if k not in spk or r.get("n_utterances_ok", 0) > spk[k].get(
                    "n_utterances_ok", 0
                ):
                    spk[k] = r
    n_spk_fail = 0
    lines = []
    for k in sorted(spk, key=lambda x: (len(x), x)):
        r = spk[k]
        if r["status"] != "ok":
            n_spk_fail += 1
            fails[("speaker", r["reason"][:80])] += 1
        if k in ros:
            r["libritts_p_sum"] = int(ros[k][5]) if ros[k][5] else None
            r["libritts_p_majority"] = ros[k][6]
        lines.append(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n")
    os.makedirs(outdir, exist_ok=True)
    sp = f"{outdir}/{corpus}.speakers.{ver}.jsonl"
    open(sp, "w", encoding="utf-8").write("".join(lines))
    pub = None
    if corpus == "commonvoice":
        pub = f"{outdir}/{corpus}.speakers.{ver}.public.jsonl"
        open(pub, "w", encoding="utf-8").write(
            "".join(json.dumps(strip_hum(json.loads(x)), separators=(",", ":"), sort_keys=True) + "\n" for x in lines)
        )
    up = f"{outdir}/{corpus}.utterances.{ver}.jsonl.gz"
    with gzip.GzipFile(up, "wb", mtime=0) as g:
        g.write("".join(sorted(utt)).encode())
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    ok_spk = [json.loads(x) for x in lines if '"status":"ok"' in x]
    st = {
        "corpus": corpus,
        "version": ver,
        "speakers": len(spk),
        "speakers_ok": len(spk) - n_spk_fail,
        "speakers_failed": n_spk_fail,
        "speaker_failure_rate": n_spk_fail / max(1, len(spk)),
        "utterances": n_utt,
        "utterances_ok": n_ok,
        "hours_ok_utterances": round(hours, 1),
        "hours_ok_speakers": round(
            sum(r["quality"]["duration_s"] for r in ok_spk) / 3600, 1
        ),
        "dropped_r3": len(dropped),
        "failures": {f"{k[0]}: {k[1]}": v for k, v in fails.most_common()},
        "pipeline_versions": {k: v for k, v in versions.items()},
        "sha256": {os.path.basename(sp): sha(sp), os.path.basename(up): sha(up)},
    }
    if pub:
        st["sha256"][os.path.basename(pub)] = sha(pub)
    json.dump(
        st, open(f"{outdir}/{corpus}.stats.{ver}.json", "w"), indent=1, sort_keys=True
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in st.items()
                if k not in ("failures", "pipeline_versions", "sha256")
            }
        )
    )
    print(json.dumps(st["failures"], indent=1))


if __name__ == "__main__":
    main()
