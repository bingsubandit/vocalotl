#!/usr/bin/env python3
"""Common Voice part of the M3b test (Amendment 6 of bench/PREREGISTRATION_v3.md).  Runs on GitHub Actions (workflow cv-m3b-test); the archives, clips and
per-clip tokens stay in the private data repository.  Nothing here scores anything.

Session rule (item 1): the clip number N of `common_voice_<locale>_<N>.mp3` is assigned in upload order; sort a speaker's clips by N, a new session starts where two
consecutive numbers differ by more than 50,000.  A path that does not match the pattern stops the run.

  draw    reads only the tsv tables of the release archives, builds sessions per speaker, applies the candidate rule of item 2 (draw_test_v3.draw_commonvoice) and writes
            --out-list   the public list (hashed speaker ids, labels, subset, clip counts of every session, the two chosen session indices; no path, no clip number),
            --out-private  the private selection (clip paths of the two chosen sessions: the two largest, ties to the earlier, at most 24 clips each, lowest N first)
  fetch   streams one archive, takes the selected clips, writes manifest.tsv + wav/ (chapter = 1 for S1, the larger session, 2 for S2)
  hum-flagged / summary   public counts only
"""

import argparse, collections, hashlib, json, os, re, statistics, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../crates/pipeline/adapters"))
import draw_test_v3 as D
import commonvoice as cv

GAP = 50000  # a new session starts where consecutive clip numbers differ by more than this
MIN_CLIPS = 12  # a candidate needs two sessions of at least this many clips
MAX_CLIPS = 24  # clips taken from each of the two chosen sessions
MIN_TOKENS_SESSION = 60  # frozen code rule of crates/dsp/examples/m3b.rs `sessions`
MIN_DUR = 0.04
TABLES = {"train.tsv", "dev.tsv", "test.tsv", "validated.tsv"}
PATH_RE = re.compile(r"common_voice_[A-Za-z0-9_-]+_(\d+)\.mp3")
RULE = (
    "Candidates: speakers of fold 4 of data/splits/m3_speakers_commonvoice.json labelled F or M, not in data/validation/exclusions_commonvoice.json or the R3 drop list, "
    "with at least 2 sessions of at least 12 clips (session: clips sorted by the number N of common_voice_<locale>_<N>.mp3, a new session where consecutive numbers differ by more than 50000). "
    'Per label, candidates are ordered by sha256("20261214:commonvoice:<speaker>") and the first 15 are taken. The two largest sessions (ties to the earlier) are fetched, at most 24 clips each, lowest N first; '
    "S1 is the larger. Amendment 6 of bench/PREREGISTRATION_v3.md."
)


def clip_number(path):
    m = PATH_RE.fullmatch(path)
    if not m:
        raise SystemExit(
            f"clip path does not match common_voice_<locale>_<N>.mp3: {path!r}"
        )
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


def choose(sessions):
    """Indices of the two largest sessions, larger first, ties to the earlier session; None when fewer than two sessions have MIN_CLIPS clips."""
    big = [i for i, s in enumerate(sessions) if len(s) >= MIN_CLIPS]
    if len(big) < 2:
        return None
    big.sort(key=lambda i: (-len(sessions[i]), i))
    return big[:2]


def read_json(path):
    return json.load(open(path))


def sha256_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def open_stream(slug, a):
    """The slug's archive: from --local-archives DIR/<slug>.tar.gz (tests) or the private release."""
    if a.local_archives:
        return open(os.path.join(a.local_archives, slug + ".tar.gz"), "rb")
    return cv.open_archive(slug, a)


def is_clip(m):
    return m.isfile() and "/clips/" in "/" + m.name


def slug_of(subset, slugs):
    hit = [s for s in slugs if s.endswith("-" + subset)]
    if len(hit) != 1:
        raise SystemExit(f"subset {subset}: {len(hit)} matching dataset slugs")
    return hit[0]


def tables_rows(slug, a):
    """Rows of the tsv tables of one archive (they come before clips/); stops at the first clip."""
    with tarfile.open(fileobj=open_stream(slug, a), mode="r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if m.isfile() and base in TABLES:
                yield cv.read_tsv(tf.extractfile(m).read())
            elif is_clip(m):
                return


def exclusions_ids(path):
    return {k.split("/", 1)[-1] for k in read_json(path)["speakers"]}


def draw(a):
    splits = read_json(a.splits)
    excl = exclusions_ids(a.exclusions) | set(read_json(a.drop_clients)["sids"])
    slugs = [x for x in a.datasets.split(",") if x]
    cand = {
        s["speaker"]: slug_of(s["subset"], slugs)
        for s in splits["speakers"]
        if s["corpus"] == "commonvoice"
        and str(s["fold"]) == D.FOLD
        and s["label"] in ("F", "M")
        and s["speaker"] not in excl
    }
    print(f"fold 4 speakers labelled F/M and not excluded or R3-dropped: {len(cand)}")
    paths = collections.defaultdict(set)  # sid -> clip paths, from the speaker's own subset
    present = collections.defaultdict(set)  # sid -> subsets whose tables hold the speaker
    for slug in slugs:
        ids = {}
        n_rows = 0
        for rows in tables_rows(slug, a):
            for r in rows:
                n_rows += 1
                c = r["client_id"]
                s = ids.get(c)
                if s is None:
                    s = ids[c] = cv.sid(c)
                if s in cand:
                    present[s].add(slug)
                    if cand[s] == slug:
                        paths[s].add(r["path"])
        print(slug, "table rows", n_rows, "clients", len(ids), flush=True)
    missing = [s for s in cand if s not in paths]
    if missing:
        raise SystemExit(
            f"{len(missing)} candidate speakers have no clips in their own subset's tables"
        )
    sess = {s: split_sessions(p) for s, p in paths.items()}
    sizes = {s: [len(x) for x in v] for s, v in sess.items()}
    # `sizes` holds only candidates (not excluded, not R3-dropped, F/M), so everyone else is ineligible by construction
    elig = D.eligible_commonvoice(splits, sizes, (), MIN_CLIPS)
    for lab, c in elig.items():
        print(f"label {lab}: eligible {len(c)}")
    drawn = D.draw_commonvoice(splits, sizes, a.n, (), MIN_CLIPS)
    if len(drawn) != a.n:
        raise SystemExit(f"{len(drawn)} speakers drawn, expected {a.n}")
    private, chosen = {}, {}
    for s, d in sorted(drawn.items()):
        ch = choose(sess[s])
        chosen[s] = ch
        private[s] = dict(
            label=d["label"],
            subset=d["subset"],
            slug=cand[s],
            S1=[p for _, p in sess[s][ch[0]][:MAX_CLIPS]],
            S2=[p for _, p in sess[s][ch[1]][:MAX_CLIPS]],
            sessions=[ch[0], ch[1]],
        )
    priv_bytes = json.dumps(
        dict(speakers=private), sort_keys=True, indent=0
    ).encode()
    open(a.out_private, "wb").write(priv_bytes)
    lst = dict(
        rule=RULE,
        seed=D.SEED,
        fold=D.FOLD,
        splits_sha256=sha256_file(a.splits),
        exclusions_sha256=sha256_file(a.exclusions),
        r3_drop_list_sha256=sha256_file(a.drop_clients),
        private_selection_sha256=hashlib.sha256(priv_bytes).hexdigest(),
        eligible={lab: len(c) for lab, c in elig.items()},
        sex={s: d["label"] for s, d in sorted(drawn.items())},
        vctk=[],
        world=[],
        libri={},
        subset={s: d["subset"] for s, d in sorted(drawn.items())},
        sessions={s: d["sessions"] for s, d in sorted(drawn.items())},
        chosen={s: chosen[s] for s in sorted(drawn)},
        also_in_other_subsets=sum(1 for s in drawn if len(present[s]) > 1),
    )
    json.dump(lst, open(a.out_list, "w"), indent=1, sort_keys=True)
    print(
        "drawn",
        len(drawn),
        "labels",
        dict(collections.Counter(d["label"] for d in drawn.values())),
        "subsets",
        dict(collections.Counter(d["subset"] for d in drawn.values())),
        "also present in another subset's tables:",
        lst["also_in_other_subsets"],
    )


def fetch(a):
    sel = read_json(a.selection)["speakers"]
    lst = read_json(a.list)
    if hashlib.sha256(open(a.selection, "rb").read()).hexdigest() != lst["private_selection_sha256"]:
        raise SystemExit("private selection does not match the committed list (sha256)")
    mine = {s: v for s, v in sel.items() if v["slug"] == a.slug}
    for s, v in mine.items():  # the committed list and the private selection must agree
        ch = v["sessions"]
        if (
            lst["sex"][s] != v["label"]
            or lst["chosen"][s] != ch
            or len(v["S1"]) != min(MAX_CLIPS, lst["sessions"][s][ch[0]])
            or len(v["S2"]) != min(MAX_CLIPS, lst["sessions"][s][ch[1]])
        ):
            raise SystemExit("list and selection disagree")
    want = {}
    for s, v in mine.items():
        for k, key in ((1, "S1"), (2, "S2")):
            for p in v[key]:
                want[p] = (s, k)
    print(f"{a.slug}: {len(mine)} speakers, {len(want)} clips wanted", flush=True)
    sentences, audio = {}, {}
    with tarfile.open(fileobj=open_stream(a.slug, a), mode="r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if m.isfile() and base in TABLES:
                for r in cv.read_tsv(tf.extractfile(m).read()):
                    if r["path"] in want and r["path"] not in sentences:
                        sentences[r["path"]] = r["sentence"]
            elif is_clip(m) and base in want:
                audio[base] = tf.extractfile(m).read()
                if len(audio) == len(want):
                    break
    lost = [p for p in want if p not in audio or p not in sentences]
    if lost:
        raise SystemExit(f"{len(lost)} wanted clips not found in the archive or tables")
    import common

    man = common.Manifest(a.work)
    n = 0
    for s in sorted(mine):
        v = mine[s]
        for k, key in ((1, "S1"), (2, "S2")):
            for p in v[key]:  # lowest clip number first
                man.add(
                    "commonvoice",
                    s,
                    os.path.splitext(p)[0],
                    audio[p],
                    "mp3",
                    sentences[p],
                    {"sex": v["label"], "chapter": k},
                )
                n += 1
    man.close()
    if man.n != n:
        raise SystemExit(f"{n - man.n} of {n} clips failed to convert")


def hum_flagged(a):
    ids = []
    for f in a.inputs:
        for l in open(f):
            if l.strip():
                r = json.loads(l)
                if r.get("hum_flag") is True:
                    ids.append(r["speaker"])
    json.dump(sorted(ids), open(a.out, "w"))
    print("hum flagged speakers:", len(ids))


def summary(a):
    """Counts only (no token value): speakers with tokens, tokens per session (the two largest) min and median, speakers without a cross-session row, hum flags."""
    import gzip

    per = {}
    for f in a.tokens:
        op = gzip.open if f.endswith(".gz") else open
        with op(f, "rt") as fh:
            for l in fh:
                if not l.strip():
                    continue
                u = json.loads(l)
                c = collections.Counter(
                    t["se"] for t in u["tokens"] if t["d"] >= MIN_DUR
                )
                per[u["id"]] = c
    two, short = [], 0
    for s, c in per.items():
        v = sorted(c.values(), reverse=True)
        if len(v) < 2 or v[1] < MIN_TOKENS_SESSION:
            short += 1
        two += v[:2]
    hum = collections.Counter()
    for f in a.hum:
        for l in open(f):
            if l.strip():
                hum[str(json.loads(l).get("hum_flag"))] += 1
    out = dict(
        speakers_with_tokens=sum(1 for c in per.values() if sum(c.values()) > 0),
        units=len(per),
        tokens_per_session_min=min(two) if two else None,
        tokens_per_session_median=statistics.median(two) if two else None,
        speakers_below_60_tokens_in_a_session=short,
        hum_rows=sum(hum.values()),
        hum_flagged=hum["True"],
        hum_not_flagged=hum["False"],
        hum_insufficient_pause=hum["None"],
    )
    json.dump(out, open(a.out, "w"), indent=1, sort_keys=True)
    print(json.dumps(out, sort_keys=True))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    common_args = argparse.ArgumentParser(add_help=False)
    common_args.add_argument("--release-repo", default="vocalotl/vocalotl-data")
    common_args.add_argument("--work", default="work")
    common_args.add_argument("--local-archives", default="")
    d = sub.add_parser("draw", parents=[common_args])
    d.add_argument("--datasets", required=True)
    d.add_argument("--splits", default=os.path.join(HERE, "../../data/splits/m3_speakers_commonvoice.json"))
    d.add_argument("--exclusions", default=os.path.join(HERE, "../../data/validation/exclusions_commonvoice.json"))
    d.add_argument("--drop-clients", required=True)
    d.add_argument("--n", type=int, default=30, help="speakers to draw (30; smaller only in the mock test)")
    d.add_argument("--out-list", required=True)
    d.add_argument("--out-private", required=True)
    d.set_defaults(f=draw)
    f = sub.add_parser("fetch", parents=[common_args])
    f.add_argument("--slug", required=True)
    f.add_argument("--selection", required=True)
    f.add_argument("--list", default=os.path.join(HERE, "m3b_test_list_v3_commonvoice.json"))
    f.set_defaults(f=fetch)
    h = sub.add_parser("hum-flagged")
    h.add_argument("out")
    h.add_argument("inputs", nargs="+")
    h.set_defaults(f=hum_flagged)
    s = sub.add_parser("summary")
    s.add_argument("--out", required=True)
    s.add_argument("--tokens", nargs="+", required=True)
    s.add_argument("--hum", nargs="*", default=[])
    s.set_defaults(f=summary)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
