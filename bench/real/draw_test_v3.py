"""Fresh real test list v3 for the M3b formant round (drawn 2026-12-12, before any M3b computation).

LibriSpeech part (this script, seed 20261214): speakers of M3 dev fold 4 (data/splits/m3_speakers.json) that are NOT among the 172
speakers already used to choose the measurement method (`touched`) and whose label is not disputed (`disputed`), with at least
2 chapters of at least 3 minutes in the subset the roster lists them in (CHAPTERS.TXT of the OpenSLR LibriSpeech release).
Per label (F, M) the eligible speakers are ordered by sha256("<seed>:librispeech:<speaker>") and the first 20 are taken (40 in all).
Common Voice part (30 speakers, fold 4 of the Common Voice split, at least 2 sessions of at least 12 clips): `draw_commonvoice` below, same seed and hash order;
sessions come from clip numbers (Amendment 6) and the draw is run by bench/real/cv_m3b_test.py (workflow cv-m3b-test), not by this script's command line.
Nothing is computed on any of these speakers here.

  python3 -I draw_test_v3.py --splits ../../data/splits/m3_speakers.json --chapters CHAPTERS.TXT --out test_list_v3.json
  (without --chapters the file is read from the head of the OpenSLR dev-clean tarball; its sha256 is recorded in the output)"""

import argparse, hashlib, json, sys, tarfile, urllib.request

SEED = 20261214
N_PER_LABEL = 20
MIN_CHAPTERS, MIN_MINUTES = 2, 3.0
FOLD = "4"


def rank(corpus, spk):
    return hashlib.sha256(f"{SEED}:{corpus}:{spk}".encode()).hexdigest()


def read_chapters(path):
    """-> (text bytes, {reader: [(chapter, minutes, subset)]})"""
    if path:
        raw = open(path, "rb").read()
    else:
        r = urllib.request.urlopen(
            "https://openslr.elda.org/resources/12/dev-clean.tar.gz", timeout=120
        )
        raw = None
        with tarfile.open(fileobj=r, mode="r|gz") as tf:
            for m in tf:
                if m.name.endswith("CHAPTERS.TXT"):
                    raw = tf.extractfile(m).read()
                    break
    by = {}
    for line in raw.decode("utf-8", "replace").splitlines():
        if line.startswith(";") or "|" not in line:
            continue
        p = [x.strip() for x in line.split("|")]
        by.setdefault(p[1], []).append((p[0], float(p[2]), p[3]))
    return raw, by


def draw_librispeech(splits, by):
    out = {}
    for lab in ("F", "M"):
        cand = []
        for s in splits["speakers"]:
            if (
                s["corpus"] != "librispeech"
                or str(s["fold"]) != FOLD
                or s["touched"]
                or s["disputed"]
                or s["label"] != lab
            ):
                continue
            ch = sorted(
                c
                for c, m, sub in by.get(s["speaker"], [])
                if sub == s["subset"] and m >= MIN_MINUTES
            )
            if len(ch) >= MIN_CHAPTERS:
                cand.append((rank("librispeech", s["speaker"]), s, ch))
        cand.sort(key=lambda t: t[0])
        for _, s, ch in cand[:N_PER_LABEL]:
            out[s["speaker"]] = dict(label=lab, subset=s["subset"], chapters=ch)
        print(
            lab,
            "eligible",
            len(cand),
            "drawn",
            min(N_PER_LABEL, len(cand)),
            file=sys.stderr,
        )
    return out


def eligible_commonvoice(splits, sessions, exclude=(), min_clips=12):
    """Candidates of the Common Voice draw (Amendment 6, item 2 of bench/PREREGISTRATION_v3.md): speakers of fold 4 of the Common Voice split labelled F or M, not
    in `exclude` (exclusions and the R3 drop list), with at least 2 sessions of at least `min_clips` clips each.
    sessions: {speaker: [clip count of each session]} from the session rule (bench/real/cv_m3b_test.py).  Returns {label: [(hash rank, split row)]}, hash order."""
    exclude = set(exclude)
    out = {}
    for lab in ("F", "M"):
        out[lab] = sorted(
            (rank("commonvoice", s["speaker"]), s)
            for s in splits["speakers"]
            if s["corpus"] == "commonvoice"
            and str(s["fold"]) == FOLD
            and s["label"] == lab
            and s["speaker"] not in exclude
            and sum(1 for z in sessions.get(s["speaker"], []) if z >= min_clips) >= 2
        )
    return out


def draw_commonvoice(splits, sessions, n=30, exclude=(), min_clips=12):
    """The first n/2 candidates per label in hash order (same seed and hash as LibriSpeech): {speaker: {label, subset, sessions: [clip counts]}}."""
    out = {}
    for lab, cand in eligible_commonvoice(splits, sessions, exclude, min_clips).items():
        for _, s in cand[: n // 2]:
            out[s["speaker"]] = dict(
                label=lab, subset=s["subset"], sessions=list(sessions[s["speaker"]])
            )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", required=True)
    ap.add_argument("--chapters")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    splits = json.load(open(a.splits))
    raw, by = read_chapters(a.chapters)
    res = dict(
        seed=SEED,
        rule=__doc__.split("\n\n")[0] + "\n" + __doc__.split("\n\n")[1],
        splits_sha256=hashlib.sha256(open(a.splits, "rb").read()).hexdigest(),
        chapters_txt_sha256=hashlib.sha256(raw).hexdigest(),
        librispeech=draw_librispeech(splits, by),
        commonvoice="drawn separately: bench/real/m3b_test_list_v3_commonvoice.json (bench/real/cv_m3b_test.py)",
    )
    json.dump(res, open(a.out, "w"), indent=1, sort_keys=True)
    print(len(res["librispeech"]), "LibriSpeech speakers written to", a.out)
