"""Same-day repeat takes from LibriSpeech (CC BY 4.0) for docs/research/prereg-vq-sameday.md: per speaker, two consecutive
stretches of one chapter (one recording sitting), each at least 34 s, written as a vocalotl-cues manifest.

    python3 -I libri_halves.py SPLITS.json M3B_TEST_LIST.json WORK [--subsets dev-clean,dev-other,test-clean,test-other]

Speakers: LibriSpeech speakers of the given subsets whose fold in SPLITS (data/splits/m3_speakers.json) is a dev fold (0-4; not
"test", not "excluded") and who are not on the M3b locked test list. Chapter: the speaker's chapter with the most audio (ties: the
lower chapter id). Take a: utterances in id order (reading order) from the first until the take holds at least MIN_S seconds;
take b: the following utterances until it holds at least MIN_S. A chapter too short for both is dropped (counted).
Manifest speaker ids `<spk>-a` and `<spk>-b`; meta sex (the split's label), chapter, subset. Prints counts only."""

import json, os, sys, tarfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "crates", "pipeline", "adapters"))
import common  # noqa: E402

URL = "https://openslr.elda.org/resources/12/{subset}.tar.gz"
MIN_S = 34.0


def flac_seconds(b):
    """Duration from the FLAC STREAMINFO block (first metadata block after 'fLaC')."""
    if b[:4] != b"fLaC":
        raise ValueError("not FLAC")
    si = b[8:42]
    rate = (si[10] << 12) | (si[11] << 4) | (si[12] >> 4)
    total = ((si[13] & 0x0F) << 32) | int.from_bytes(si[14:18], "big")
    return total / rate


def eligible(splits, test_list, subsets):
    locked = set(test_list.get("libri", {}))
    return {
        s["speaker"]: (s["label"], s["subset"])
        for s in splits["speakers"]
        if s["corpus"] == "librispeech" and s["subset"] in subsets
        and str(s["fold"]) not in ("test", "excluded") and s["speaker"] not in locked
    }


def halves(utts, min_s=MIN_S):
    """utts: [(utt, seconds)] in reading order -> (take a, take b) lists of utt ids, or None if too short."""
    out, cur, acc = [], [], 0.0
    for u, d in utts:
        cur.append(u)
        acc += d
        if acc >= min_s:
            out.append(cur)
            cur, acc = [], 0.0
            if len(out) == 2:
                return out[0], out[1]
    return None


def main():
    splits = json.load(open(sys.argv[1]))
    test_list = json.load(open(sys.argv[2]))
    work = sys.argv[3]
    subsets = ["dev-clean", "dev-other", "test-clean", "test-other"]
    if "--subsets" in sys.argv:
        subsets = sys.argv[sys.argv.index("--subsets") + 1].split(",")
    el = eligible(splits, test_list, set(subsets))
    man = common.Manifest(work)
    counts = {"eligible": len(el), "written": {"F": 0, "M": 0}, "too_short": 0, "missing": 0}
    seen = set()
    for subset in subsets:
        audio, trans = {}, {}
        resp = common.open_url(URL.format(subset=subset))
        with tarfile.open(fileobj=resp, mode="r|gz") as tf:
            for m in tf:
                p = m.name.split("/")  # LibriSpeech/<subset>/<spk>/<chapter>/<file>
                if not m.isfile() or len(p) != 5 or p[2] not in el or el[p[2]][1] != subset:
                    continue
                data = tf.extractfile(m).read()
                if p[4].endswith(".trans.txt"):
                    trans.update(dict(l.split(" ", 1) for l in data.decode("utf-8").splitlines() if " " in l))
                elif p[4].endswith(".flac"):
                    audio.setdefault(p[2], {}).setdefault(p[3], []).append((p[4][:-5], data))
        for spk in sorted(audio, key=int):
            seen.add(spk)
            chs = {ch: sorted(v) for ch, v in audio[spk].items()}
            dur = {ch: sum(flac_seconds(b) for _, b in v) for ch, v in chs.items()}
            ch = sorted(chs, key=lambda c: (-dur[c], int(c)))[0]
            items = [(u, b) for u, b in chs[ch] if u in trans]
            items.sort(key=lambda x: int(x[0].split("-")[-1]))
            h = halves([(u, flac_seconds(b)) for u, b in items])
            if h is None:
                counts["too_short"] += 1
                continue
            by = dict(items)
            sex = el[spk][0]
            for take, ids in zip("ab", h):
                for u in ids:
                    man.add("librispeech", f"{spk}-{take}", u, by[u], "flac", trans[u],
                            {"sex": sex, "chapter": ch, "subset": subset, "take": take})
            counts["written"][sex] += 1
    man.close()
    counts["missing"] = len(set(el) - seen)
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
