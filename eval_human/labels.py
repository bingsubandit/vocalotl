"""Label containers and the converters into them: TIMIT .phn/.wrd, Hillenbrand timedata.dat, MFA TextGrids, aligner output.

Everything is reduced to Utt = words, each word a list of phones (label in the aligner's 39 classes, start, end in seconds).
Silences are not phones: a silence (or a dropped q) shows only as a time gap between two phones.
"""

import os
import re
from dataclasses import dataclass, field

import matching
import phones as PH

SR = 16000


@dataclass
class Ph:
    lab: str
    t0: float
    t1: float


@dataclass
class Word:
    text: str
    phones: list
    scored: bool = (
        True
    )  # False: not in CMUdict (human or MFA side), the word is left out of every score


@dataclass
class Utt:
    id: str
    spk: str
    words: list
    sex: str = ""
    f0: float = float("nan")
    meta: dict = field(default_factory=dict)


# ---------------------------------------------------------------- TIMIT


def merge_closures(rows):
    """rows: [(t0, t1, timit label)] in order -> [(t0, t1, mapped label)] with closures merged, q and silences dropped."""
    out = []
    i = 0
    while i < len(rows):
        a, b, lab = rows[i]
        if lab in PH.TIMIT_SIL or lab in PH.TIMIT_DROP:
            i += 1
            continue
        if lab in PH.CLOSURES:
            nxt = rows[i + 1] if i + 1 < len(rows) else None
            if (
                nxt is not None
                and nxt[2] in PH.RELEASES[lab]
                and abs(nxt[0] - b) < 1e-9
            ):
                out.append((a, nxt[1], PH.TIMIT_MAP[nxt[2]]))
                i += 2
                continue
            out.append((a, b, PH.TIMIT_MAP[PH.CLOSURES[lab]]))
            i += 1
            continue
        if lab not in PH.TIMIT_MAP:
            raise KeyError("unknown TIMIT label %r" % lab)
        out.append((a, b, PH.TIMIT_MAP[lab]))
        i += 1
    return out


def read_timit_utt(d, sent, spk):
    """TIMIT sample utterance: <d>/<sent>.phn and .wrd (sample numbers at 16 kHz)."""
    rd = lambda ext: [
        (int(a) / SR, int(b) / SR, w)
        for a, b, w in (l.split() for l in open(f"{d}/{sent}.{ext}") if l.strip())
    ]
    ph = merge_closures(rd("phn"))
    wrd = rd("wrd")
    words = [Word(w.lower(), []) for _, _, w in wrd]
    outside = []
    for a, b, l in ph:  # a phone belongs to the word it overlaps most (word intervals can overlap by a few samples)
        ov = [max(0.0, min(b, we) - max(a, ws)) for ws, we, _ in wrd]
        if max(ov) <= 0:  # a phone outside every word (e.g. a trailing hh after the last word): not scored, counted
            outside.append(l)
            continue
        words[ov.index(max(ov))].phones.append(Ph(l, a, b))
    sex = "F" if spk.split("-")[1][0] == "f" else "M"
    return Utt(f"{spk}.{sent}", spk, words, sex=sex, meta=dict(outside=outside))


def timit_utts(root):
    """All utterances of the unpacked sample (root = .../timit). Sorted, deterministic."""
    out = []
    for spk in sorted(os.listdir(root)):
        if not re.match(r"^dr\d-[fm][a-z]+\d$", spk):
            continue
        for f in sorted(os.listdir(f"{root}/{spk}")):
            if f.endswith(".phn"):
                out.append((spk, f[:-4]))
    return out


def mark_oov(utt, cmu):
    """Words without a CMUdict entry are left out of the score; returns their number."""
    n = 0
    for w in utt.words:
        if w.text not in cmu:
            w.scored = False
            n += 1
    return n


def resolve_dx(utt, cmu):
    """Replace every dx by the t or d of the CMUdict variant that matches the word best (d if the word is not in CMUdict).
    Used only to build the oracle phone string; scoring keeps dx and lets it match a t or a d."""
    n = 0
    for w in utt.words:
        if not any(p.lab == "dx" for p in w.phones):
            continue
        ref = [p.lab for p in w.phones]
        best = None
        for v in cmu.get(w.text, []):
            pairs = matching.match(ref, v)
            cost = matching.edit_cost(ref, v)
            if best is None or cost < best[0]:
                best = (cost, v, dict(pairs))
        for i, p in enumerate(w.phones):
            if p.lab == "dx":
                p.lab = best[1][best[2][i]] if best and i in best[2] else "d"
                n += 1
    return n


# ---------------------------------------------------------------- Hillenbrand


def read_hillenbrand(root):
    """root = .../hillenbrand/x (timedata.dat, vowdata.dat, wav/). One utterance per file; word = hVd, one labelled phone (the vowel nucleus).
    Start and End are in ms. Returns list of (Utt, wav path)."""
    f0 = {}
    for l in open(f"{root}/vowdata.dat"):
        f = l.split()
        if len(f) >= 3 and re.match(r"^[mwbg]\d\d\w\w$", f[0]):
            f0[f[0]] = float(f[2])
    out = []
    for l in open(f"{root}/timedata.dat"):
        f = l.split()
        if len(f) == 5 and re.match(r"^[mwbg]\d\d\w\w$", f[0]):
            name, s, e = f[0], float(f[1]) / 1000, float(f[2]) / 1000
            g, code = name[0], name[3:]
            v = PH.HB_VOWEL[code]
            u = Utt(
                name,
                name[:3],
                [Word(PH.HB_WORD[code], [Ph(v, s, e)])],
                sex=g,
                f0=f0.get(name, float("nan")),
                meta=dict(code=code),
            )
            out.append((u, f"{root}/wav/{name}.wav"))
    return out


def hb_graph(vowel):
    """Strict graph of a /hVd/ word: one word 'hh V d' (class ids are filled in by the caller)."""
    return ["hh", vowel, "d"]


# ---------------------------------------------------------------- MFA TextGrid


def parse_textgrid(path):
    """Minimal long-format TextGrid reader: {tier name: [(xmin, xmax, text)]}."""
    t = open(path, encoding="utf-8").read().split("\n")
    tiers, cur, i = {}, None, 0
    while i < len(t):
        l = t[i].strip()
        if l.startswith("name ="):
            cur = l.split('"')[1]
            tiers[cur] = []
        elif l.startswith("intervals [") and cur is not None:
            a = float(t[i + 1].split("=")[1])
            b = float(t[i + 2].split("=")[1])
            x = t[i + 3].split('"')[1] if '"' in t[i + 3] else ""
            tiers[cur].append((a, b, x))
            i += 3
        i += 1
    return tiers


MFA_NONE = {"", "sil", "sp", "spn", "[sil]", "[unk]", "<eps>", "oov"}


def mfa_utt(path, uid, spk, texts):
    """MFA TextGrid -> Utt with the same word list as the transcript `texts` (None if MFA's word count differs). A word MFA could not
    pronounce (spn) has no phones and is marked unscored."""
    tiers = parse_textgrid(path)
    wt = [v for k, v in tiers.items() if k.endswith("words") or k == "words"]
    pt = [v for k, v in tiers.items() if k.endswith("phones") or k == "phones"]
    if not wt or not pt:
        return None
    wv = [(a, b, x) for a, b, x in wt[0] if x.strip() != ""]
    if len(wv) != len(texts):
        return None
    words = []
    for (a, b, x), text in zip(wv, texts):
        mine = []
        for pa, pb, pl in pt[0]:
            l = pl.strip().lower().rstrip("012")
            if l in MFA_NONE or not (a <= 0.5 * (pa + pb) < b):
                continue
            mine.append(Ph(l, pa, pb))
        words.append(Word(text, mine, scored=bool(mine)))
    return Utt(uid, spk, words)


# ---------------------------------------------------------------- aligner output


def hyp_from_graph(texts, graph, segs, visits, tag):
    """Aligner output of a word-graph run (strict or robust) -> Utt. graph[w] = list of variants (lists of class names).
    A word without a visit has no phones; a repeated word keeps its most confident visit. segs/visits: rows of score.read_out."""
    import common

    T0, HOP = common.T0, common.HOP
    words = []
    for w, text in enumerate(texts):
        vs = [v for v in visits if int(v[0]) == w]
        if not vs:
            words.append(Word(text, [], scored=True))
            continue
        v = max(vs, key=lambda r: r[5])
        var, f0, f1 = int(v[1]), v[3], v[4]
        ph = []
        for s in segs:
            if (
                int(s[0]) == 2
                and int(s[1]) == w
                and int(s[2]) == var
                and s[4] >= f0
                and s[5] <= f1
            ):
                ph.append(
                    Ph(graph[w][var][int(s[3])], T0 + HOP * s[4], T0 + HOP * s[5])
                )
        words.append(Word(text, ph))
    return Utt(tag, "", words)


def hyp_from_string(texts, lens, labels, segs, tag):
    """Aligner output of a one-word-per-phone run -> Utt, the phones handed back to the reference words (lens = phones per word)."""
    import common

    T0, HOP = common.T0, common.HOP
    ph = [s for s in segs if int(s[0]) == 2]
    if len(ph) != len(labels):
        raise ValueError(
            "%s: %d phone segments for %d phones" % (tag, len(ph), len(labels))
        )
    words, k = [], 0
    for text, n in zip(texts, lens):
        words.append(
            Word(
                text,
                [
                    Ph(labels[k + j], T0 + HOP * ph[k + j][4], T0 + HOP * ph[k + j][5])
                    for j in range(n)
                ],
            )
        )
        k += n
    return Utt(tag, "", words)
