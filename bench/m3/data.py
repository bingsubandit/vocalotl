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
        self.m3 = m3_dir

    @property
    def frozen(self):
        return os.path.join(self.m3, "FROZEN.json")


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
    """Cue blanks (data/validation/exclusions.json `cue_blanks`, band_limited_commonvoice.json): {"corpus/id": [cue names]}."""
    blanks = {}
    p = os.path.join(paths.validation, "exclusions.json")
    if os.path.exists(p):
        for k, v in _load_json(p).get("cue_blanks", {}).items():
            blanks.setdefault(k, set()).update(v["cues"])
    p = os.path.join(paths.validation, "band_limited_commonvoice.json")
    if os.path.exists(p):
        d = _load_json(p)
        for k in d["speakers"]:
            blanks.setdefault(k, set()).update(d["cues"])
    return blanks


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
                rows.append(r)
    return rows
