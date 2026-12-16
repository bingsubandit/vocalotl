#!/usr/bin/env python3
"""Label-free band check of LibriSpeech (draft M3 pre-registration, section 10; lead decision 7).
Reproduces the rule of make_exclusions.py `band_limited_speakers` (the /s/ cue blanks of exclusions.json) on the sampled files of every
LibriSpeech speaker, dev and locked test, and compares the dev result with the committed dev list.

  band_check.py shard --subset S --shard K --shards N --work W --out OUT.jsonl
      reads the shard's audio (adapter iter_hf), keeps the files of role `sample` in selection.v1.tsv (12 per speaker, chosen by seeded
      hash before any cue was read), measures audio_lib.band_limit on the native-rate waveform, writes one line per file:
      speaker, utt, fold_sel (the selection file's fold column), native_rate, duration_s, cutoff_hz, drop_db, band_limited. Nothing else.
  band_check.py merge ART_DIR --out-test exclusions_test_librispeech.json --out-report band_check.json
      applies the rule per speaker, writes the test-fold blank list and the dev agreement report.

Rule (unchanged from the dev list): a sampled file is low-passed when band_limit says band_limited and cutoff_hz < 7000 (the upper edge of the
/s/ band); a speaker is blanked (cues s_peak_hz_median, s_cog_hz_median, s_peak_edge_frac) when it has at least 3 sampled files and more than
50% of them are low-passed.
Honest evaluation: inputs are audio and file ids only. No sex label, no model output and no cue value is read. The split file is read for the
fields `corpus`, `speaker` and `fold` only (to know which speakers are in the locked fold)."""

import argparse, collections, glob, hashlib, io, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "../../../crates/pipeline/adapters"))

CUES = ["s_peak_hz_median", "s_cog_hz_median", "s_peak_edge_frac"]
CUTOFF_HZ = 7000.0
MIN_FILES = 3
MAJORITY = 0.5
REPO = os.path.abspath(os.path.join(HERE, "../../.."))
SELECTION = os.path.join(REPO, "data/validation/selection.v1.tsv")
SPLITS = os.path.join(REPO, "data/splits/m3_speakers.json")
EXCLUSIONS = os.path.join(REPO, "data/validation/exclusions.json")


def read_sample_ids(path=SELECTION):
    """{(speaker, utt): fold column of the selection} of the LibriSpeech files with role `sample`."""
    sel = {}
    with open(path) as f:
        next(f)
        for l in f:
            c, s, u, fo, roles = l.rstrip("\n").split("\t")
            if c == "librispeech" and "sample" in roles.split(","):
                sel[(s, u)] = fo
    return sel


def file_is_low_passed(rec):
    return bool(rec["band_limited"]) and rec["cutoff_hz"] is not None and rec["cutoff_hz"] < CUTOFF_HZ


def blank_rule(recs):
    """recs: iterable of dicts with speaker, band_limited, cutoff_hz. Returns {speaker: (n_low_passed, n_files)} of the blanked speakers."""
    per = collections.defaultdict(lambda: [0, 0])
    for r in recs:
        p = per[r["speaker"]]
        p[1] += 1
        p[0] += int(file_is_low_passed(r))
    return {k: tuple(v) for k, v in sorted(per.items()) if v[1] >= MIN_FILES and v[0] / v[1] > MAJORITY}


def shard(a):
    import numpy as np
    import soundfile as sf
    import audio_lib as L
    import librispeech

    sel = read_sample_ids()
    args = argparse.Namespace(subset=a.subset, shard=a.shard, shards=a.shards, work=a.work)
    n = 0
    with open(a.out, "w") as out:
        for r in librispeech.iter_hf(args):
            key = (str(r["speaker_id"]), r["id"])
            if key not in sel:
                continue
            x, fs = sf.read(io.BytesIO(r["audio"]["bytes"]), dtype="float32")
            x = x.mean(1) if x.ndim > 1 else x
            b = L.band_limit(x, fs)
            out.write(
                json.dumps(
                    {
                        "speaker": key[0],
                        "utt": key[1],
                        "fold_sel": sel[key],
                        "native_rate": int(fs),
                        "duration_s": round(len(x) / fs, 3),
                        "cutoff_hz": b["cutoff_hz"],
                        "drop_db": round(b["drop_db"], 3),
                        "band_limited": b["band_limited"],
                    }
                )
                + "\n"
            )
            n += 1
    print(f"measured {n} files")


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def merge(a):
    sel = read_sample_ids()
    recs = {}
    for f in sorted(glob.glob(os.path.join(a.art, "**", "*.jsonl"), recursive=True)):
        for l in open(f):
            d = json.loads(l)
            recs[(d["speaker"], d["utt"])] = d
    missing = sorted(set(sel) - set(recs))
    # current fold of each speaker: fields corpus, speaker, fold only
    fold_now = {
        s["speaker"]: s["fold"]
        for s in json.load(open(SPLITS))["speakers"]
        if s["corpus"] == "librispeech"
    }
    test_spk = {s for s, f in fold_now.items() if f == "test"}
    excl = json.load(open(EXCLUSIONS))
    dev_list = excl["cue_blanks"]
    dev_excluded = {k.split("/", 1)[1] for k in excl["speakers"] if k.startswith("librispeech/")}

    # dev: speakers measured when the dev list was made = selection fold column not "test" (fold 0..4), not excluded as multi-voice
    dev_recs = [r for r in recs.values() if r["fold_sel"] != "test" and r["speaker"] not in dev_excluded]
    dev_spk = {r["speaker"] for r in dev_recs}
    dev_blank = blank_rule(dev_recs)
    mine = {f"librispeech/{k}" for k in dev_blank}
    theirs = set(dev_list)
    agree = {
        "dev_speakers_measured": len(dev_spk),
        "dev_files": len(dev_recs),
        "existing_list": len(theirs),
        "reproduced_list": len(mine),
        "in_both": len(mine & theirs),
        "only_existing": sorted(theirs - mine),
        "only_reproduced": sorted(mine - theirs),
        "counts_equal": all(
            tuple(int(dev_list[k]["reason"].split()[i]) for i in (0, 2)) == dev_blank[k.split("/", 1)[1]]
            for k in theirs & mine
        ),
    }

    # locked test fold (current split), same rule on the same kind of sample (first 12 ids by seeded hash, any status)
    test_recs = [r for r in recs.values() if r["speaker"] in test_spk and r["fold_sel"] == "test"]
    test_measured = {r["speaker"] for r in test_recs}
    test_blank = blank_rule(test_recs)
    # diagnostics only (not used for the list): files under 2 s, blank count when only files of 2 s or more are used
    short = sum(1 for r in test_recs if r["duration_s"] < 2.0)
    test_blank_long = blank_rule([r for r in test_recs if r["duration_s"] >= 2.0])
    per_file = collections.Counter(file_is_low_passed(r) for r in test_recs)
    cues = {
        f"librispeech/{k}": {
            "cues": CUES,
            "reason": f"{v[0]} of {v[1]} sampled files low-passed below {CUTOFF_HZ:.0f} Hz (more than {MAJORITY:.0%}): the /s/ band (3 to 7 kHz) is not fully recorded",
        }
        for k, v in test_blank.items()
    }
    # moved from test to dev by the duplicate-group step, never measured as dev: informational
    moved = {s for s in fold_now if fold_now[s] not in ("test", "excluded")} & {
        r["speaker"] for r in recs.values() if r["fold_sel"] == "test"
    }
    moved_blank = blank_rule([r for r in recs.values() if r["speaker"] in moved])
    json.dump(
        {
            "schema": "vocalotl-exclusions/1",
            "scope": "LibriSpeech locked (test) fold, label-free band check",
            "rule": "per speaker, 12 sampled files (seeded hash, selection.v1.tsv); a file is low-passed when audio_lib.band_limit finds a >=15 dB brick-wall cliff below 7000 Hz; blank when >=3 files and more than 50% are low-passed (same as make_exclusions.py)",
            "inputs": {
                "selection_sha256": sha256(SELECTION),
                "split_sha256": sha256(SPLITS),
                "measured_files": len(test_recs),
                "speakers_measured": len(test_measured),
            },
            "speakers": {},
            "cue_blanks": cues,
        },
        open(a.out_test, "w"),
        indent=1,
    )
    report = {
        "files_selected": len(sel),
        "files_measured": len(recs),
        "files_missing": len(missing),
        "dev_agreement": agree,
        "test": {
            "speakers_in_fold": len(test_spk),
            "speakers_measured": len(test_measured),
            "blanked": len(test_blank),
            "files": len(test_recs),
            "files_low_passed": per_file[True],
            "files_under_2s": short,
            "blanked_if_only_files_2s_or_longer": len(test_blank_long),
        },
        "moved_test_to_dev_unmeasured_before": {"speakers": len(moved), "would_be_blanked": sorted(f"librispeech/{k}" for k in moved_blank)},
    }
    json.dump(report, open(a.out_report, "w"), indent=1)
    print(json.dumps(report, indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("shard")
    s.add_argument("--subset", required=True)
    s.add_argument("--shard", type=int, required=True)
    s.add_argument("--shards", type=int, required=True)
    s.add_argument("--work", required=True)
    s.add_argument("--out", required=True)
    m = sub.add_parser("merge")
    m.add_argument("art")
    m.add_argument("--out-test", dest="out_test", required=True)
    m.add_argument("--out-report", dest="out_report", required=True)
    a = ap.parse_args()
    {"shard": shard, "merge": merge}[a.cmd](a)


if __name__ == "__main__":
    main()
