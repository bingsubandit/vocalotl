#!/usr/bin/env python3
"""Choose the items of the blinded listening audit (data/validation/listening/README.md). DEV folds only, never the test fold.

usage: select_items.py LIBRISPEECH.utterances.jsonl.gz VCTK.utterances.jsonl.gz OUT.json

Speaker pool: dev folds of data/splits/m3_speakers.json, not in data/validation/exclusions.json, status ok, finite F0 and scale
(the app's reference table, `data/clips/select.py reference_speakers`).
Groups (a speaker can be in a and b; each speaker is one item):
  cue      own-label posterior < 0.05 under a logistic regression of the corpus label on (ln F0 median, ln s), fitted on the pool
           (ridge 1e-3 on standardised features; the noise-free part, as `table_checks.py flip_model`)
  nolabel  LibriSpeech speakers without a LibriTTS-P annotation (libritts_p_majority "none"). VCTK speakers are not in this group: their
           label comes from VCTK's own speaker-info.txt, not from the LibriSpeech/LibriTTS-P chain, so "no LibriTTS-P" is not a weakness there.
  control  as many speakers as cue + nolabel together, drawn from the other pool speakers by seeded hash (sha256 "SEED:key:control").
  repeat   20% of the unique items (rounded), by seeded hash, are shown a second time (new item id, same audio) for test-retest.
Utterance: not a part of the speaker's map clip (data/clips/selection.v2.json), clean (status ok, no clipped samples, SNR known) and SNR at
least the speaker's median clean SNR minus 10 log10 2 dB (the clips v2 rule); consecutive utterances (LibriSpeech: same chapter; VCTK: consecutive
numbers) are joined with a 0.3 s gap when the run is closer to 10 s than a single utterance; the run of at most 12 s closest to 10 s wins
(then the higher mean SNR, then the lower id). Audio: LibriSpeech and VCTK only.
"""

import gzip, hashlib, importlib.util, json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../../..")
SEED = "listening-v1"
TARGET_S = 10.0
MAX_S = 12.0
GAP_S = 0.3
BAND_DB = 10 * math.log10(2)
POSTERIOR = 0.05
REPEAT_SHARE = 0.2


def _clips_select():
    spec = importlib.util.spec_from_file_location(
        "clips_select", os.path.join(ROOT, "data/clips/select.py")
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def h(*parts):
    """Seeded hash of the parts: 12 hex characters (an id) via `hid`, the full digest via `hkey`."""
    return hashlib.sha256(":".join((SEED,) + parts).encode()).hexdigest()


def hid(*parts):
    return h(*parts)[:12]


def pool():
    """Pool speakers: {key: {label, f0, scale, libritts_p, corpus}} (dev, not excluded, usable cues)."""
    split = json.load(open(f"{ROOT}/data/splits/m3_speakers.json"))
    excl = set(json.load(open(f"{ROOT}/data/validation/exclusions.json"))["speakers"])
    dev = {
        f"{s['corpus']}/{s['speaker']}"
        for s in split["speakers"]
        if s["fold"] not in ("test", "excluded")
    } - excl
    out = {}
    for corpus in ("librispeech", "vctk"):
        for line in open(f"{ROOT}/data/cues/{corpus}.speakers.v1.jsonl"):
            r = json.loads(line)
            key = f"{r['corpus']}/{r['speaker']}"
            c = r.get("cues") or {}
            if r["status"] != "ok" or key not in dev:
                continue
            f0, s = c.get("f0_median_hz"), c.get("scale")
            if not (isinstance(f0, (int, float)) and isinstance(s, (int, float))):
                continue
            out[key] = {
                "label": r["meta"]["sex"],
                "f0": f0,
                "scale": s,
                "libritts_p": r.get("libritts_p_majority"),
                "corpus": corpus,
            }
    return out


def solve3(a, b):
    """Solve the 3x3 system a x = b (Gaussian elimination with partial pivoting)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            for c in range(i, n + 1):
                m[r][c] -= f * m[i][c]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (m[i][n] - sum(m[i][c] * x[c] for c in range(i + 1, n))) / m[i][i]
    return x


def own_label_posterior(speakers, ridge=1e-3):
    """{key: P(own label | ln F0, ln s)} from a logistic regression of the label (F = 1) on standardised (ln F0, ln s), Newton/IRLS,
    ridge on the slopes only (as table_checks.flip_model). No noise term: this is the noise-free part."""
    keys = sorted(speakers)
    x = [[math.log(speakers[k]["f0"]), math.log(speakers[k]["scale"])] for k in keys]
    y = [1.0 if speakers[k]["label"] == "F" else 0.0 for k in keys]
    mu = [sum(r[j] for r in x) / len(x) for j in range(2)]
    sd = [
        math.sqrt(sum((r[j] - mu[j]) ** 2 for r in x) / len(x)) or 1.0 for j in range(2)
    ]
    z = [[1.0] + [(r[j] - mu[j]) / sd[j] for j in range(2)] for r in x]
    w = [0.0, 0.0, 0.0]
    for _ in range(100):
        p = [1 / (1 + math.exp(-sum(a * b for a, b in zip(w, r)))) for r in z]
        g = [sum((yi - pi) * r[j] for yi, pi, r in zip(y, p, z)) for j in range(3)]
        hh = [
            [sum(pi * (1 - pi) * r[i] * r[j] for pi, r in zip(p, z)) for j in range(3)]
            for i in range(3)
        ]
        for j in (1, 2):
            g[j] -= ridge * w[j]
            hh[j][j] += ridge
        step = solve3(hh, g)
        w = [a + b for a, b in zip(w, step)]
        if max(abs(s) for s in step) < 1e-10:
            break
    p = [1 / (1 + math.exp(-sum(a * b for a, b in zip(w, r)))) for r in z]
    return {k: (pi if yi == 1.0 else 1 - pi) for k, pi, yi in zip(keys, p, y)}


def utterances(path, corpus, want):
    """Clean utterances of the wanted speakers: {key: [{utt, group, idx, snr, dur}]}."""
    cs = _clips_select()
    by = {}
    for line in gzip.open(path, "rt"):
        r = json.loads(line)
        key = f"{corpus}/{r['speaker']}"
        if key not in want:
            continue
        c = cs.clean(r)
        if not c:
            continue
        utt = r["utt"]
        if corpus == "librispeech":
            _, chap, idx = utt.split("-")
            group, idx = chap, int(idx)
        else:
            group, idx = "v", int(utt.split("_")[1])
        by.setdefault(key, []).append(
            {"utt": utt, "group": group, "idx": idx, "snr": c[0], "dur": c[1]}
        )
    return by


def run_s(items):
    return sum(i["dur"] for i in items) + GAP_S * (len(items) - 1)


def choose(utts, avoid):
    """The listening utterance (or joined run) of one speaker: see the module docstring. None when nothing fits."""
    if not utts:
        return None
    med = statistics.median(u["snr"] for u in utts)
    ok = sorted(
        (u for u in utts if u["snr"] >= med - BAND_DB and u["utt"] not in avoid),
        key=lambda u: (u["group"], u["idx"]),
    )
    best = None
    for a in range(len(ok)):
        for b in range(a, len(ok)):
            w = ok[a : b + 1]
            if (
                w[-1]["group"] != w[0]["group"]
                or w[-1]["idx"] - w[0]["idx"] != len(w) - 1
            ):
                break
            t = run_s(w)
            if t > MAX_S:
                break
            snr = sum(i["snr"] for i in w) / len(w)
            key = (round(abs(t - TARGET_S), 1), -snr, w[0]["utt"])
            if best is None or key < best[0]:
                best = (key, w)
    if best is None:  # every acceptable utterance is longer than MAX_S: the shortest one
        c = [u for u in ok]
        return [min(c, key=lambda u: (u["dur"], u["utt"]))] if c else None
    return best[1]


def select_speakers(speakers, seed_hash=h):
    """-> {key: [groups]} for the unique items (groups from cue, nolabel, control), plus the posterior table."""
    post = own_label_posterior(speakers)
    cue = {k for k, p in post.items() if p < POSTERIOR}
    nolabel = {
        k
        for k, v in speakers.items()
        if v["corpus"] == "librispeech" and v["libritts_p"] == "none"
    }
    chosen = cue | nolabel
    rest = sorted(set(speakers) - chosen, key=lambda k: seed_hash(k, "control"))
    control = set(rest[: len(chosen)])
    groups = {}
    for name, ks in (("cue", cue), ("nolabel", nolabel), ("control", control)):
        for k in ks:
            groups.setdefault(k, []).append(name)
    return {k: sorted(v) for k, v in groups.items()}, post


def repeats(keys, seed_hash=h):
    n = round(REPEAT_SHARE * len(keys))
    return sorted(keys, key=lambda k: seed_hash(k, "repeat"))[:n]


def build(speakers, utt_by_speaker, map_parts):
    groups, post = select_speakers(speakers)
    items, skipped = [], []
    for k in sorted(groups):
        w = choose(utt_by_speaker.get(k), set(map_parts.get(k, [])))
        if not w:
            skipped.append(k)
            continue
        items.append(
            {
                "id": hid(k),
                "audio": hid(k),
                "speaker": k,
                "label": speakers[k]["label"],
                "groups": groups[k],
                "posterior": round(post[k], 4),
                "parts": [i["utt"] for i in w],
                "snr_db": [round(i["snr"], 2) for i in w],
                "dur_s": round(run_s(w), 2),
            }
        )
    rep = set(repeats([i["speaker"] for i in items]))
    for i in list(items):
        if i["speaker"] in rep:
            items.append(
                {
                    **i,
                    "id": hid(i["speaker"], "repeat"),
                    "repeat_of": i["id"],
                    "groups": i["groups"] + ["repeat"],
                }
            )
    items.sort(key=lambda i: i["id"])
    counts = {
        g: sum(1 for i in items if g in i["groups"] and "repeat_of" not in i)
        for g in ("cue", "nolabel", "control")
    }
    counts["unique"] = sum(1 for i in items if "repeat_of" not in i)
    counts["repeats"] = len(items) - counts["unique"]
    counts["items"] = len(items)
    counts["both_cue_and_nolabel"] = sum(
        1
        for i in items
        if "repeat_of" not in i and "cue" in i["groups"] and "nolabel" in i["groups"]
    )
    counts["skipped_no_utterance"] = skipped
    return {
        "schema": "vocalotl-listening-items/1",
        "seed": SEED,
        "target_s": TARGET_S,
        "max_s": MAX_S,
        "posterior_below": POSTERIOR,
        "repeat_share": REPEAT_SHARE,
        "counts": counts,
        "items": items,
    }


def main(ls_path, vctk_path, out_path):
    sp = pool()
    groups, _ = select_speakers(sp)
    want = set(groups)
    utt = {}
    for path, corpus in ((ls_path, "librispeech"), (vctk_path, "vctk")):
        utt.update(utterances(path, corpus, want))
    map_parts = {
        k: v["parts"]
        for k, v in json.load(open(f"{ROOT}/data/clips/selection.v2.json"))[
            "clips"
        ].items()
    }
    res = build(sp, utt, map_parts)
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps(res["counts"]))


if __name__ == "__main__":
    main(*sys.argv[1:4])
