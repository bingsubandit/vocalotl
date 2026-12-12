"""Shared helpers of the M2 data validation (data/validation/README.md). Standard library plus numpy.

Honest-evaluation guard: `dev_speakers` is the only way the scripts get the speakers whose cue values or labels may be read.
Test-fold speakers are used for counts and for the label-free split-integrity checks (identifiers and audio embeddings) only."""

import gzip, hashlib, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../../.."))
SPLITS = os.path.join(REPO, "data/splits/m3_speakers.json")
CUES = os.path.join(REPO, "data/cues")
SEED = 20261212


def load_splits(path=SPLITS):
    """{(corpus, speaker): record} of every speaker of the split file (fold 0..4 or 'test')."""
    return {(s["corpus"], s["speaker"]): s for s in json.load(open(path))["speakers"]}


def is_dev(rec):
    return rec is not None and rec["fold"] not in ("test", "excluded")


def dev_speakers(corpus, splits):
    return {s for (c, s), r in splits.items() if c == corpus and is_dev(r)}


def hkey(*parts):
    """Seeded hash used for every deterministic choice (ordering, halves, samples)."""
    return hashlib.sha256(
        (str(SEED) + ":" + ":".join(map(str, parts))).encode()
    ).hexdigest()


def open_text(path):
    return (
        gzip.open(path, "rt", encoding="utf-8")
        if path.endswith(".gz")
        else open(path, encoding="utf-8")
    )


def iter_jsonl(path):
    with open_text(path) as f:
        for l in f:
            if l.strip():
                yield json.loads(l)


def utterance_path(corpus, root, version="v1"):
    return os.path.join(root, f"{corpus}.utterances.{version}.jsonl.gz")


def speaker_table(corpus, version="v1"):
    return {
        r["speaker"]: r
        for r in iter_jsonl(os.path.join(CUES, f"{corpus}.speakers.{version}.jsonl"))
    }


def semitones(hz, ref=100.0):
    import math

    return 12 * math.log2(hz / ref)


def load_exclusions(path=None):
    """(excluded speaker keys "corpus/speaker", cue blanks {key: [cues]}) of data/validation/exclusions.json."""
    d = json.load(open(path or os.path.join(REPO, "data/validation/exclusions.json")))
    return set(d["speakers"]), {k: v["cues"] for k, v in d["cue_blanks"].items()}
