#!/usr/bin/env python3
"""Deterministic speaker split of docs/research/datasets.md section 3 (plan section "Datasets and splits"). Standard library only.
Usage: python3 -I make_splits.py ROSTER.tsv OUT.json [--groups G.json --exclusions E.json]
(run from anywhere; the touched-speaker lists are read from the repo). With --groups and --exclusions (data/validation/, M2 data validation) the
base split below is computed unchanged and then adjusted, so no other speaker changes fold:
- excluded speakers (more than one voice under one id) get fold "excluded" everywhere;
- a duplicate group (the same voice under several ids) that has a test member and a dev member goes wholly to dev; a group inside dev goes wholly
  into its lowest fold; a group wholly in test stays in test. Moved speakers keep their old fold in `fold_before`.
Roster columns (rosters.tsv): corpus, speaker, label (F/M), subset, label_src, libritts_p_sum, libritts_p_majority.

Rules:
- LibriSpeech train-clean-100 is excluded entirely (the aligner trained on it).
- Per (corpus, label) stratum, speakers are ordered by sha256("<seed>:<corpus>:<speaker>"), a seeded hash of the speaker id.
- Locked test fold: the first round(15% x n) speakers of the stratum's eligible list, where eligible = not one of the 172 speakers already used
  to choose the measurement method (VCTK 80, LibriSpeech 92: bench/real/test_list*.json and spikes/formants-real/results.md) and, for
  LibriSpeech, not one of the 40 whose label disagrees with the LibriTTS-P listeners (37) or ties (3). Those stay in the fit pool (dev folds)
  and are flagged (`touched`, `disputed`); nothing is relabelled.
- Dev: every other speaker of the stratum, in 5 folds by position in the hash order (position mod 5), so folds are speaker-disjoint and stratified.
A new corpus (Common Voice) is split by the same function with its own roster and no touched speakers; each corpus is independent of the others."""

import hashlib, json, os, re, sys

SEED = 20261212
TEST_FRAC = 0.15
FOLDS = 5
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")


def touched():
    """The 172 speakers: VCTK 80 and LibriSpeech 92, from the committed lists of the measurement-method work."""
    vctk, libri = set(), set()
    r = open(os.path.join(REPO, "spikes/formants-real/results.md")).read().splitlines()
    for l in r[:4]:
        m = re.match(
            r"(?:tokens:.*dev speakers \(VCTK, fit only\): |VCTK test speakers \(\d+\): |LibriSpeech test speakers \(\d+\): )(.*)",
            l,
        )
        if m:
            (vctk if "p" in m.group(1).split()[0] else libri).update(m.group(1).split())
    for f in ("bench/real/test_list.json", "bench/real/test_list_v2.json"):
        d = json.load(open(os.path.join(REPO, f)))
        vctk.update(d["vctk"])
        libri.update(d.get("libri_dev_clean", {}))
        libri.update(d.get("libri_test_other", {}))
    return {"vctk": vctk, "librispeech": libri}


def perceived(r):
    """R1 (docs/research/label-and-hum-plan.md): `perceived_ltp` is the LibriTTS-P listener sum (null when not annotated); `perceived_owner` is filled
    by the owner's blinded listening on dev speakers only (null for now). Neither is a fit target: `label` stays the corpus label (`label_corpus`)."""
    s = r.get("libritts_p_sum", "")
    return {
        "perceived_ltp": int(s) if s not in ("", None) else None,
        "perceived_owner": None,
    }


def key(corpus, spk):
    return hashlib.sha256(f"{SEED}:{corpus}:{spk}".encode()).hexdigest()


def split(rows, touched_by_corpus):
    out = []
    strata = {}
    for r in rows:
        strata.setdefault((r["corpus"], r["label"]), []).append(r)
    for (corpus, label), rs in sorted(strata.items()):
        rs.sort(key=lambda r: key(corpus, r["speaker"]))
        if label not in ("F", "M"):
            # self-described other categories (Common Voice `O`): no class density, no dev fold and no locked test; kept for the all-speaker density and
            # for pre-registered descriptive checks in groups of at least 5
            for r in rs:
                out.append(
                    {
                        "corpus": corpus,
                        "speaker": r["speaker"],
                        "label": label,
                        "subset": r["subset"],
                        "fold": "other",
                        "touched": False,
                        "disputed": False,
                        "libritts_p_majority": r["libritts_p_majority"],
                        **perceived(r),
                    }
                )
            continue
        t = touched_by_corpus.get(corpus, set())
        eligible = [
            r
            for r in rs
            if r["speaker"] not in t and r["libritts_p_majority"] in ("none", label)
        ]
        n_test = round(TEST_FRAC * len(eligible))
        test = {r["speaker"] for r in eligible[:n_test]}
        dev = [r for r in rs if r["speaker"] not in test]
        for r in rs:
            if r["speaker"] in test:
                fold = "test"
            else:
                fold = dev.index(r) % FOLDS
            out.append(
                {
                    "corpus": corpus,
                    "speaker": r["speaker"],
                    "label": label,
                    "subset": r["subset"],
                    "fold": fold,
                    "touched": r["speaker"] in t,
                    "disputed": r["libritts_p_majority"] not in ("none", label),
                    "libritts_p_majority": r["libritts_p_majority"],
                    **perceived(r),
                }
            )
    return out


def apply_groups(res, groups, excluded):
    """Adjust the base split (see the module doc). res: list of speaker records; groups: [["corpus/speaker", ...]]; excluded: set of "corpus/speaker"."""
    by = {f"{x['corpus']}/{x['speaker']}": x for x in res}
    for k in sorted(excluded):
        if k in by:
            by[k]["fold_before"] = by[k]["fold"]
            by[k]["fold"] = "excluded"
            by[k]["excluded"] = True
    for gi, g in enumerate(groups):
        members = [by[k] for k in g if k in by and by[k]["fold"] != "excluded"]
        dev = [m for m in members if m["fold"] != "test"]
        for m in members:
            m["group"] = gi
        if not dev:
            continue
        target = min(m["fold"] for m in dev)
        for m in members:
            if m["fold"] != target:
                m["fold_before"] = m["fold"]
                m["fold"] = target
    return res


def main():
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = dict(zip(sys.argv[1:], sys.argv[2:])) if len(sys.argv) > 3 else {}
    gpath, epath = opts.get("--groups"), opts.get("--exclusions")
    roster, outp = argv[0], argv[1]
    raw = open(roster, "rb").read()
    lines = raw.decode().splitlines()
    cols = lines[0].split("\t")
    rows = [dict(zip(cols, l.split("\t"))) for l in lines[1:]]
    rows = [
        r
        for r in rows
        if not (r["corpus"] == "librispeech" and r["subset"] == "train-clean-100")
    ]
    t = touched()
    if any(r["corpus"] == "vctk" for r in rows):
        assert len(t["vctk"]) == 80 and len(t["librispeech"]) == 92, (
            len(t["vctk"]),
            len(t["librispeech"]),
        )
    res = split(rows, t)
    if gpath and epath:
        groups = json.load(open(gpath))["groups"]
        excluded = set(json.load(open(epath))["speakers"])
        apply_groups(res, groups, excluded)
    # "tie" speakers count as disputed (the 40 of datasets.md): they are excluded from the test fold by the majority rule above.
    for x in res:
        x["disputed"] = x["libritts_p_majority"] == "tie" or x["disputed"]
    summary = {}
    for x in res:
        k = f"{x['corpus']}/{x['label']}"
        s = summary.setdefault(
            k,
            {"test": 0, "excluded": 0, **{str(i): 0 for i in range(FOLDS)}},
        )
        s[str(x["fold"])] = s.get(str(x["fold"]), 0) + 1
    doc = {
        "seed": SEED,
        "test_fraction": TEST_FRAC,
        "folds": FOLDS,
        "hash": 'sha256("<seed>:<corpus>:<speaker>")',
        "roster_sha256": hashlib.sha256(raw).hexdigest(),
        "rules": __doc__,
        "counts": summary,
        "speakers": res,
    }
    if gpath and epath:
        doc["groups_sha256"] = hashlib.sha256(open(gpath, "rb").read()).hexdigest()
        doc["exclusions_sha256"] = hashlib.sha256(open(epath, "rb").read()).hexdigest()
    json.dump(doc, open(outp, "w"), indent=1, sort_keys=True)
    open(outp, "a").write("\n")
    print(json.dumps(summary, indent=1))
    # checks
    assert all(
        not (x["touched"] and x["fold"] == "test")
        and not (x["disputed"] and x["fold"] == "test")
        for x in res
    )
    assert not any(x["subset"] == "train-clean-100" for x in res)
    # the 172 speakers used to choose the measurement method never sit in the test fold (also after the moves)
    assert not any(x["touched"] and x["fold"] == "test" for x in res)


if __name__ == "__main__":
    main()
