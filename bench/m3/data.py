"""Loader and the locked-data guard.

The only way to get rows out of data/cues is `load_rows`. It filters by the split files and returns dev-fold speakers only.
Locked (fold "test") rows need all of: locked=True (CLI: --locked), the environment variable M3_LOCKED_OK=1, and a FROZEN.json
in bench/m3 whose hashes match the current config, code files and fitted parameters (freeze.verify_frozen).
Excluded speakers (fold "excluded") are never returned.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEV_FOLDS = ("0", "1", "2", "3", "4")
LOCKED_FOLD = "test"
SPLIT_FILES = {  # corpus -> split file (docs/plan.md 146-150; bench/PREREGISTRATION_M3_DRAFT.md section 1)
    "librispeech": "m3_speakers.json",
    "vctk": "m3_speakers.json",
    "commonvoice": "m3_speakers_commonvoice.json",
}


class LockedDataError(RuntimeError):
    pass


class Paths:
    """Where things live; tests point these at a temporary tree."""

    def __init__(self, repo=REPO, m3_dir=HERE):
        self.repo = repo
        self.cues = os.path.join(repo, "data", "cues")
        self.splits = os.path.join(repo, "data", "splits")
        self.validation = os.path.join(repo, "data", "validation")
        self.embeddings = os.path.join(repo, "data", "embeddings")  # <corpus>.embeddings.<version>.jsonl (bench/m3/EMBEDDINGS.md)
        self.m3 = m3_dir

    @property
    def frozen(self):
        return os.path.join(self.m3, "FROZEN.json")

    @property
    def saa_list(self):
        return os.path.join(self.m3, "saa_frozen_list.json")

    @property
    def locked_results(self):
        return os.path.join(self.m3, "results", "locked")


def check_locked_allowed(paths, locked):
    """Raise unless a locked read is fully authorised. Returns normally for locked=False."""
    if not locked:
        return
    if os.environ.get("M3_LOCKED_OK") != "1":
        raise LockedDataError("locked data refused: environment variable M3_LOCKED_OK=1 is not set")
    if not os.path.exists(paths.frozen):
        raise LockedDataError("locked data refused: %s does not exist (freeze the model first)" % paths.frozen)
    from . import freeze  # local import: freeze imports this module

    problems = freeze.verify_frozen(paths)
    if problems:
        raise LockedDataError("locked data refused: FROZEN.json does not match: " + "; ".join(problems))


def check_external_allowed(paths, locked):
    """External test sets (EARS, SAA, PTMV) have no dev use: their labels are test labels. ANY read of their cue or embedding files needs
    the whole locked authorisation (locked=True, M3_LOCKED_OK=1, FROZEN.json matching config, code and parameters). Unlike
    check_locked_allowed, locked=False is refused here instead of passing."""
    if not locked:
        raise LockedDataError("external set refused: locked=True (CLI --locked) is required; EARS, SAA and PTMV are never read in dev")
    check_locked_allowed(paths, True)


def _load_json(path):
    with open(path) as f:
        return json.load(f)


def read_splits(paths, corpora):
    """{(corpus, speaker): split entry} for the requested corpora, from the split files."""
    out = {}
    seen = set()
    for c in corpora:
        fn = SPLIT_FILES[c]
        if fn in seen:
            continue
        seen.add(fn)
        d = _load_json(os.path.join(paths.splits, fn))
        for s in d["speakers"]:
            out[(s["corpus"], str(s["speaker"]))] = s
    return out


def read_masks(paths):
    """Cue blanks (data/validation/exclusions.json and exclusions_test_librispeech.json `cue_blanks`, band_limited_commonvoice.json): {"corpus/id": [cue names]}."""
    blanks = {}
    p = os.path.join(paths.validation, "exclusions.json")
    if os.path.exists(p):
        for k, v in _load_json(p).get("cue_blanks", {}).items():
            blanks.setdefault(k, set()).update(v["cues"])
    p = os.path.join(paths.validation, "exclusions_test_librispeech.json")  # label-free band check of the locked LibriSpeech fold
    if os.path.exists(p):
        for k, v in _load_json(p).get("cue_blanks", {}).items():
            blanks.setdefault(k, set()).update(v["cues"])
    p = os.path.join(paths.validation, "band_limited_commonvoice.json")
    if os.path.exists(p):
        d = _load_json(p)
        for k in d["speakers"]:
            blanks.setdefault(k, set()).update(d["cues"])
    return blanks


def read_hum_flags(paths):
    """R4 hum flags (data/validation/results/hum_flags.json): {(corpus, speaker): True/False/None}. LibriSpeech and VCTK only; empty if the file is absent.
    Used for the hum-dropped sensitivity fit; never printed per speaker."""
    p = os.path.join(paths.validation, "results", "hum_flags.json")
    if not os.path.exists(p):
        return {}
    return {(s["corpus"], str(s["speaker"])): s.get("hum_flag") for s in _load_json(p).get("speakers", [])}


def load_rows(version, corpora=("librispeech", "vctk", "commonvoice"), locked=False, paths=None):
    """Speaker rows (dicts from the cue tables) of the dev folds (default) or of the locked fold (guarded).

    Each row gets `_fold` (str) and `_blanks` (set of cue names to blank). Rows of speakers not in the split file, or in fold
    "excluded", are dropped. Table lines of other folds are parsed to read the id and discarded at once.
    """
    paths = paths or Paths()
    check_locked_allowed(paths, locked)
    want = {LOCKED_FOLD} if locked else set(DEV_FOLDS)
    splits = read_splits(paths, corpora)
    blanks = read_masks(paths)
    hum = read_hum_flags(paths)
    rows = []
    for c in corpora:
        fn = os.path.join(paths.cues, "%s.speakers.%s.jsonl" % (c, version))
        with open(fn) as f:
            for line in f:
                r = json.loads(line)
                if r.get("status") != "ok":
                    continue
                sp = splits.get((c, str(r["speaker"])))
                if sp is None or str(sp["fold"]) not in want:
                    continue
                r["_fold"] = str(sp["fold"])
                r["_blanks"] = blanks.get("%s/%s" % (c, r["speaker"]), set())
                r["_hum_r4"] = hum.get((c, str(r["speaker"])))
                rows.append(r)
    return rows


EMB_DIM = 192


def load_embeddings(version, corpora=("librispeech", "vctk", "commonvoice"), locked=False, paths=None, emb_dir=None):
    """Challenger input: `load_rows` (same guard, same split and exclusion filters, same dev-only default) joined to the speaker
    embeddings of bench/m3/embed.py. Returns (rows, missing): each row gets `_embedding` (list of 192 floats) and `_n_emb_utts`;
    `missing` lists "corpus/speaker" of allowed rows that have no embedding (they are left out of `rows`).

    Embedding files (`<corpus>.embeddings.<version>.jsonl` in emb_dir, default data/embeddings) are looked up by the keys of the rows
    `load_rows` allowed, never the other way round, so a locked speaker's embedding is not returned without the frozen path
    (locked=True, M3_LOCKED_OK=1, matching FROZEN.json). A malformed line raises ValueError.
    """
    paths = paths or Paths()
    rows = load_rows(version, corpora=corpora, locked=locked, paths=paths)  # raises LockedDataError before any embedding is read
    emb_dir = emb_dir or paths.embeddings
    allowed = {(r["corpus"], str(r["speaker"])) for r in rows}
    found = {}
    for c in corpora:
        fn = os.path.join(emb_dir, "%s.embeddings.%s.jsonl" % (c, version))
        if not os.path.exists(fn):
            continue
        with open(fn) as f:
            for line in f:
                e = json.loads(line)
                k = (e["corpus"], str(e["speaker"]))
                if k not in allowed:
                    continue
                if len(e["embedding"]) != EMB_DIM:
                    raise ValueError("%s/%s: embedding has %d values, expected %d" % (k[0], k[1], len(e["embedding"]), EMB_DIM))
                found[k] = e
    out, missing = [], []
    for r in rows:
        k = (r["corpus"], str(r["speaker"]))
        if k in found:
            r["_embedding"] = found[k]["embedding"]
            r["_n_emb_utts"] = found[k]["n_utts"]
            out.append(r)
        else:
            missing.append("%s/%s" % k)
    return out, missing
