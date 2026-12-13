#!/usr/bin/env python3
"""Rule R3 of docs/research/label-and-hum-plan.md for Common Voice: metadata only (train/dev/test/validated tsv; no clip, no audio, no cue).
A client_id is dropped when
  (a) its gender label is not the same on every row, within one subset or across the subsets it appears in (a changed or conflicting label), or
  (b) it appears in both gender-filtered subsets (the American female-only and male-only subsets).
(a) within one subset is what the adapter already does (`select_speakers`, reason label_changes); this script adds the cross-subset cases and counts all of them.
Usage: cv_r3.py OUT_COUNTS.json --datasets slug1,slug2,... [--filtered slugF,slugM] [--drop-out DROP.json] [--upload-repo OWNER/REPO --upload-tag TAG]
OUT_COUNTS.json holds counts per dataset only (public). DROP.json holds hashed client ids (the adapter's 16-hex sid) and is private: it is uploaded to the
private data repo release (env GH_TOKEN = DATA_REPO_TOKEN), never to an artifact. The raw client_id is never written out.
The adapter reads it with `commonvoice.py --drop-clients DROP.json`."""

import argparse, collections, json, os, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))
import commonvoice as cv

AMERICAN = (
    "common-voice-scripted-speech-26-0-americ-079c33be",
    "common-voice-scripted-speech-26-0-americ-34c3c133",
)


def labels_by_client(rows):
    """{sid: set of gender strings over every row}. Rows of the tsv tables; the label as the adapter reads it (stripped, not lower-cased)."""
    out = collections.defaultdict(set)
    for r in rows:
        out[cv.sid(r["client_id"])].add((r.get("gender") or "").strip())
    return out


def r3(per_ds, filtered):
    """per_ds: {slug: {sid: set(labels)}}; filtered: slugs of the gender-filtered subsets. Returns (drop sids, counts per dataset, totals)."""
    union = collections.defaultdict(set)
    where = collections.defaultdict(set)
    for ds, m in per_ds.items():
        for s, l in m.items():
            union[s] |= l
            where[s].add(ds)
    both_filtered = {s for s, w in where.items() if len(w & set(filtered)) >= 2}
    within = {s for m in per_ds.values() for s, l in m.items() if len(l) > 1}
    cross = {s for s, l in union.items() if len(l) > 1} - within
    drop = within | cross | both_filtered
    counts = {}
    for ds, m in per_ds.items():
        ids = set(m)
        counts[ds] = {
            "clients": len(ids),
            "label_changes_within_subset": len(ids & within),
            "label_conflict_across_subsets": len(ids & cross),
            "in_both_gender_filtered_subsets": len(ids & both_filtered),
            "dropped_by_r3": len(ids & drop),
            "kept_by_r3": len(ids - drop),
        }
    totals = {
        "clients_unique": len(union),
        "label_changes_within_subset": len(within),
        "label_conflict_across_subsets": len(cross),
        "in_both_gender_filtered_subsets": len(both_filtered),
        "dropped_by_r3": len(drop),
        "kept_by_r3": len(union) - len(drop),
        "in_both_filtered_with_equal_labels": len(both_filtered - within - cross),
    }
    return drop, counts, totals


def read_tables(slug, args):
    """Reads the tsv tables of one release archive and stops at the first clip (the archive lists the tables before clips/)."""
    tables = {}
    with tarfile.open(fileobj=cv.open_archive(slug, args), mode="r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if m.isfile() and base in {
                "train.tsv",
                "dev.tsv",
                "test.tsv",
                "validated.tsv",
            }:
                tables[base] = tf.extractfile(m).read()
            elif m.isfile() and "/clips/" in "/" + m.name:
                break
    rows = []
    for data in tables.values():
        rows += cv.read_tsv(data)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--datasets", required=True)
    ap.add_argument("--filtered", default=",".join(AMERICAN))
    ap.add_argument("--drop-out", default="")
    ap.add_argument("--release-repo", default="bingsubandit/vocalotl-data")
    ap.add_argument("--work", default="work_r3")
    ap.add_argument("--upload-tag", default="")
    a = ap.parse_args()
    per, missing = {}, []
    for slug in [x for x in a.datasets.split(",") if x]:
        try:
            per[slug] = labels_by_client(read_tables(slug, a))
            print(slug, "clients", len(per[slug]), flush=True)
        except SystemExit as e:  # no complete release yet
            missing.append(slug)
            print(slug, "not available:", str(e)[:100], flush=True)
    drop, counts, totals = r3(per, [x for x in a.filtered.split(",") if x])
    doc = {
        "rule": "R3",
        "datasets_read": sorted(per),
        "datasets_missing": missing,
        "per_dataset": counts,
        "totals": totals,
    }
    json.dump(doc, open(a.out, "w"), indent=1, sort_keys=True)
    print(json.dumps(doc, indent=1, sort_keys=True))
    if a.drop_out:
        json.dump(
            {"rule": "R3", "datasets": sorted(per), "sids": sorted(drop)},
            open(a.drop_out, "w"),
        )
        if a.upload_tag:
            import subprocess

            r = subprocess.run(
                ["gh", "release", "view", a.upload_tag, "-R", a.release_repo],
                capture_output=True,
            )
            if r.returncode:
                subprocess.run(
                    [
                        "gh",
                        "release",
                        "create",
                        a.upload_tag,
                        "-R",
                        a.release_repo,
                        "--title",
                        a.upload_tag,
                        "--notes",
                        "R3 drop list (hashed client ids), private",
                    ],
                    check=True,
                    capture_output=True,
                )
            subprocess.run(
                [
                    "gh",
                    "release",
                    "upload",
                    a.upload_tag,
                    a.drop_out,
                    "-R",
                    a.release_repo,
                    "--clobber",
                ],
                check=True,
                capture_output=True,
            )
            print("drop list uploaded to the private release", a.upload_tag)


if __name__ == "__main__":
    main()
