"""Per-session mode of the Common Voice adapter (docs/research/prereg-pitch-sdc-alerts-DRAFT.md; README "Sessions").  Standard library only.

Session rule = Amendment 6 of bench/PREREGISTRATION_v3.md, the same as `split_sessions` of bench/real/cv_m3b_test.py (adapters/test_sessions.py
checks the two give equal sessions on random clip numbers): sort a speaker's clips by the number N of `common_voice_<locale>_<N>.mp3`; a new session
starts where two consecutive numbers differ by more than 50,000.  A path that does not match the pattern stops the run.

Clips of a session are taken in clip order, `take` = 12 usable + `slack` spare ones (some clips fail and are skipped by the pipeline, `vocalotl-cues
--sessions 12`, which picks the first 12 usable).  Output keys carry the hashed speaker id only: neither clip paths nor client ids are written
by this module; the manifest `utt` column holds the clip name (it is read by the pipeline, which drops it from its session lines)."""

import os, re

GAP = 50000  # a new session starts where consecutive clip numbers differ by more than this
TARGET = 12  # usable clips per session
SLACK = 8  # spare clips fetched per session for the clips the pipeline cannot use
PATH_RE = re.compile(r"common_voice_[A-Za-z0-9_-]+_(\d+)\.mp3")


def clip_number(path):
    m = PATH_RE.fullmatch(path)
    if not m:
        raise SystemExit(f"clip path does not match common_voice_<locale>_<N>.mp3: {path!r}")
    return int(m.group(1))


def split_sessions(paths, gap=GAP):
    """paths -> list of sessions in clip-number order; a session is a list of (N, path) sorted by N.  Duplicate paths count once."""
    ns = sorted((clip_number(p), p) for p in set(paths))
    out = []
    for n, p in ns:
        if out and n - out[-1][-1][0] <= gap:
            out[-1].append((n, p))
        else:
            out.append([(n, p)])
    return out


def read_speaker_list(path):
    """Speaker list file (hashed ids): one line `<speaker>` or `<speaker><TAB><subset>`; `#` lines and blanks are skipped.  Returns {speaker: subset or None};
    with a subset (the public name in data/splits, for example `americ-079c33be`) the speaker is taken only from the dataset whose slug ends with `-<subset>`."""
    out = {}
    for l in open(path, encoding="utf-8"):
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        f = l.split("\t")
        if len(f[0]) != 16 or any(c not in "0123456789abcdef" for c in f[0]):
            raise SystemExit("speaker list: expected hashed ids of 16 hex digits")
        out[f[0]] = f[1] if len(f) > 1 and f[1] else None
    return out


def plan_sessions(info, wanted, ds, seen, shard, shards, sid, take=TARGET + SLACK):
    """[(speaker, info, session index, clips of the session in the table, [rows of its first `take` clips])] for the listed speakers of this shard
    present in `info` ({client_id: {clips: [rows]}}), in sorted speaker order; `seen` gets the planned speakers (a speaker is taken from one dataset).
    No per-speaker cap and no hash order: clips are chosen by clip number alone."""
    ids = {sid(c): c for c in info}
    out = []
    for s in sorted(ids):
        if s not in wanted or s in seen or int(s, 16) % shards != shard:
            continue
        sub = wanted[s]
        if sub is not None and not ds.endswith("-" + sub):
            continue
        seen.add(s)
        i = info[ids[s]]
        by_path = {}
        for r in i["clips"]:
            by_path[r["path"]] = r
        for k, sess in enumerate(split_sessions(list(by_path))):
            out.append((s, i, k, len(sess), [by_path[p] for _, p in sess[:take]]))
    return out
