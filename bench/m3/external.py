"""External test sets of the M3 pre-registration (tests 2, 3 and 6): EARS, Speech Accent Archive (SAA), PTMV. Loaders and frame building.

Guard (G2): every function that opens a cue or embedding file of these sets calls `data.check_external_allowed(paths, locked)` first. That
needs locked=True (CLI --locked), M3_LOCKED_OK=1 and a FROZEN.json matching config, code (this file included) and parameters. The cue
files carry the labels (`meta.sex`; PTMV: the grouping text), so no label can be read on another path; there is no dev mode for these sets.

Inputs (written by `extract-cues.yml` and `extract-embeddings.yml`):
  EARS  cues  = artifacts cues-ears-rainbow-<style>-<k>of8-m2, style = regular (primary), highpitch, lowpitch (extract-cues `styles` input; JSONL:
                one speaker line per speaker pooling that style's 8 Rainbow files, the same way the model's training speaker lines are pooled, plus
                one `utterance` line per file with `meta.style`, which `load_ears` checks against the style asked for); optional sensitivity
                input = the older all-seven-styles pooled artifacts cues-ears-rainbow-<k>of8-m2 (no style in the name);
                embeddings = artifacts emb-ears-rainbow-regular-<k>of8 (regular files only).
  SAA   cues  = artifacts cues-saa-all-<k>of4 (scale method 2 required); embeddings = emb-saa-all-<k>of4; list = bench/m3/saa_frozen_list.json.
  PTMV  cues  = release ext-ptmv of the private data repo (ptmv_all_0of1-m2.jsonl); never an artifact, never printed per speaker.
Cue lines extracted with another scale method than the frozen model's (2) are refused.
"""
import glob
import hashlib
import json
import os

import numpy as np

from . import data, features

REQUIRED_SCALE_METHOD = 2
EXTERNAL_FOLD = "external"
EARS_EXPECTED_SCORED = 103  # F + M speakers (decision 7); other counts are reported, not fatal
PTMV_EXPECTED = (20, 7)  # talkers, non-binary by the committed literal rule
EARS_STYLES = ("regular", "highpitch", "lowpitch", "fast", "slow", "loud", "whisper")  # adapters/ears.py STYLES


class ExternalDataError(ValueError):
    pass


# ---------- file reading ----------
def jsonl_files(spec):
    """A JSONL file, or a folder searched recursively for *.jsonl (downloaded artifacts: one folder per shard). `spec` may also be a list."""
    out = []
    for s in ([spec] if isinstance(spec, str) else list(spec)):
        if os.path.isdir(s):
            out += sorted(glob.glob(os.path.join(s, "**", "*.jsonl"), recursive=True))
        elif os.path.isfile(s):
            out.append(s)
        else:
            raise ExternalDataError("input not found: %s" % s)
    if not out:
        raise ExternalDataError("no .jsonl files in %s" % (spec,))
    return out


def sha256_files(files):
    """{basename: sha256} of the input files (logged in the reports; no speaker content)."""
    h = {}
    for f in files:
        d = hashlib.sha256()
        with open(f, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                d.update(b)
        h[os.path.basename(f)] = d.hexdigest()
    return h


def _read(files):
    for fn in files:
        with open(fn) as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def _prep(r):
    """Fields `features.build_features` expects of a row of a split table."""
    r["_fold"] = EXTERNAL_FOLD
    r["_blanks"] = set()
    r["_hum_r4"] = None
    r.setdefault("meta", {})
    return r


def _check_method(r):
    sm = (r.get("version") or {}).get("scale_method")
    if sm != REQUIRED_SCALE_METHOD:
        raise ExternalDataError("cue line extracted with scale method %r; the frozen model needs method %d (re-extract with scale_method=2)" % (sm, REQUIRED_SCALE_METHOD))


# ---------- EARS ----------
def ears_age_map(ages, sexes, min_n=5):
    """Age-band merge of decision 7: counted on the men only, a band with fewer than `min_n` men is merged with its older neighbour (the
    oldest band with its younger one); the band with the fewest men goes first, ties to the older. The same map is applied to everyone, so
    labels agree across sexes. Bands are the corpus bands '18-25', '26-35', ...; the merged label spans the lowest to the highest age.
    Returns {corpus band: merged label}; unknown or unlisted ages map to 'unknown'."""
    order = ["18-25", "26-35", "36-45", "46-55", "56-65", "66-75"]
    cnt = {b: sum(1 for a, s in zip(ages, sexes) if a == b and s == "M") for b in order}
    groups = [[b] for b in order]
    while len(groups) > 1:
        small = [(sum(cnt[b] for b in g), -i) for i, g in enumerate(groups) if sum(cnt[b] for b in g) < min_n]
        if not small:
            break
        i = -min(small)[1]
        j = i + 1 if i + 1 < len(groups) else i - 1
        lo, hi = min(i, j), max(i, j)
        groups[lo:hi + 1] = [groups[lo] + groups[hi]]
    out = {}
    for g in groups:
        lab = g[0] if len(g) == 1 else "%s-%s" % (g[0].split("-")[0], g[-1].split("-")[1])
        for b in g:
            out[b] = lab
    return out


def load_ears(spec, paths, locked, style=None, age_map=None):
    """Guarded. One EARS extraction (one style, pooled per speaker). Returns dict(speakers=[rows], files, counts, age_map).
    Speakers: `kind` speaker lines with status ok and `meta.report` == 'yes' (female or male). `style`: the style this extraction was made
    for (extract-cues `styles` input; 'regular', 'highpitch', 'lowpitch'); every per-file (`utterance`) line of the files must carry exactly
    that style, otherwise the input is refused (a wrong artifact folder cannot pass for another style). style=None: all-styles pooled lines
    (sensitivity only; the styles seen are listed in counts). Per-file lines are used for that check and for counts only, never scored.
    `age_map`: the age-band merge to apply (the primary view's, so that every style view shares one map); None = computed from these speakers."""
    data.check_external_allowed(paths, locked)
    files = jsonl_files(spec)
    spk = []
    seen_styles = set()
    c = dict(speaker_lines=0, speaker_failed=0, not_scored=0, utt_files=0, utt_failed=0)
    for r in _read(files):
        _check_method(r)
        if r["kind"] == "speaker":
            c["speaker_lines"] += 1
            if r["status"] != "ok":
                c["speaker_failed"] += 1
            elif r["meta"].get("report") != "yes" or r["meta"].get("sex") not in ("F", "M"):
                c["not_scored"] += 1  # not reported (fewer than 5; decision 7); only this count is kept
            else:
                spk.append(_prep(r))
        elif r["kind"] == "utterance":
            seen_styles.add((r.get("meta") or {}).get("style"))
            c["utt_files"] += 1
            if r["status"] != "ok":
                c["utt_failed"] += 1
    if style is not None:
        if style not in EARS_STYLES:
            raise ExternalDataError("EARS: unknown style %r" % (style,))
        if seen_styles - {style}:
            raise ExternalDataError("EARS: the cue files for style %r contain per-file lines of another style" % style)
        if not seen_styles:
            raise ExternalDataError("EARS: the cue files for style %r have no per-file lines to confirm the style" % style)
    if len({r["speaker"] for r in spk}) != len(spk):
        raise ExternalDataError("EARS: a speaker appears twice")
    m = age_map if age_map is not None else ears_age_map([r["meta"].get("age") for r in spk], [r["meta"]["sex"] for r in spk])
    for r in spk:
        r["meta"]["age"] = m.get(r["meta"].get("age"), "unknown")
    c["scored"] = len(spk)
    c["styles_present"] = sorted(x for x in seen_styles if x)
    return dict(speakers=spk, files=files, counts=c, age_map=m)


# ---------- SAA ----------
SAA_FAMILIES = {  # first-language string of the frozen list -> broad family; written before any scoring; unlisted -> "other"
    "germanic": "dutch german swedish danish norwegian afrikaans icelandic faroese frisian vlaams yiddish luxembourgeois bavarian".split() + ["swiss german"],
    "romance": "spanish french portuguese italian romanian catalan sicilian sardinian charapa-spanish mauritian papiamentu".split() + ["haitian creole french"],
    "slavic": "russian polish bulgarian macedonian serbian croatian bosnian ukrainian czech slovak slovenian belarusan".split(),
    "other indo-european": "greek albanian armenian lithuanian latvian".split(),
    "indo-aryan": "hindi urdu bengali nepali gujarati marathi punjabi sinhala konkani oriya sindhi pahari hindko chittagonian sylheti".split(),
    "iranian": "farsi dari tajiki pashto kurdish ossetic".split(),
    "sinitic": "mandarin cantonese taiwanese hakka wu xiang gan teochew taishan hainanese".split() + ["min nan"],
    "semitic": "arabic hebrew amharic tigrigna tigre maltese chaldean".split(),
    "turkic": "turkish azerbaijani kazakh kyrgyz tatar turkmen uyghur uzbek yakut".split(),
    "uralic": "finnish estonian hungarian".split(),
    "dravidian": "tamil telugu kannada malayalam".split(),
    "japonic-koreanic": "japanese korean".split(),
    "austronesian": ("tagalog filipino indonesian malay javanese sundanese cebuano hiligaynon masbatenyo gaddang malagasy fijian chamorro carolinian "
                     "pohnpeian mortlockese satawalese lamotrekese yapese rotuman lamaholot tetun-dili").split(),
    "mainland southeast asian and tibeto-burman": "vietnamese thai lao khmer hmong shan burmese mizo naxi bai tibetan newari".split(),
    "niger-congo": ("kiswahili yoruba igbo twi akan ashanti fanti ewe ga wolof zulu shona ndebele sesotho tswana chichewa tumbuka kikuyu kamba gusii "
                    "ganda rundi rwanda lingala kikongo luba-kasai fang bambara mandingo mandinka mende temne susu serer pulaar jola baga mankanya "
                    "kru ibibio edo ebira ife bamun bafang bayangi ngemba moba moore kalanga nama xasonga").split() + ["northern sotho", "fulfulde adamawa", "balanta ganja"],
    "english-based creole": "krio".split() + ["jamaican creole english", "hawai'i creole english", "nicaragua creole english", "liberian pidgin english", "cameroon creole english", "tok pisin"],
    "other afroasiatic": "hausa oromo somali hadiyya kambaata gedeo amazigh kabyle".split(),
}
_FAMILY_OF = {l1: fam for fam, ls in SAA_FAMILIES.items() for l1 in ls}


def l1_family(l1):
    s = str(l1 or "").strip().lower()
    return "english" if s == "english" else _FAMILY_OF.get(s, "other")


def load_saa(spec, paths, locked):
    """Guarded. Speaker lines of the frozen list only. Raises if a cue line's sex disagrees with the list or an id appears twice.
    Returns dict(speakers=[rows], files, counts, list_sha256). Each row's meta gets age (the list's band), accent (= L1 string)."""
    data.check_external_allowed(paths, locked)
    with open(paths.saa_list, "rb") as f:
        raw = f.read()
    lst = json.loads(raw)["speakers"]
    files = jsonl_files(spec)
    rows, c, seen = [], dict(list=len(lst), speaker_lines=0, speaker_failed=0, not_in_list=0), set()
    for r in _read(files):
        _check_method(r)
        if r["kind"] != "speaker":
            continue
        c["speaker_lines"] += 1
        if r["status"] != "ok":
            c["speaker_failed"] += 1
            continue
        e = lst.get(r["speaker"])
        if e is None:
            c["not_in_list"] += 1
            continue
        if r["speaker"] in seen:
            raise ExternalDataError("SAA: an id appears twice")
        if r["meta"].get("sex") != e["sex"]:
            raise ExternalDataError("SAA: a cue line disagrees with the frozen list on sex")
        seen.add(r["speaker"])
        r["meta"] = dict(sex=e["sex"], age=e["age_band"], accent=e["l1"], l1_english=e["l1_english"])
        rows.append(_prep(r))
    c["scored"] = len(rows)
    c["list_without_cue_line"] = len(lst) - len(seen)
    return dict(speakers=rows, files=files, counts=c, list_sha256=hashlib.sha256(raw).hexdigest())


# ---------- PTMV ----------
def load_ptmv(spec, paths, locked):
    """Guarded. Speaker lines only (status ok). `meta.group` is nonbinary or other (the committed literal rule of adapters/ptmv.py). No label
    is used: `meta.sex` is '?' and the frame's label column is meaningless."""
    data.check_external_allowed(paths, locked)
    files = jsonl_files(spec)
    rows, bad = [], 0
    for r in _read(files):
        _check_method(r)
        if r["kind"] != "speaker":
            continue
        if r["status"] != "ok":
            bad += 1
        elif r["meta"].get("group") in ("nonbinary", "other"):
            rows.append(_prep(r))
        else:
            raise ExternalDataError("PTMV: a speaker line has no group")
    return dict(speakers=rows, files=files, counts=dict(speaker_failed=bad, scored=len(rows),
                nonbinary=sum(r["meta"]["group"] == "nonbinary" for r in rows)))


# ---------- embeddings ----------
def load_embeddings(spec, rows, corpus, paths, locked):
    """Guarded. Embedding lines of `corpus` joined to `rows` (by speaker id; a speaker split over shards gets the n_utts-weighted mean, as in
    challenger.merge_shards). Returns (X, index): X (m, 192) for the rows that have an embedding, index = their positions in `rows`."""
    data.check_external_allowed(paths, locked)
    acc = {}
    for e in _read(jsonl_files(spec)):
        if e["corpus"] != corpus:
            continue
        if len(e["embedding"]) != data.EMB_DIM:
            raise ExternalDataError("embedding has %d values, expected %d" % (len(e["embedding"]), data.EMB_DIM))
        v, n = np.asarray(e["embedding"], float), int(e["n_utts"])
        k = str(e["speaker"])
        s, m = acc.get(k, (0.0, 0))
        acc[k] = (s + v * n, m + n)
    idx = [i for i, r in enumerate(rows) if str(r["speaker"]) in acc]
    X = np.array([acc[str(rows[i]["speaker"])][0] / acc[str(rows[i]["speaker"])][1] for i in idx], float).reshape(len(idx), data.EMB_DIM)
    return X, idx


# ---------- frames ----------
def build_frame(rows, cfg):
    """`features.build_features` of external rows, plus `l1_family` and `english_l1` (SAA) when present."""
    df = features.build_features(rows, cfg)
    if rows and "l1_english" in rows[0]["meta"]:
        df["english_l1"] = [r["meta"]["l1_english"] == "yes" for r in rows]
        df["l1_family"] = [l1_family(r["meta"]["accent"]) for r in rows]
    return df
