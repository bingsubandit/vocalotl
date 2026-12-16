#!/usr/bin/env python3
"""Common Voice Scripted Speech 26.0 (version 26.0, not 27.0: no full English release exists on the Data Collective; the nine "MDC Curators" accent subsets, CC0, listed in data/cues/README.md) (CC0; Mozilla Data Collective) adapter.
Speakers (client_id) are kept when they declared a gender label (female_feminine, male_masculine or another self-described category;
undeclared and do_not_wish_to_say are dropped), the label is the same on every clip, and their validated clips total at least 60 s.
Meta: sex (F for female_feminine, M for male_masculine, O for every other category), gender_cv (the raw category), sex_src
(commonvoice_self_report), age, accents. The class densities of the model use only F and M; the O speakers are kept for the descriptive checks.
Speaker ids are the first 16 hex digits of sha256(client_id) (the raw client_id is a hash of a device id and is not written out).

Two sources (needs ffmpeg):
  --root DIR   an extracted release folder (validated.tsv, clip_durations.tsv, clips/); how the mock tests run.
  (default)    the dataset's archive from the release (tag = slug) of the private repo --release-repo (default vocalotl/vocalotl-data), read part by
               part with `gh` (env GH_TOKEN = the DATA_REPO_TOKEN secret) and verified against SHA256SUMS; never from MDC (tools/mdc_fetch.py, workflow
               cv-fetch.yml, does the one MDC download). The archive is streamed (r|gz) and only this shard's speakers are kept. Common Voice audio is
               never put in an artifact or cache.
Dataset slugs are passed with --datasets a,b,c; a speaker present in two subsets is taken from the first. Sharding is hash(speaker id) mod shards,
so the same client_id always lands in the same shard whatever the subset. The two American subsets already hold only F/M speakers; the others hold all labels.
Usage: commonvoice.py --subset cv26 --shard 0 --shards 40 --work DIR (--datasets slug1,slug2 | --root DIR [--extra-root DIR2]) [--min-seconds 60]"""

import argparse, csv, hashlib, io, json, os, sys, tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import sessions as sess

UNDECLARED = {
    "",
    "do_not_wish_to_say",
    "do not wish to say",
    "undeclared",
    "other_unspecified",
}
FMT = {"mp3": "mp3", "wav": "wav", "flac": "flac", "ogg": "ogg"}


def sid(client_id):
    return hashlib.sha256(client_id.encode()).hexdigest()[:16]


def sex_code(cat):
    return {"female_feminine": "F", "male_masculine": "M"}.get(cat, "O")


def read_tsv(data):
    return list(
        csv.DictReader(
            io.StringIO(data.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE
        )
    )


def select_speakers(rows, durations, min_seconds=60.0):
    """rows: validated.tsv rows; durations: {clip path: seconds}. Returns {client_id: {label, age, accents, seconds, clips}} for the
    qualifying speakers, and a dict of drop counts by reason."""
    by = {}
    for r in rows:
        by.setdefault(r["client_id"], []).append(r)
    keep, drop = {}, {"undeclared": 0, "label_changes": 0, "under_min_seconds": 0}
    for cid, rs in by.items():
        labels = {(r.get("gender") or "").strip() for r in rs}
        if len(labels) > 1:
            drop["label_changes"] += 1
            continue
        lab = labels.pop()
        if lab.lower() in UNDECLARED:
            drop["undeclared"] += 1
            continue
        secs = (
            sum(durations.get(r["path"], 0.0) for r in rs)
            if durations is not None
            else None
        )
        if secs is not None and secs < min_seconds:
            drop["under_min_seconds"] += 1
            continue
        keep[cid] = {
            "label": lab,
            "age": (rs[0].get("age") or "").strip(),
            "accents": (rs[0].get("accents") or "").strip(),
            "seconds": secs,
            "clips": rs,
        }
    return keep, drop


def read_durations(data):
    """clip_durations.tsv: columns clip, duration[ms]."""
    out = {}
    for r in read_tsv(data):
        k = r.get("clip") or r.get("path")
        v = r.get("duration[ms]") or r.get("duration_ms") or r.get("duration")
        if k and v:
            out[k] = float(v) / 1000.0
    return out


class ReleaseStream(io.RawIOBase):
    """The archive of a dataset from its release in the private data repo, read part by part: each part is downloaded (gh, GH_TOKEN = the DATA_REPO_TOKEN
    secret), verified against SHA256SUMS, read and deleted, so the disk holds one part (< 2 GiB). Never reaches MDC."""

    def __init__(self, repo, tag, tmp):
        import subprocess

        self.repo, self.tag, self.tmp, self.sp = repo, tag, tmp, subprocess
        os.makedirs(tmp, exist_ok=True)
        sums = self._gh(
            "release", "download", tag, "-R", repo, "-p", "SHA256SUMS", "-O", "-"
        )
        self.parts = [
            (l.split()[0], l.split()[1])
            for l in sums.decode().splitlines()
            if len(l.split()) >= 2 and l.split()[1] != "ALL"
        ]
        if not self.parts:
            raise SystemExit(
                f"release {tag} in {repo} has no complete SHA256SUMS: run cv-fetch first"
            )
        self.i, self.f = 0, None

    def _gh(self, *a):
        import time

        for attempt in range(6):  # connection resets on the 2 GiB parts are common on shared runners
            r = self.sp.run(["gh", *a], capture_output=True)
            if not r.returncode:
                return r.stdout
            time.sleep(5 * 2**attempt)
        raise SystemExit(
            f"gh {a[0]} {a[1]} failed after 6 tries: {r.stderr.decode()[:200]}"
        )

    def _next(self):
        if self.f:
            self.f.close()
            os.remove(self.path)
            self.f = None
        if self.i >= len(self.parts):
            return False
        want, name = self.parts[self.i]
        self.i += 1
        self._gh(
            "release",
            "download",
            self.tag,
            "-R",
            self.repo,
            "-p",
            name,
            "-D",
            self.tmp,
            "--clobber",
        )
        self.path = os.path.join(self.tmp, name)
        h = hashlib.sha256()
        with open(self.path, "rb") as f:
            while b := f.read(1 << 22):
                h.update(b)
        if h.hexdigest() != want:
            raise SystemExit(f"checksum mismatch for {name}")
        self.f = open(self.path, "rb")
        return True

    def readable(self):
        return True

    def readinto(self, buf):
        while True:
            if self.f is None and not self._next():
                return 0
            n = self.f.readinto(buf)
            if n:
                return n
            if not self._next():
                return 0


def open_archive(ds, args):
    """Buffered stream of the dataset's tar.gz from the private release (tag = slug)."""
    return io.BufferedReader(
        ReleaseStream(args.release_repo, ds, os.path.join(args.work, "_parts")), 1 << 20
    )


TABLES = {"train.tsv", "dev.tsv", "test.tsv", "validated.tsv", "clip_durations.tsv"}


def session_meta(info, ds, k, n_table):
    """Manifest meta of the per-session mode: the label and the session keys only (no age, accents or archive split)."""
    return {
        "sex": sex_code(info["label"]),
        "sex_src": "commonvoice_self_report",
        "dataset": ds,
        "session": k,
        "session_clips": n_table,
    }


def meta_of(info, ds, row=None):
    return {
        "sex": sex_code(info["label"]),
        "gender_cv": info["label"],
        "sex_src": "commonvoice_self_report",
        "age": info["age"],
        "accents": info["accents"],
        "dataset": ds,
        "cv_split": (row or info["clips"][0]).get("cv_split", ""),
    }


def emit(man, info, ds, seen, shard, shards, limit, get_clip):
    """Adds this dataset's qualifying speakers that are in this shard (by sorted hashed id over the union so far is not possible
    across datasets, so the shard is hash(id) mod shards) and not already taken from an earlier dataset in the list."""
    n = 0
    ids = {sid(c): c for c in info}
    for s in sorted(ids):
        if s in seen or int(s, 16) % shards != shard:
            continue
        if limit and n >= limit:
            break
        seen.add(s)
        n += 1
        i = info[ids[s]]
        for r in sorted(i["clips"], key=lambda r: r["path"]):
            ext = r["path"].rsplit(".", 1)[-1].lower()
            man.add(
                "commonvoice",
                s,
                os.path.splitext(os.path.basename(r["path"]))[0],
                get_clip(r["path"]),
                FMT.get(ext, ext),
                r["sentence"],
                meta_of(i, ds),
            )


def clip_key(path):
    return hashlib.sha256(os.path.basename(path).encode()).hexdigest()


def plan_speakers(info, seen, args):
    """Which speakers and which clips of each are processed. One download per dataset per day is all the service allows, so a job gets one
    dataset and a compute budget, and the per-speaker cap makes it fit the 6 h job limit without sharding:
      cap = clamp(budget // n_speakers, cap_min, cap_max) clips per speaker; if even cap_min clips of every speaker exceed the budget, the first
      budget // cap_min speakers in hash order (sorted speaker id = sha256 of client_id) are kept.
    Clips of a speaker: the `cap` smallest sha256(clip file name), never chosen by audio quality. Derivation of the constants: README.md."""
    ids = {sid(c): c for c in info}
    cand = [
        x
        for x in sorted(ids)
        if x not in seen and int(x, 16) % args.shards == args.shard
    ]
    if args.limit_speakers:
        cand = cand[: args.limit_speakers]
    cap = args.cap_clips or None  # default 350 clips (30 min); 0 = everything
    if not cap and args.clip_budget:
        cap = max(
            args.cap_min, min(args.cap_max, args.clip_budget // max(1, len(cand)))
        )
        cand = cand[: args.clip_budget // cap]
    print(
        f"speakers planned: {len(cand)} of {len(ids)} eligible; cap {cap or 'none'} clips per speaker"
    )
    out = []
    for x in cand:
        seen.add(x)
        i = info[ids[x]]
        out.append((x, i, sorted(i["clips"], key=lambda r: clip_key(r["path"]))[:cap]))
    return out


def stream_dataset(ds, args, man, seen):
    """The 26.0 subsets are tar.gz archives with train.tsv, dev.tsv, test.tsv (speaker-disjoint, validated clips only) before clips/*.mp3 and no
    duration table, so the 60 s rule is applied after conversion (`drop_short`). cv_split records the archive's own split."""
    tables, info, want, names = {}, None, {}, []
    with tarfile.open(fileobj=open_archive(ds, args), mode="r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if len(names) < 6:
                names.append(m.name)
            if m.isfile() and base in TABLES:
                tables[base] = tf.extractfile(m).read()
            elif m.isfile() and "/clips/" in "/" + m.name:
                if info is None:
                    rows = []
                    for t, data in sorted(tables.items()):
                        rs = read_tsv(data)
                        print(
                            t,
                            "columns:",
                            ",".join(rs[0].keys()) if rs else "(empty)",
                            "rows:",
                            len(rs),
                        )
                        for r in rs:
                            r["cv_split"] = t[: -len(".tsv")]
                        rows += rs
                    if not rows:
                        raise SystemExit(
                            "no train/dev/test/validated tsv before the clips"
                        )
                    dur = (
                        read_durations(tables["clip_durations.tsv"])
                        if "clip_durations.tsv" in tables
                        else None
                    )
                    info, drop = select_speakers(rows, dur, 0.0 if getattr(args, "sessions", False) else args.min_seconds)
                    print(
                        ds,
                        "speakers kept:",
                        len(info),
                        "dropped by reason:",
                        json.dumps(drop),
                    )
                    if getattr(args, "sessions", False):
                        for s, i, k, n, clips in sess.plan_sessions(
                            info, args.speaker_wanted, ds, seen, args.shard, args.shards, sid, args.session_clips + args.session_slack
                        ):
                            for r in clips:
                                want[os.path.basename(r["path"])] = (s, i, r, session_meta(i, ds, k, n))
                    else:
                        for s, i, clips in plan_speakers(info, seen, args):
                            for r in clips:
                                want[os.path.basename(r["path"])] = (s, i, r, meta_of(i, ds, r))
                p = os.path.basename(m.name)
                if p in want:
                    s, i, r, meta = want[p]
                    ext = p.rsplit(".", 1)[-1].lower()
                    man.add(
                        "commonvoice",
                        s,
                        os.path.splitext(p)[0],
                        tf.extractfile(m).read(),
                        FMT.get(ext, ext),
                        r["sentence"],
                        meta,
                    )


def session_table(ds, args, out):
    """Writes the private session table of one dataset (`--sessions-table`): a line `speaker<TAB>dataset<TAB>label<TAB>session<TAB>n_clips` per session of
    every speaker labelled F or M (the same speaker rules as the extraction), from the tsv tables only: the stream stops at the first clip, no audio is
    converted.  Hashed ids and counts only; the file is private input of tools/cv_session_lists.py."""
    tables, n = {}, 0
    with tarfile.open(fileobj=open_archive(ds, args), mode="r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if m.isfile() and base in TABLES:
                tables[base] = tf.extractfile(m).read()
            elif m.isfile() and "/clips/" in "/" + m.name:
                break
    rows = []
    for t, data in sorted(tables.items()):
        if t != "clip_durations.tsv":
            rows += read_tsv(data)
    info, drop = select_speakers(rows, None, 0.0)
    for c in sorted(info, key=sid):
        lab = sex_code(info[c]["label"])
        if lab not in ("F", "M"):
            continue
        for k, s in enumerate(sess.split_sessions(list({r["path"] for r in info[c]["clips"]}))):
            out.write(f"{sid(c)}\t{ds}\t{lab}\t{k}\t{len(s)}\n")
            n += 1
    print(ds, "session table rows:", n, "dropped speakers by reason:", json.dumps(drop))


def drop_short(work, min_seconds):
    """Drops the speakers whose converted clips total less than min_seconds (rewrites manifest.tsv); returns how many."""
    import wave

    path = os.path.join(work, "manifest.tsv")
    lines = open(path, encoding="utf-8").read().splitlines()
    secs, spk = {}, []
    for l in lines:
        f = l.split("\t")
        with wave.open(os.path.join(work, f[3])) as w:
            secs[f[1]] = secs.get(f[1], 0.0) + w.getnframes() / w.getframerate()
        spk.append(f[1])
    short = {s for s, v in secs.items() if v < min_seconds}
    keep = [l for l, s in zip(lines, spk) if s not in short]
    for l, s in zip(lines, spk):
        if s in short:
            os.remove(os.path.join(work, l.split("\t")[3]))
    open(path, "w", encoding="utf-8").write("".join(l + "\n" for l in keep))
    return len(short)


def load_drop(path):
    """Hashed client ids of an R3 drop list (empty when no file is given)."""
    return json.load(open(path))["sids"] if path else []


def main():
    ap = common.add_common_args(argparse.ArgumentParser())
    ap.add_argument("--min-seconds", type=float, default=60.0)
    ap.add_argument(
        "--clip-budget",
        type=int,
        default=0,
        help="0 = no cap (default); else total clips per job, which sets a per-speaker cap between --cap-min and --cap-max",
    )
    ap.add_argument(
        "--cap-clips",
        type=int,
        default=350,
        help="most clips per speaker (0 = none). 350 clips x 5.15 s (mean of 188,742 Common Voice utterances) = 30 min, the largest per-speaker speech in LibriSpeech and VCTK "
        "(99th percentile 30.2 and 28.7 min); picked by smallest sha256 of the clip file name, never by quality. Uncapped, one contributor had 4505 clips (7 h) pooled into one recording and the job was killed",
    )
    ap.add_argument(
        "--cap-min",
        type=int,
        default=15,
        help="fewest clips per speaker (about 75 s, above the 60 s rule)",
    )
    ap.add_argument(
        "--cap-max",
        type=int,
        default=60,
        help="most clips per speaker (about 5 min of speech)",
    )
    ap.add_argument("--release-repo", default="vocalotl/vocalotl-data")
    ap.add_argument(
        "--sessions",
        action="store_true",
        help="per-session mode (README Sessions): needs --speaker-list; clips of the listed speakers are taken per session in clip-number order (Amendment 6 of bench/PREREGISTRATION_v3.md), "
        "meta carries session=<index>;session_clips=<n>; no per-speaker cap, no 60 s rule; use with `vocalotl-cues --sessions 12 --scale-method 2`",
    )
    ap.add_argument(
        "--speaker-list",
        default="",
        help="--sessions: file of hashed speaker ids (`<id>` or `<id><TAB><subset>` per line), made by tools/cv_session_lists.py",
    )
    ap.add_argument("--session-clips", type=int, default=sess.TARGET, help="--sessions: usable clips per session")
    ap.add_argument("--session-slack", type=int, default=sess.SLACK, help="--sessions: spare clips per session for the unusable ones")
    ap.add_argument(
        "--sessions-table",
        default="",
        help="write the private session table (speaker, dataset, label, session, n_clips; tables only, no audio) of --datasets to this file and stop",
    )
    ap.add_argument(
        "--drop-clients",
        default="",
        help="JSON file with `sids` (hashed client ids) to leave out, rule R3 of docs/research/label-and-hum-plan.md (data/validation/scripts/cv_r3.py makes it)",
    )
    ap.add_argument(
        "--datasets",
        default=os.environ.get("MDC_DATASETS", ""),
        help="comma-separated dataset ids or slugs, in priority order (a speaker in two of them is taken from the first)",
    )
    ap.add_argument(
        "--extra-root",
        action="append",
        default=[],
        help="more extracted release folders, in priority order (after --root)",
    )
    args = ap.parse_args()
    if args.sessions_table:
        dss = [x for x in args.datasets.split(",") if x]
        if not dss:
            raise SystemExit("--datasets must be set")
        with open(args.sessions_table, "w", encoding="utf-8") as out:
            for ds in dss:
                session_table(ds, args, out)
        return
    if args.sessions:
        if not args.speaker_list:
            raise SystemExit("--sessions needs --speaker-list")
        args.speaker_wanted = sess.read_speaker_list(args.speaker_list)
        print("session mode:", len(args.speaker_wanted), "listed speakers")
    man = common.Manifest(args.work)
    seen = set(
        load_drop(args.drop_clients)
    )  # a dropped client is treated as already taken: never planned, never emitted
    roots = ([args.root] if args.root else []) + args.extra_root
    if roots:
        for d in roots:
            rd = lambda n, d=d: open(os.path.join(d, n), "rb").read()
            info, drop = select_speakers(
                read_tsv(rd("validated.tsv")),
                read_durations(rd("clip_durations.tsv")),
                0.0 if args.sessions else args.min_seconds,
            )
            print(d, "dropped speakers by reason:", json.dumps(drop))
            if args.sessions:
                ds = os.path.basename(d.rstrip("/"))
                for s, i, k, n, clips in sess.plan_sessions(
                    info, args.speaker_wanted, ds, seen, args.shard, args.shards, sid, args.session_clips + args.session_slack
                ):
                    for r in clips:
                        ext = r["path"].rsplit(".", 1)[-1].lower()
                        man.add(
                            "commonvoice",
                            s,
                            os.path.splitext(os.path.basename(r["path"]))[0],
                            rd(os.path.join("clips", r["path"])),
                            FMT.get(ext, ext),
                            r["sentence"],
                            session_meta(i, ds, k, n),
                        )
                continue
            emit(
                man,
                info,
                os.path.basename(d.rstrip("/")),
                seen,
                args.shard,
                args.shards,
                args.limit_speakers,
                lambda p, rd=rd: rd(os.path.join("clips", p)),
            )
    else:
        dss = [x for x in args.datasets.split(",") if x]
        if not dss:
            raise SystemExit("--datasets (or MDC_DATASETS) must be set")
        for ds in dss:
            stream_dataset(ds, args, man, seen)
    man.close()
    if not roots and not args.sessions:
        print(
            "speakers dropped for under",
            args.min_seconds,
            "s of converted audio:",
            drop_short(args.work, args.min_seconds),
        )


if __name__ == "__main__":
    main()
