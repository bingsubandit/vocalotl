#!/usr/bin/env python3
"""Speaker lists of the per-session Common Voice pass (docs/research/prereg-pitch-sdc-alerts-DRAFT.md), built from the PRIVATE session table.

  cv_session_lists.py --table sessions_table.tsv --splits data/splits/m3_speakers_commonvoice.json --exclusions data/validation/exclusions_commonvoice.json \\
      --drop-clients drop_clients.json --test-list bench/real/m3b_test_list_v3_commonvoice.json --out-dev dev.txt --out-locked locked.txt [--counts counts.json]

Table (private; `commonvoice.py --sessions-table`): TSV `speaker  dataset  label  session  n_clips`, hashed speaker ids only.
Eligible (the v3 draw rule, bench/real/draw_test_v3.eligible_commonvoice): labelled F or M in the splits file, not in the exclusions or the R3 drop list, and at
least 2 sessions of at least 12 clips, the sessions of the speaker's own subset.
  dev     = eligible speakers of folds 0-3
  locked  = eligible speakers of fold 4 minus the speakers of the committed M3b test list (--test-list, key `sex`)
List files: one `<speaker><TAB><subset>` per line, sorted; no label, no counts.  `--counts` writes the aggregate counts (speakers per fold and label, drops by rule), which are
public-safe; the table and the lists stay private.  The locked list file name should end in `.locked.txt` (guarded by later code like the `.locked.jsonl` output)."""

import argparse, collections, json, sys

MIN_CLIPS = 12
MIN_SESSIONS = 2
DEV_FOLDS = ("0", "1", "2", "3")
LOCKED_FOLD = "4"


def read_table(path):
    """{speaker: {dataset: [clip counts per session, in session order]}}"""
    out = collections.defaultdict(lambda: collections.defaultdict(dict))
    for l in open(path, encoding="utf-8"):
        f = l.rstrip("\n").split("\t")
        if len(f) != 5 or f[0] == "speaker":
            continue
        out[f[0]][f[1]][int(f[3])] = int(f[4])
    return {s: {d: [v[k] for k in sorted(v)] for d, v in ds.items()} for s, ds in out.items()}


def build(table, splits, exclude, test_speakers, min_clips=MIN_CLIPS, min_sessions=MIN_SESSIONS):
    """-> (dev, locked, counts); dev and locked are sorted [(speaker, subset)]; counts = aggregate drops by rule."""
    dev, locked = [], []
    counts = collections.Counter()
    for s in splits["speakers"]:
        if s["corpus"] != "commonvoice" or str(s["fold"]) not in DEV_FOLDS + (LOCKED_FOLD,):
            continue
        fold = str(s["fold"])
        key = f"fold{fold}/{s['label']}"
        counts[key + "/all"] += 1
        if s["label"] not in ("F", "M"):
            counts[key + "/dropped_label"] += 1
            continue
        if s["speaker"] in exclude:
            counts[key + "/dropped_excluded_or_r3"] += 1
            continue
        own = [d for d in table.get(s["speaker"], {}) if d.endswith("-" + s["subset"])]
        sizes = table[s["speaker"]][own[0]] if len(own) == 1 else []
        if len(own) > 1:
            raise SystemExit("a speaker has two session tables for its own subset")
        if sum(1 for z in sizes if z >= min_clips) < min_sessions:
            counts[key + "/dropped_sessions"] += 1
            continue
        if fold == LOCKED_FOLD and s["speaker"] in test_speakers:
            counts[key + "/removed_test_list"] += 1
            continue
        counts[key + "/listed"] += 1
        (locked if fold == LOCKED_FOLD else dev).append((s["speaker"], s["subset"]))
    return sorted(dev), sorted(locked), dict(sorted(counts.items()))


def write_list(path, items):
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(f"{s}\t{sub}\n" for s, sub in items))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--table", required=True)
    ap.add_argument("--splits", required=True)
    ap.add_argument("--exclusions", required=True)
    ap.add_argument("--drop-clients", required=True)
    ap.add_argument("--test-list", required=True)
    ap.add_argument("--out-dev", required=True)
    ap.add_argument("--out-locked", required=True)
    ap.add_argument("--counts", default="")
    a = ap.parse_args(argv)
    splits = json.load(open(a.splits))
    exclude = {k.split("/", 1)[-1] for k in json.load(open(a.exclusions))["speakers"]} | set(json.load(open(a.drop_clients))["sids"])
    test = set(json.load(open(a.test_list))["sex"])
    dev, locked, counts = build(read_table(a.table), splits, exclude, test)
    if not a.out_locked.endswith(".locked.txt"):
        raise SystemExit("--out-locked must end in .locked.txt")
    if set(dev) & set(locked):
        raise SystemExit("dev and locked lists overlap")
    write_list(a.out_dev, dev)
    write_list(a.out_locked, locked)
    if a.counts:
        json.dump(dict(dev=len(dev), locked=len(locked), by_rule=counts), open(a.counts, "w"), indent=1, sort_keys=True)
    print("dev speakers:", len(dev), "locked speakers:", len(locked))


if __name__ == "__main__":
    main()
